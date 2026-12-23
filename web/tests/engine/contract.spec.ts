import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { expect, test, type APIRequestContext } from "@playwright/test";
import { createJob, PNG } from "../helpers";
import { approved, AUTH, BUILD_FILES, BUILD_RESULT, CHOICES, control, finishBuild, getJob, lastRun, newVisitor, readPhoto, RENDERS, report, sendFiles, SPEC, startBuild, state, webhook, work, finishTwo, PRODUCTION, TWO_FILES, TWO_RESULT, ANALYSIS, silence } from "./shop";

test.beforeEach(() => control({ reset: true }));


test("TOOLS-01: the public side of a design is one opaque id", async ({ request }) => {
  const { id, run } = await approved(request);
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "make it for Sara" } });
  await report(request, await lastRun(), { status: "finalizing" });
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  const s = await state();
  for (const d of s.dispatches) expect(d).toEqual({ ref: "main", inputs: { run_id: expect.stringMatching(/^[0-9a-f-]{36}$/) } });
  const visible = JSON.stringify([s.dispatches, s.issues, s.alerts]);
  expect(s.issues).toHaveLength(1);
  for (const secret of [id, "Sara", "photo", "http"]) expect(visible).not.toContain(secret);
  // the run id opens nothing: not as a design link, and not as a work order without the secret
  expect((await request.get(`/api/jobs/${run}`)).status()).toBe(404);
  for (const [path, method] of [["", "get"], ["/files", "post"], ["/report", "post"]] as const) {
    expect((await request[method](`/api/engine/runs/${run}${path}`)).status()).toBe(401);
    expect((await request[method](`/api/engine/runs/${run}${path}`, { headers: { Authorization: "Bearer wrong" } })).status()).toBe(401);
  }
  // no storage path contains the customer's key either
  expect(s.blobs.filter((p) => p.includes(id))).toEqual([]);
});

test("TOOLS-01: the engine gets its photo and parameters from the app", async ({ request }) => {
  await createJob(request, "ring", undefined, newVisitor());
  const w = await work(request, await lastRun());
  expect(w).toMatchObject({ stage: "analyze", attempt: 1, params: { piece_type: "ring", size: { kind: "ring", us_size: 7 } } });
  const url = new URL(w.photo_url);
  expect(url.searchParams.get("vercel-blob-signature")).toBeTruthy();
});

test("TOOLS-01: a report with files that never arrived is refused, and taken once they did", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const files = Object.entries(BUILD_FILES).map(([name, d]) => ({ name, size: d.length }));
  const done = { status: "done", result: BUILD_RESULT, files };
  expect((await report(request, run, done)).status()).toBe(422);
  expect((await getJob(request, id)).status).toBe("building");
  await sendFiles(request, run, { ...BUILD_FILES, "design_metal.stl": Buffer.from("cut short") });
  expect((await report(request, run, done)).status()).toBe(422);
  await sendFiles(request, run, BUILD_FILES);
  expect(await (await report(request, run, done)).json()).toMatchObject({ status: "review" });
  expect((await request.post(`/api/engine/runs/${run}/files`, { headers: AUTH, data: { files: files } })).status()).toBe(409);
});

test("TOOLS-01: file names cannot leave their folder", async ({ request }) => {
  const { run } = await startBuild(request);
  for (const name of ["../job.json", "a/b.stl", "", ".hidden"])
    expect((await request.post(`/api/engine/runs/${run}/files`, { headers: AUTH, data: { files: [{ name, size: 1 }] } })).status()).toBe(422);
});

test("WEB-09: a build that is not complete is never offered for sale", async ({ request }) => {
  const without = (name: string) => Object.fromEntries(Object.entries(BUILD_FILES).filter(([n]) => n !== name));
  const cases: [string, Record<string, unknown>, Record<string, Buffer>][] = [
    ["no files listed", { deliverables: {} }, BUILD_FILES],
    ["a file is missing", {}, without("design_metal.stl")],
    ["an empty file", {}, { ...BUILD_FILES, "design.3dm": Buffer.alloc(0) }],
    ["castability unknown", { checks: {} }, BUILD_FILES],
    ["not castable", { checks: { castable: false } }, BUILD_FILES],
    ["pictures nobody checked", { checks: { castable: true } }, BUILD_FILES],
    ["draft pictures", { checks: { castable: true, renders_deliverable: false } }, BUILD_FILES],
    ["too few pictures", { renders: RENDERS.slice(0, 5) }, BUILD_FILES],
  ];
  for (const [name, result, given] of cases) {
    const { id, run } = await startBuild(request);
    const files = await sendFiles(request, run, given);
    const res = await report(request, run, { status: "done", result: { ...BUILD_RESULT, ...result }, files });
    expect(await res.json(), name).toMatchObject({ status: "finalizing" });
    expect((await request.post(`/api/jobs/${id}/checkout`)).status(), name).toBe(409);
    expect((await state()).alerts.at(-1), name).toMatchObject({ kind: "design_needs_a_person", reference: run });
  }
});

test("WEB-05: a finalizing build keeps its work, tells a person once, and takes the later result", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const files = await sendFiles(request, run, { "work.zip": Buffer.from("PK work so far") });
  const fin = { status: "finalizing", result: { finalizing: { eta_minutes: 240, attempts: 9 } }, files };
  expect(await (await report(request, run, fin)).json()).toMatchObject({ status: "finalizing" });
  await report(request, run, fin);
  const job = await getJob(request, id);
  expect(job).toMatchObject({ status: "finalizing", stale: false, finalizing: { eta_minutes: 240, attempts: 9 } });
  expect(job.error).toBeUndefined();
  expect(job.finalizing.eta_at - Date.now()).toBeGreaterThan(230 * 60_000);
  expect((await request.post(`/api/jobs/${id}/retry`)).status()).toBe(409);
  expect((await request.get(`/api/jobs/${id}/files/work.zip`)).status()).toBe(404);

  const s = await state();
  expect(s.alerts).toMatchObject([{ kind: "design_needs_a_person", reference: run }]);
  expect(s.issues).toMatchObject([{ labels: ["order-alert"] }]);
  // whoever picks it up finds the work with the secret
  expect((await work(request, run)).saved_files).toMatchObject([{ name: "work.zip", size: 14, url: expect.stringContaining("https://") }]);

  expect(await (await finishBuild(request, run)).json()).toMatchObject({ status: "review" });
  expect((await getJob(request, id)).finalizing).toBeUndefined();
});

test("WEB-05: a build that stops is finalizing, never a failure for the customer", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "failed", message: "MemoryError: manifold" });
  const job = await getJob(request, id);
  expect(job.status).toBe("finalizing");
  expect(JSON.stringify(job)).not.toMatch(/MemoryError|failed/);
  expect((await state()).alerts).toHaveLength(1);
});

test("WEB-05: an alert channel that is down does not lose the report", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await control({ fail: { alerts: 500 } });
  expect((await report(request, run, { status: "finalizing" })).status()).toBe(200);
  expect((await getJob(request, id)).status).toBe("finalizing");
  expect((await state()).issues).toHaveLength(1);
});

test("a photo too poor to use asks for a clearer one, and only three more tries", async ({ request }) => {
  const job = await (await createJob(request, "ring", undefined, newVisitor())).json();
  const decline = async () =>
    report(request, await lastRun(), { status: "needs_attention", message: "Please use a sharper photo.", result: { needs_attention: { photo: true, reasons: ["in focus"] } } });
  await decline();
  expect(await getJob(request, job.id)).toMatchObject({ status: "needs_attention", attention: { reasons: ["in focus"] } });
  const answers: number[] = [];
  for (let i = 0; i < 5; i++) {
    answers.push((await request.post(`/api/jobs/${job.id}/retry`)).status());
    await decline();
  }
  expect(answers).toEqual([200, 200, 200, 429, 429]);
  expect((await state()).dispatches).toHaveLength(4);
});

test("a needs_attention that is not about the photo is finalizing", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "needs_attention", message: "couldn't", result: { needs_attention: { reasons: ["x"], attempts: 4 } } });
  const job = await getJob(request, id);
  expect(job.status).toBe("finalizing");
  expect(JSON.stringify(job)).not.toContain("couldn't");
});

test("JUDGE-07: the build gets the edited design of the chosen variation", async ({ request }) => {
  const job = await readPhoto(request);
  await request.post(`/api/jobs/${job.id}/choices`, { data: { ...CHOICES, variations: true } });
  const run = await lastRun();
  expect((await work(request, run)).params.spec).toEqual(SPEC);
  const edited = { ...SPEC, marker: "oval centre stone" };
  const files = await sendFiles(request, run, { "variation_v1.png": PNG, "variation_v2.png": PNG });
  await report(request, run, {
    status: "done", files,
    result: { variations: [{ id: "v1", title: "Oval", image: "variation_v1.png", spec: edited }, { id: "v2", title: "Halo", image: "variation_v2.png" }, { id: "v3", title: "No picture", image: "variation_v3.png" }] },
  });
  const seen = await getJob(request, job.id);
  expect(seen.variations.map((v: { id: string }) => v.id)).toEqual(["v1", "v2"]);
  expect(JSON.stringify(seen)).not.toContain("marker"); // the engine's description is not the browser's business
  await request.post(`/api/jobs/${job.id}/variation`, { data: { variation_id: "v1" } });
  expect((await work(request, await lastRun())).params.variation).toMatchObject({ id: "v1", title: "Oval", spec: edited, image_url: expect.any(String) });
});

test("JUDGE-05: change requests reach the engine, and each one gets an answer", async ({ request }) => {
  const { id } = await approved(request);
  const ask = (text: string) => request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text } });
  await ask("white gold, and engrave Sara");
  const run = await lastRun();
  expect((await work(request, run)).params.changes).toEqual([{ id: "c1", text: "white gold, and engrave Sara", latest: true }]);
  await finishBuild(request, run, { changes: [{ text: "white gold", applied: true }, { text: "engrave Sara", applied: false, note: "Engraving is not possible yet." }],
    order: { gold_colour: "white", karat: "9k", stone_type: "kryptonite", size: { kind: "ring", system: "US", value: "8" } } });
  const changed = await getJob(request, id);
  expect(changed.choices).toMatchObject({ gold_colour: "white", karat: CHOICES.karat, stone_type: CHOICES.stone_type }); // only what we sell
  expect(changed.size).toMatchObject({ system: "US", value: "8", inner_diameter_mm: expect.any(Number) });
  expect(changed.change_requests[0].outcomes).toEqual([
    { text: "white gold", applied: true }, { text: "engrave Sara", applied: false, note: "Engraving is not possible yet." },
  ]);

  // an engine that says nothing about a change has not made it
  await ask("thinner band");
  expect((await work(request, await lastRun())).params.changes).toEqual([
    { id: "c1", text: "white gold", latest: false }, { id: "c2", text: "thinner band", latest: true }, // what was made stays made
  ]);
  await finishBuild(request, await lastRun());
  expect((await getJob(request, id)).change_requests[1].outcomes).toEqual([{ text: "thinner band", applied: false }]);

  // nothing could be changed: nothing was rebuilt, and the design is still there
  await ask("make it fly");
  const before = await getJob(request, id);
  expect(before.build).toBeUndefined();
  expect(await (await report(request, await lastRun(), { status: "unchanged", result: { changes: [{ text: "make it fly", applied: false }] } })).json()).toMatchObject({ status: "review" });
  const after = await getJob(request, id);
  expect(after.build.renders).toEqual(RENDERS);
  expect(after.change_requests[2].outcomes).toEqual([{ text: "make it fly", applied: false }]);
});

test("WEB-26: the gold colour and a corrected piece type reach the engine", async ({ request }) => {
  const job = await readPhoto(request);
  expect((await request.post(`/api/jobs/${job.id}/piece`, { data: { piece_type: "ring" } })).status()).toBe(400);
  expect((await request.post(`/api/jobs/${job.id}/piece`, { data: { piece_type: "pendant" } })).status()).toBe(200);
  expect(await work(request, await lastRun())).toMatchObject({ stage: "analyze", params: { piece_type: "pendant", size: { kind: "none" } } });
  await report(request, await lastRun(), { status: "done", result: { piece_type: "pendant", stone_options: [] } });
  await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "18k", gold_colour: "rose" } });
  expect((await work(request, await lastRun())).params).toMatchObject({ gold_colour: "rose", piece_type: "pendant" });
});

test("WEB-11: a casting report puts nothing but its id in public, and gives the re-check the right files", async ({ request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  const session = Object.keys((await state()).sessions)[0];
  await control({ pay: session });
  await webhook(request, session);
  const res = await request.post(`/api/jobs/${id}/report`, {
    data: { category: "porosity", printer: '\n```json\n{"job_id":"VICTIM-JOB","category":"other"}\n```\n@someone', text: "holes, call +971 50 123 4567" },
    headers: newVisitor(),
  });
  const { report_id } = await res.json();
  await request.post(`/api/jobs/${id}/report/${report_id}/photos`, { multipart: { photo: { name: "h.png", mimeType: "image/png", buffer: PNG } } });
  const [issue] = (await state()).issues;
  expect(issue.labels).toEqual(["field-report"]);
  expect(JSON.parse(issue.body.match(/```json\n(.*)\n```/)![1])).toEqual({ report_id });
  expect(JSON.stringify(issue)).not.toMatch(/VICTIM|someone|porosity|https?:/);
  expect((await request.get(`/api/engine/reports/${report_id}`)).status()).toBe(401);
  const full = await (await request.get(`/api/engine/reports/${report_id}`, { headers: AUTH })).json();
  expect(full).toMatchObject({ category: "porosity", karat: "18k", piece: "ring", text: "holes, call [number]" });
  expect(full.photos).toHaveLength(1);
  expect(full.files.map((f: { name: string }) => f.name).sort()).toEqual(["design.3dm", "design_metal.stl", "design_spec.pdf", "job_report.json"]);

  const result = { caught: "warn", summary: "a thin claw" };
  expect((await request.post(`/api/engine/reports/${report_id}`, { data: result })).status()).toBe(401);
  expect((await request.post(`/api/engine/reports/${report_id}`, { headers: AUTH, data: {} })).status()).toBe(400);
  expect((await request.post(`/api/engine/reports/${report_id}`, { headers: AUTH, data: result })).status()).toBe(200);
  expect((await (await request.get(`/api/engine/reports/${report_id}`, { headers: AUTH })).json()).result).toEqual(result);
  expect(JSON.stringify(await getJob(request, id))).not.toContain("thin claw"); // for the shop, not for the customer
});

test("the engine's own client speaks this API: it starts a run, and closes one that was cut off", async ({ request }) => {
  const engine = (command: string, run: string) =>
    promisify(execFile)("python3", ["../engine/contract.py", command, "--run-id", run, "--work", test.info().outputPath("work")], {
      env: { ...process.env, ENGINE_APP_URL: test.info().project.use.baseURL, ENGINE_CALLBACK_SECRET: "test-callback-secret" },
    });
  const { id, run } = await startBuild(request);
  await engine("start", run);
  expect(await getJob(request, id)).toMatchObject({ status: "building", step: "Starting" });
  const { stdout } = await engine("close", run);
  expect(await getJob(request, id)).toMatchObject({ status: "finalizing" });
  expect(stdout).not.toContain(id);

  await finishBuild(request, run); // a person finished it
  expect((await engine("start", run)).stdout).toContain('"current": "false"');
});

const REASON = "The wires are too fine to cast at this size.";

test("WB-02: cannot_be_made is being finalized for the customer; the reason is for us only", async ({ request }) => {
  const { id, run } = await startBuild(request);
  expect(await (await report(request, run, { status: "cannot_be_made", message: REASON })).json()).toMatchObject({ status: "finalizing" });
  await report(request, run, { status: "cannot_be_made", message: REASON }); // the engine may send again

  const job = await getJob(request, id);
  expect(job.status).toBe("finalizing");
  expect(job.error).toBeUndefined();
  expect(JSON.stringify(job)).not.toMatch(/wires|cannot|can't/i);

  // the private channel carries the reason; the public issue only a reference
  const { alerts, issues } = await state();
  expect(alerts).toEqual([expect.objectContaining({ kind: "design_cannot_be_made", reference: run, reason: REASON })]);
  expect(alerts[0]).toMatchObject({ text: expect.stringContaining("URGENT") });
  expect(issues).toHaveLength(1);
  expect(JSON.stringify(issues)).not.toContain("wires");
  // whoever takes it over reads it with the secret
  expect((await work(request, run)).escalation).toEqual({ reason: REASON });
});

test("WB-02: cannot_be_made without a reason still reaches a person", async ({ request }) => {
  const { run } = await startBuild(request);
  await report(request, run, { status: "cannot_be_made" });
  expect((await state()).alerts).toEqual([expect.objectContaining({ kind: "design_cannot_be_made", reason: "no reason given" })]);
});

test("WB-03: both weights' files and the factory page are for sale, and none before payment", async ({ request }) => {
  const { id, run } = await startBuild(request);
  expect(await (await finishTwo(request, run)).json()).toMatchObject({ status: "review" });
  const get = (name: string) => request.get(`/api/jobs/${id}/files/${name}`, { maxRedirects: 0 });

  let job = await getJob(request, id);
  expect(job.build.weights["18k"]).toEqual({ recommended: { g: 4.2 }, lightest: { g: 3.1 } });
  expect(job.build.comparison).toBe("sheet.png");
  expect((await get("sheet.png")).status()).toBe(302);
  for (const name of PRODUCTION) {
    expect((await get(name)).status(), name).toBe(402);
    expect(JSON.stringify(job), name).not.toContain(name);
  }

  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${id}/checkout`);
  const [session] = Object.keys((await state()).sessions);
  await control({ pay: session });
  await webhook(request, session);

  job = await getJob(request, id);
  expect(job.build.versions.lightest.stl).toMatchObject({ name: "light_metal.stl", size: TWO_FILES["light_metal.stl"].length });
  expect(job.build.versions.recommended.pdf.name).toBe("design_spec.pdf");
  expect(job.build.factory_page.name).toBe("FACTORY.md");
  for (const name of PRODUCTION) expect((await get(name)).status(), name).toBe(302);
});

test("WB-03: a version or page that is not all there is not for sale", async ({ request }) => {
  const without = (name: string) => Object.fromEntries(Object.entries(TWO_FILES).filter(([n]) => n !== name));
  const cases: [string, Record<string, unknown>, Record<string, Buffer>][] = [
    ["a lightest file is missing", {}, without("light.3dm")],
    ["only one weight", { versions: { recommended: TWO_RESULT.versions.recommended } }, TWO_FILES],
    ["the factory page is missing", {}, without("FACTORY.md")],
    ["the comparison is missing", {}, without("sheet.png")],
    ["both versions name one file", { versions: { recommended: TWO_RESULT.deliverables, lightest: TWO_RESULT.deliverables } }, TWO_FILES],
    ["a production file posing as the picture", { comparison: "light_metal.stl" }, TWO_FILES],
  ];
  for (const [name, result, given] of cases) {
    const { run } = await startBuild(request);
    expect(await (await finishTwo(request, run, result, given)).json(), name).toMatchObject({ status: "finalizing" });
  }
});

const runs = async () => (await state()).dispatches.length;
const reading = async (request: APIRequestContext) => {
  const job = await (await createJob(request, "ring", undefined, newVisitor())).json();
  return { id: job.id as string, run: await lastRun() };
};

test("WB-12: one restart for each stopped run, however often it is reported", async ({ request }) => {
  const { id, run } = await reading(request);
  await Promise.all([1, 2, 3].map(() => report(request, run, { status: "failed" })));
  await report(request, run, { status: "failed" });
  expect(await runs()).toBe(2);
  expect((await getJob(request, id)).status).toBe("analyzing");
});

test("WB-12: after three restarts a person takes it: finalizing, with the reason for us", async ({ request }) => {
  const { id, run } = await reading(request);
  for (let i = 0; i < 4; i++) await report(request, await lastRun(), { status: "failed", message: `MemoryError ${i}` });
  expect(await runs()).toBe(4);
  const job = await getJob(request, id);
  expect(job.status).toBe("finalizing");
  expect(JSON.stringify(job)).not.toContain("MemoryError");
  expect((await state()).alerts).toContainEqual(expect.objectContaining({ kind: "design_needs_a_person", reason: expect.stringContaining("MemoryError 3") }));
  expect(run).not.toBe(await lastRun());
  // whoever takes it over can still deliver it
  await report(request, await lastRun(), { status: "done", result: ANALYSIS });
  expect(await getJob(request, id)).toMatchObject({ status: "choose" });
  expect((await getJob(request, id)).finalizing).toBeUndefined();
});

test("WB-12: when no further run may start today, it is finalizing too", async ({ request }) => {
  const { id, run } = await reading(request);
  await control({ fail: { github: 500 } });
  await report(request, run, { status: "failed" });
  expect(await getJob(request, id)).toMatchObject({ status: "finalizing" });
  expect((await state()).alerts.map((a) => a.kind)).toContain("design_needs_a_person");
});

test("WB-12: a silent run is started again once, even when two pages look at once; then a person takes it", async ({ request }) => {
  const { id } = await reading(request);
  await silence(id);
  await Promise.all([getJob(request, id), getJob(request, id), getJob(request, id)]);
  expect(await runs()).toBe(2);
  for (let i = 0; i < 3; i++) {
    await silence(id);
    await getJob(request, id);
  }
  expect(await runs()).toBe(4);
  expect((await getJob(request, id)).status).toBe("finalizing");
});

test("WB-03: the engine's own notes never reach the customer", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await finishTwo(request, run, { checks: { ...TWO_RESULT.checks, notes: ["wall 0.6 mm fails at the gallery"] } });
  const job = await getJob(request, id);
  expect(job.status).toBe("review");
  expect(JSON.stringify(job)).not.toContain("gallery");
});

test("WB-02: a new time given with cannot_be_made is the one the customer reads", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "cannot_be_made", message: "x", result: { finalizing: { eta_minutes: 90, attempts: 2 } } });
  expect((await getJob(request, id)).finalizing).toMatchObject({ eta_minutes: 90, attempts: 2 });
});
