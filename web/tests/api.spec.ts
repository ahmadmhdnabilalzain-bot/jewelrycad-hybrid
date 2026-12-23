import { expect, test } from "@playwright/test";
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
  const report = (fields: Record<string, string>) =>
    request.post(`/api/jobs/${job.id}/report`, { data: fields });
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
    printer: "Asiga Max\n```json\n{}",
    text: "holes under the head, call me at +971 50 123 4567 or a@b.com",
  });
  expect(ok.status()).toBe(200);
  const body = await ok.json();
  expect(body.report_id).toMatch(/^[0-9a-f-]{36}$/);
  expect(body.field_reports).toHaveLength(1);
  expect(body.field_reports[0]).toMatchObject({ category: "porosity", karat: "21k", part: "head", printer: "Asiga Max json {}" });
  expect(body.field_reports[0].text).not.toContain("a@b.com");
  expect(body.field_reports[0].text).not.toContain("123 4567");
  expect(body.field_reports[0].photos).toBeUndefined();

  // photos follow one at a time, at most four, and are not customer-viewable files
  const photo = () => request.post(`/api/jobs/${job.id}/report/${body.report_id}/photos`, { multipart: { photo: { name: "holes.png", mimeType: "image/png", buffer: PNG } } });
  expect((await Promise.all([1, 2, 3, 4, 5].map(photo))).map((r) => r.status()).sort()).toEqual([200, 200, 200, 200, 400]);
  expect((await request.get(`/api/jobs/${job.id}/files/job_report.json`)).status()).toBe(404);
});

test("files are only served through links signed for that file", async ({ request }) => {
  const job = await (await createJob(request)).json();
  const res = await request.get(`/api/jobs/${job.id}/files/${job.photo}`, { maxRedirects: 0 });
  expect(res.status()).toBe(302);
  const link = new URL(res.headers().location);
  expect(link.href).not.toContain(job.id); // the customer's key is in no file link
  expect((await request.get(link.href)).status()).toBe(200);
  for (const [key, value] of [["path", "jobs/x/job.json"], ["exp", "9999999999"], ["sig", "deadbeef"]]) {
    const forged = new URL(link);
    forged.searchParams.set(key, value);
    expect((await request.get(forged.href)).status()).toBe(403);
  }
  expect((await request.put(link.href, { data: "x" })).status()).toBe(403);
});
