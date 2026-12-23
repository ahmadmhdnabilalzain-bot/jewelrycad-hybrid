import { expect, test } from "@playwright/test";
import { createJob } from "../helpers";
import { approved, AUTH, BUILD_FILES, BUILD_RESULT, CHOICES, control, finishBuild, getJob, lastRun, newVisitor, readPhoto, report, sendFiles, startBuild, state, webhook } from "./shop";

test.beforeEach(() => control({ reset: true }));

test("WEB-01: a late or repeated engine report never undoes a payment", async ({ request }) => {
  const { id, run } = await startBuild(request);
  const files = await sendFiles(request, run, BUILD_FILES);
  const done = { status: "done", result: BUILD_RESULT, files };
  await Promise.all([report(request, run, done), report(request, run, done), report(request, run, done)]);
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${id}/checkout`);
  const session = Object.keys((await state()).sessions)[0];
  await control({ pay: session });

  // the payment and three late repeats at the same moment
  const [paid, ...late] = await Promise.all([webhook(request, session), report(request, run, done), report(request, run, done), report(request, run, { status: "failed" })]);
  expect(paid.status()).toBe(200);
  for (const r of late) expect(await r.json()).toMatchObject({ ok: true, ignored: expect.any(String) });
  expect(await getJob(request, id)).toMatchObject({ status: "paid", paid: true });
  expect((await request.get(`/api/jobs/${id}/files/design_metal.stl`, { maxRedirects: 0 })).status()).toBe(302);
});

test("WEB-01: parallel changes to one job are all kept", async ({ request }) => {
  const { id, run } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  const session = Object.keys((await state()).sessions)[0];
  await control({ pay: session });
  await webhook(request, session);
  const send = (category: string) => request.post(`/api/jobs/${id}/report`, { data: { category }, headers: newVisitor() });
  const answers = await Promise.all(["porosity", "other", "size_wrong", "stone_loose"].map(send));
  expect(answers.map((r) => r.status())).toEqual([200, 200, 200, 200]);
  const job = await getJob(request, id);
  expect(job.field_reports.map((r: { category: string }) => r.category).sort()).toEqual(["other", "porosity", "size_wrong", "stone_loose"]);
  expect(job.paid).toBe(true);
  expect(run).toBeTruthy();
});

test("WEB-01: a report from an older run is ignored", async ({ request }) => {
  const { id, run: old } = await startBuild(request);
  await finishBuild(request, old);
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  expect(await lastRun()).not.toBe(old);
  expect(await (await report(request, old, { status: "failed" })).json()).toMatchObject({ ignored: expect.any(String) });
  expect((await getJob(request, id)).status).toBe("building");
  expect((await request.get(`/api/engine/runs/${old}`, { headers: AUTH })).status()).toBe(409);
});

test("WEB-08: two submits at once start one build", async ({ request }) => {
  const job = await readPhoto(request);
  const before = (await state()).dispatches.length;
  await control({ slowWrites: 100 });
  const answers = await Promise.all([1, 2, 3].map(() => request.post(`/api/jobs/${job.id}/choices`, { data: CHOICES })));
  expect(answers.map((r) => r.status()).sort()).toEqual([200, 409, 409]);
  expect((await state()).dispatches.length).toBe(before + 1);
});

test("WEB-08: when GitHub refuses, the choices stay open and nothing internal is shown", async ({ request }) => {
  const job = await readPhoto(request);
  await control({ fail: { github: 401 } });
  const refused = await request.post(`/api/jobs/${job.id}/choices`, { data: CHOICES });
  expect(refused.status()).toBe(502);
  expect(await refused.text()).not.toMatch(/token|github|HTTP|401/i);
  expect((await getJob(request, job.id)).status).toBe("choose");
  await control({ fail: {} });
  expect((await request.post(`/api/jobs/${job.id}/choices`, { data: CHOICES })).status()).toBe(200);
});

test("WEB-01: a storage outage is an error to retry, not a missing design", async ({ request }) => {
  const job = await (await createJob(request, "ring", undefined, newVisitor())).json();
  const run = await lastRun();
  await control({ fail: { blob: 400 } });
  expect((await request.get(`/api/jobs/${job.id}`)).status()).toBe(500);
  expect((await report(request, run, { status: "running" })).status()).toBe(500);
  await control({ fail: {} });
  expect((await getJob(request, job.id)).status).toBe("analyzing");
});
