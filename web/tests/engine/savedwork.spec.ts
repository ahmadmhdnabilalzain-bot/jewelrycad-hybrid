import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { promisify } from "node:util";
import { expect, test, type APIRequestContext } from "@playwright/test";
import { FAKE_URL } from "../../playwright.config";
import { createJob, PNG } from "../helpers";
import { approved, AUTH, BUILD_FILES, BUILD_RESULT, CHOICES, control, finishBuild, getJob, lastRun, newVisitor, readPhoto, report, sendFiles, silence, startBuild, state, webhook, work } from "./shop";

test.beforeEach(() => control({ reset: true }));

const book = (request: APIRequestContext, run: string, records: unknown, headers: Record<string, string> = AUTH) =>
  request.post(`/api/engine/runs/${run}/records`, { headers, data: { records } });

/** What the engine downloads: the bytes behind a signed link. */
async function content(url: string): Promise<string> {
  const u = new URL(url);
  expect(u.searchParams.get("vercel-blob-signature")).toBeTruthy();
  return (await fetch(`${FAKE_URL}${u.pathname}${u.search}`, { headers: { "x-fake-host": u.hostname } })).text();
}

async function startVariations(request: APIRequestContext) {
  const { id } = await readPhoto(request);
  expect((await request.post(`/api/jobs/${id}/choices`, { data: { ...CHOICES, variations: true } })).status()).toBe(200);
  return { id, run: await lastRun() };
}

const RECORDS = { "credits.json": '{"spent": 10}', "ab12/v2.c1.task.json": '{"task_id": "t1"}' };

test("ORCH-02: a variations run that failed leaves its paid work to the next run of the same design, and to no other", async ({ request }) => {
  const { run } = await startVariations(request);
  expect((await work(request, run)).saved_from).toBeUndefined();
  expect((await book(request, run, RECORDS)).status()).toBe(200);
  const files = await sendFiles(request, run, { "work.zip": Buffer.from("PK paid pictures"), "engine.log": Buffer.from("log") });
  expect(await (await report(request, run, { status: "failed", files })).json()).toMatchObject({ status: "varying" });
  expect((await state()).alerts).toMatchObject([{ kind: "stage_stopped", reference: run }]);

  const second = await lastRun();
  expect(second).not.toBe(run);
  const w = await work(request, second);
  expect(w).toMatchObject({ stage: "variations", saved_from: { run_id: run, attempt: 2 }, records: RECORDS });
  const zip = w.saved_files.find((f: { name: string }) => f.name === "work.zip");
  expect(await content(zip.url)).toBe("PK paid pictures");
  expect(zip.sha256).toBe(createHash("sha256").update("PK paid pictures").digest("hex"));

  // a run that saved nothing itself does not lose what is there
  await report(request, second, { status: "failed" });
  expect((await work(request, await lastRun())).records).toEqual(RECORDS);

  // another photo is another design
  const other = await startVariations(request);
  const fresh = await work(request, other.run);
  expect([fresh.saved_from, fresh.saved_files, fresh.records]).toEqual([undefined, undefined, undefined]);
  // and the paid work of one stage is not another one's
  const done = await sendFiles(request, other.run, { "variation_v1.png": PNG });
  await book(request, other.run, RECORDS);
  await report(request, other.run, { status: "done", files: done, result: { variations: [{ id: "v1", title: "Oval", image: "variation_v1.png" }] } });
  await request.post(`/api/jobs/${other.id}/variation`, { data: { variation_id: "v1" } });
  expect(await work(request, await lastRun())).toMatchObject({ stage: "build" });
  expect((await work(request, await lastRun())).records).toBeUndefined();
});

test("ORCH-02: a run that was killed has booked its paid requests before it sent them", async ({ request }) => {
  const { id, run } = await startVariations(request);
  await book(request, run, { "credits.json": "{}" });
  await book(request, run, RECORDS);
  await silence(id);
  expect(await getJob(request, id)).toMatchObject({ status: "varying", stale: false }); // looking at it starts it again
  expect(await work(request, await lastRun())).toMatchObject({ saved_from: { run_id: run }, records: RECORDS });

  // the engine's own client books the same way, and the old run is told that nobody waits for it, before it pays for anything
  const client = (id: string) =>
    promisify(execFile)("python3", ["-c", "import sys; sys.path.insert(0, '../engine'); import contract; contract.App(sys.argv[1]).book({'credits.json': '{\"spent\": 20}'})", id], {
      env: { ...process.env, ENGINE_APP_URL: test.info().project.use.baseURL, ENGINE_CALLBACK_SECRET: "test-callback-secret" },
    });
  await expect(client(run)).rejects.toThrow("NotCurrent");
  expect((await work(request, await lastRun())).records).toEqual(RECORDS);
  await client(await lastRun());
  expect((await work(request, await lastRun())).records).toEqual({ "credits.json": '{"spent": 20}' });
});

test("ORCH-02: a build that is started again and a change round get the paid mesh back", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const booked = { "tripo/ledger.json": "[]" };
  await book(request, run, booked);
  await silence(id);
  await request.post(`/api/jobs/${id}/retry`);
  const second = await lastRun();
  expect((await work(request, second)).records).toEqual(booked);

  const files = await sendFiles(request, second, { ...BUILD_FILES, "work.zip": Buffer.from("PK mesh") });
  expect(await (await report(request, second, { status: "done", result: BUILD_RESULT, files })).json()).toMatchObject({ status: "review" });
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  const w = await work(request, await lastRun());
  expect(w).toMatchObject({ saved_from: { run_id: second }, records: booked, saved_files: [{ name: "work.zip" }] });
  expect(await content(w.saved_files[0].url)).toBe("PK mesh");
});

test("ORCH-02: the engine's own work reaches no page, no link and no report", async ({ request }) => {
  const { id, run } = await startBuild(request);
  await book(request, run, { "tripo/ledger.json": '["SECRET-RECORD"]' });
  const files = await sendFiles(request, run, { ...BUILD_FILES, "work.zip": Buffer.from("PK"), "engine.log": Buffer.from("log") });
  // not even when the engine lists them among the results
  const result = { ...BUILD_RESULT, renders_metal_only: ["work.zip"], previews: { "render_01.png": "engine.log" } };
  await report(request, run, { status: "done", files, result });
  const closed = async () => {
    const page = JSON.stringify(await getJob(request, id));
    expect(page).not.toMatch(/work\.zip|engine\.log|SECRET-RECORD|saved_work/);
    for (const name of ["work.zip", "engine.log"]) expect((await request.get(`/api/jobs/${id}/files/${name}`, { maxRedirects: 0 })).status()).toBe(404);
  };
  await closed();
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${id}/checkout`);
  const session = Object.keys((await state()).sessions)[0];
  await control({ pay: session });
  await webhook(request, session);
  expect((await getJob(request, id)).status).toBe("paid");
  await closed();
  const { report_id } = await (await request.post(`/api/jobs/${id}/report`, { data: { category: "porosity" } })).json();
  const full = await (await request.get(`/api/engine/reports/${report_id}`, { headers: AUTH })).json();
  expect(full.files.map((f: { name: string }) => f.name)).not.toContain("work.zip");
});

test("ORCH-02: a file that names itself a deliverable cannot be the engine's work", async ({ request }) => {
  const { run } = await startBuild(request);
  const files = await sendFiles(request, run, { ...BUILD_FILES, "work.zip": Buffer.from("PK") });
  const result = { ...BUILD_RESULT, deliverables: { ...BUILD_RESULT.deliverables, stl: "work.zip" } };
  expect(await (await report(request, run, { status: "done", files, result })).json()).toMatchObject({ status: "finalizing" });
});

test("ORCH-02: paid records are only taken from the engine, and only as small plain text", async ({ request }) => {
  const { run } = await startVariations(request);
  expect((await book(request, run, RECORDS, {})).status()).toBe(401);
  for (const bad of [undefined, [], "x", { "../job.json": "{}" }, { "/etc/x": "{}" }, { "a//b": "{}" }, { "a.json": 1 }, { "a.json": "x".repeat(600_000) }])
    expect((await book(request, run, bad)).status(), JSON.stringify(bad)?.slice(0, 40)).toBe(422);
  expect((await work(request, run)).records).toBeUndefined();
});

test("ORCH-02: what a finished build saved is still there after the design was approved and changed", async ({ request }) => {
  const { id, run } = await approved(request);
  expect((await work(request, run)).error).toBe("not the current run");
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  await book(request, await lastRun(), { "tripo/ledger.json": "[1]" });
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "wider band" } });
  expect((await work(request, await lastRun())).records).toEqual({ "tripo/ledger.json": "[1]" });
});

test("WB-12: every restart by the app and the change round after them get all the paid work, so nothing is bought twice", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const first = { "tripo/ledger.json": "[1]" };
  const both = { ...first, "tripo/two.json": "[2]" };
  await book(request, run, first);

  // silent: looking at the page starts it again
  await silence(id);
  await getJob(request, id);
  const second = await lastRun();
  expect(second).not.toBe(run);
  expect(await work(request, second)).toMatchObject({ records: first });
  await book(request, second, both);
  const files = await sendFiles(request, second, { "work.zip": Buffer.from("PK mesh"), "engine.log": Buffer.from("log") });
  await report(request, second, { status: "running", files }); // an archive sent along the way is kept too
  await report(request, second, { status: "finalizing", files });

  // a later run that saves nothing loses nothing
  await report(request, second, { status: "done", result: BUILD_RESULT, files: await sendFiles(request, second, BUILD_FILES) });
  expect((await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } })).status()).toBe(200);
  const third = await lastRun();
  await silence(id);
  await getJob(request, id);
  const fourth = await lastRun();
  expect(fourth).not.toBe(third);
  const w = await work(request, fourth);
  expect(w).toMatchObject({ stage: "build", records: both });
  expect(w.saved_files.map((f: { name: string }) => f.name).sort()).toEqual(["engine.log", "work.zip"]);
  expect(await content(w.saved_files.find((f: { name: string }) => f.name === "work.zip").url)).toBe("PK mesh");
});

test("WB-12: work saved by a running report survives a lost machine, the latest one", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const zip = (name: string, text: string) => sendFiles(request, run, { [name]: Buffer.from(text) });
  const save = async (name: string, text: string) =>
    expect((await report(request, run, { status: "running", step: "Designing your piece", files: await zip(name, text) })).status()).toBe(200);
  await save("work-1.zip", "first checkpoint");
  await save("work-2.zip", "the second, longer checkpoint");
  await zip("work-3.zip", "uploaded, and the machine died before saying so");

  await silence(id);
  await getJob(request, id);
  const [saved] = (await work(request, await lastRun())).saved_files;
  expect(saved).toMatchObject({ name: "work.zip", size: "the second, longer checkpoint".length });
  expect(saved.sha256).toBe(createHash("sha256").update("the second, longer checkpoint").digest("hex"));
});

const hash = (text: string) => createHash("sha256").update(text).digest("hex");

for (const stage of ["analyze", "variations", "build"] as const) {
  test(`WB-12: the machine is lost during ${stage}: the next run gets what was saved while it ran`, async ({ request }) => {
    let id: string;
    if (stage === "build") ({ id } = await startBuild(request));
    else if (stage === "analyze") {
      const created = await createJob(request, "ring", undefined, newVisitor());
      ({ id } = await created.json());
    } else ({ id } = await startVariations(request));
    const run = await lastRun();
    expect((await work(request, run)).stage).toBe(stage);
    const text = `paid work of ${stage}`;
    const files = await sendFiles(request, run, { "work-1.zip": Buffer.from(text) });
    const running = { status: "running", step: "Working", files };
    // the same report, and the same file, sent twice: kept once
    for (let i = 0; i < 2; i++) expect((await report(request, run, running)).status()).toBe(200);
    await sendFiles(request, run, { "work-1.zip": Buffer.from(text) });
    expect((await report(request, run, running)).status()).toBe(200);

    await silence(id);
    await getJob(request, id);
    const next = await work(request, await lastRun());
    expect(next).toMatchObject({ stage, saved_from: { run_id: run } });
    expect(next.saved_files).toHaveLength(1);
    expect(next.saved_files[0].sha256).toBe(hash(text));
  });
}

test("WB-12: a wrong token saves nothing during a run", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const headers = { Authorization: "Bearer wrong" };
  const files = [{ name: "work-1.zip", size: 1 }];
  expect((await request.post(`/api/engine/runs/${run}/files`, { headers, data: { files } })).status()).toBe(401);
  expect((await request.post(`/api/engine/runs/${run}/report`, { headers, data: { status: "running", files } })).status()).toBe(401);
  await silence(id);
  await getJob(request, id);
  expect((await work(request, await lastRun())).saved_files).toBeUndefined();
});
