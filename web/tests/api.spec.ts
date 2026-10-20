import { expect, test } from "@playwright/test";
import { createJob, waitForStatus } from "./helpers";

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
