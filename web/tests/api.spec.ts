import { expect, test, type APIRequestContext } from "@playwright/test";
import { createJob, PNG, waitForStatus } from "./helpers";

test("health reports mock engine and local storage", async ({ request }) => {
  const h = await (await request.get("/api/health")).json();
  expect(h).toMatchObject({ ok: true, engine: "mock", payments: "mock", storage: "local" });
});

test("rejects a bad ring size and a missing photo", async ({ request }) => {
  expect((await createJob(request, "ring", { kind: "ring", system: "US", value: "99" })).status()).toBe(400);
  const res = await request.post("/api/jobs", { multipart: { piece_type: "ring" } });
  expect(res.status()).toBe(400);
});

test("production files are locked until payment", async ({ request }) => {
  const job = await (await createJob(request)).json();
  await waitForStatus(request, job.id, "choose");
  const choose = await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "18k", weight_version: "recommended", stone_type: "cz" } });
  expect(choose.ok()).toBe(true);
  const review = await waitForStatus(request, job.id, "review", 45_000);
  expect(review.build.renders.length).toBeGreaterThanOrEqual(6);
  expect(review.build.deliverables).toBeUndefined();
  expect((await request.get(`/api/jobs/${job.id}/files/design_metal.stl`)).status()).toBe(402);
  expect((await request.get(`/api/jobs/${job.id}/files/${review.build.renders[0]}`)).status()).toBe(200);
  // cannot pay before approving
  expect((await request.post(`/api/jobs/${job.id}/checkout`)).status()).toBe(409);
  await request.post(`/api/jobs/${job.id}/review`, { data: { action: "approve" } });
  expect((await request.post(`/api/jobs/${job.id}/confirm`, { data: {} })).status()).toBe(402);
  const paid = await (await request.post(`/api/jobs/${job.id}/confirm`, { data: { mock: true } })).json();
  expect(paid.paid).toBe(true);
  expect((await request.get(`/api/jobs/${job.id}/files/design_metal.stl`)).status()).toBe(200);
});

test("casting reports only on delivered orders, validated, with no internal fields", async ({ request }) => {
  const job = await (await createJob(request)).json();
  await waitForStatus(request, job.id, "choose");
  await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "21k", weight_version: "recommended", stone_type: "cz" } });
  const report = (fields: Record<string, string | { name: string; mimeType: string; buffer: Buffer }>) =>
    request.post(`/api/jobs/${job.id}/report`, { multipart: fields });
  expect((await report({ category: "porosity" })).status()).toBe(409);   // not delivered yet
  await waitForStatus(request, job.id, "review", 45_000);
  await request.post(`/api/jobs/${job.id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${job.id}/confirm`, { data: { mock: true } });
  expect((await report({ category: "melted" })).status()).toBe(400);
  expect((await report({ category: "porosity", karat: "9k" })).status()).toBe(400);
  expect((await report({ category: "porosity", part: "elsewhere" })).status()).toBe(400);
  const ok = await report({
    category: "porosity",
    part: "head",
    printer: "Asiga Max",
    text: "holes under the head, call me at +971 50 123 4567 or a@b.com",
    photos: { name: "holes.png", mimeType: "image/png", buffer: PNG },
  });
  expect(ok.status()).toBe(200);
  const body = await ok.json();
  expect(body.report_id).toMatch(/^[0-9a-f]{8}$/);
  expect(body.field_reports).toHaveLength(1);
  expect(body.field_reports[0]).toMatchObject({ category: "porosity", karat: "21k", part: "head", printer: "Asiga Max" });
  expect(body.field_reports[0].text).not.toContain("a@b.com");
  expect(body.field_reports[0].text).not.toContain("123 4567");
  expect(body.field_reports[0].issue).toBeUndefined();
  expect(body.field_reports[0].photos).toBeUndefined();
  // the report photo is stored with the order but is not a customer-viewable file
  expect((await request.get(`/api/jobs/${job.id}/files/report-${body.report_id}-1.png`)).status()).toBe(404);
});

test("engine callbacks need the secret and ignore stale attempts", async ({ request }) => {
  const job = await (await createJob(request)).json();
  const body = { job_id: job.id, stage: "analyze", attempt: job.attempt, status: "running", progress: 0.5, step: "x" };
  expect((await request.post("/api/engine/callback", { data: body })).status()).toBe(401);
  expect((await request.post("/api/engine/callback", { data: body, headers: { Authorization: "Bearer wrong" } })).status()).toBe(401);
  const stale = await request.post("/api/engine/callback", {
    data: { ...body, attempt: job.attempt + 7 },
    headers: { Authorization: "Bearer test-callback-secret" },
  });
  expect(await stale.json()).toMatchObject({ ok: true, ignored: expect.any(String) });
});

test("engine input URLs must be signed", async ({ request }) => {
  const job = await (await createJob(request)).json();
  const exp = Math.floor(Date.now() / 1000) + 600;
  expect((await request.get(`/api/engine/file/${job.id}/${job.photo}?exp=${exp}&sig=deadbeef`)).status()).toBe(403);
  expect((await request.get(`/api/jobs/${job.id}/files/../job.json`)).status()).toBeGreaterThanOrEqual(400);
});

const AUTH = { Authorization: "Bearer test-callback-secret" };

/** A job whose build the test drives by hand: the mock engine is out of the way once a finalizing report lands. */
async function startBuild(request: APIRequestContext) {
  const job = await (await createJob(request)).json();
  await waitForStatus(request, job.id, "choose");
  const choose = await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "18k", weight_version: "recommended", stone_type: "cz" } });
  return (await choose.json()) as { id: string; attempt: number };
}

test("a build the engine is still verifying is finalizing: no failure, no files, no payment, then review", async ({ request }) => {
  const building = await startBuild(request);
  const res = await request.post("/api/engine/callback", {
    data: {
      job_id: building.id, stage: "build", attempt: building.attempt, status: "finalizing",
      message: "Your design is being finalized. Our engine is still perfecting and checking it.",
      result: { finalizing: { eta_minutes: 240, attempts: 9 } },
    },
    headers: AUTH,
  });
  expect(await res.json()).toMatchObject({ ok: true, status: "finalizing" });
  const j = await (await request.get(`/api/jobs/${building.id}`)).json();
  expect(j.status).toBe("finalizing");
  expect(j.error).toBeUndefined();
  expect(j.stale).toBe(false);
  expect(j.finalizing).toMatchObject({ eta_minutes: 240, attempts: 9 });
  expect(j.finalizing.eta_at - Date.now()).toBeGreaterThan(230 * 60_000);
  expect(j.build).toBeUndefined();
  expect((await request.post(`/api/jobs/${building.id}/checkout`)).status()).toBe(409);
  expect((await request.post(`/api/jobs/${building.id}/confirm`, { data: { mock: true } })).status()).toBe(409);
  expect((await request.get(`/api/jobs/${building.id}/files/design_metal.stl`)).status()).toBeGreaterThanOrEqual(400);
  expect((await request.post(`/api/jobs/${building.id}/retry`)).status()).toBe(409);
  // the mock engine does not finish an escalated build on its own
  await new Promise((r) => setTimeout(r, 2500));
  expect((await (await request.get(`/api/jobs/${building.id}`)).json()).status).toBe("finalizing");

  // later the escalation delivers verified files for the same attempt: the customer reviews as usual
  const renders = Array.from({ length: 6 }, (_, i) => `render_0${i + 1}.png`);
  const done = await request.post("/api/engine/callback", {
    data: {
      job_id: building.id, stage: "build", attempt: building.attempt, status: "done", step: "Done",
      result: { renders, deliverables: { stl: "design_metal.stl" }, checks: { castable: true } },
      files: [
        ...renders.map((name) => ({ name, data_base64: PNG.toString("base64"), content_type: "image/png" })),
        { name: "design_metal.stl", data_base64: Buffer.from("solid x\nendsolid x\n").toString("base64") },
      ],
    },
    headers: AUTH,
  });
  expect(await done.json()).toMatchObject({ ok: true, status: "review" });
  const review = await (await request.get(`/api/jobs/${building.id}`)).json();
  expect(review.build.renders).toEqual(renders);
  expect(review.finalizing).toBeUndefined();
  expect((await request.get(`/api/jobs/${building.id}/files/design_metal.stl`)).status()).toBe(402);
});

test("a legacy needs_attention without photo: true is finalizing, never a failure", async ({ request }) => {
  const building = await startBuild(request);
  const res = await request.post("/api/engine/callback", {
    data: {
      job_id: building.id, stage: "build", attempt: building.attempt, status: "needs_attention",
      message: "We couldn't make this design to our quality standard automatically. You haven't been charged.",
      result: { needs_attention: { reasons: ["the 3D model didn't match your photo closely enough"], attempts: 4 } },
    },
    headers: AUTH,
  });
  expect(await res.json()).toMatchObject({ ok: true, status: "finalizing" });
  const j = await (await request.get(`/api/jobs/${building.id}`)).json();
  expect(j.status).toBe("finalizing");
  expect(j.error).toBeUndefined();
  expect(j.attention).toBeUndefined();
  expect(JSON.stringify(j)).not.toContain("couldn't");
  expect(j.finalizing.eta_minutes).toBe(240);
  expect((await request.post(`/api/jobs/${building.id}/checkout`)).status()).toBe(409);
});

test("a photo too poor to use asks for a clearer photo", async ({ request }) => {
  const job = await (await createJob(request)).json();
  const res = await request.post("/api/engine/callback", {
    data: {
      job_id: job.id, stage: "analyze", attempt: job.attempt, status: "needs_attention",
      message: "Please upload a sharper photo of the piece. You haven't been charged.",
      result: { needs_attention: { photo: true, reasons: ["a sharper photo, in focus"] } },
    },
    headers: AUTH,
  });
  expect(await res.json()).toMatchObject({ ok: true, status: "needs_attention" });
  const j = await (await request.get(`/api/jobs/${job.id}`)).json();
  expect(j.status).toBe("needs_attention");
  expect(j.attention.reasons).toEqual(["a sharper photo, in focus"]);
  expect((await request.post(`/api/jobs/${job.id}/checkout`)).status()).toBe(409);
});
