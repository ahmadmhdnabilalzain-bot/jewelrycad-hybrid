import { createHash, createHmac } from "node:crypto";
import { expect, test } from "@playwright/test";
import { FAKE_URL } from "../../playwright.config";
import { createJob } from "../helpers";
import { CHOICES, control, finishBuild, getJob, lastRun, newVisitor, readPhoto, state } from "./shop";

test.beforeEach(() => control({ reset: true }));

test("WEB-07: one visitor can start only so many designs a day, also all at once", async ({ request }) => {
  const visitor = newVisitor();
  const answers = await Promise.all(Array.from({ length: 6 }, () => createJob(request, "ring", undefined, visitor)));
  expect(answers.map((r) => r.status()).sort()).toEqual([201, 201, 201, 429, 429, 429]);
  expect((await state()).dispatches).toHaveLength(3);
  expect((await createJob(request, "ring", undefined, newVisitor())).status()).toBe(201);
  // visitors are counted, their addresses are not kept
  expect(JSON.stringify((await state()).blobs)).not.toContain(visitor["x-real-ip"]);
});

/** The day's builds counted so far, over all visitors. */
const buildsToday = async (): Promise<number> => {
  const res = await fetch(`${FAKE_URL}/_blob?path=limits/${new Date().toISOString().slice(0, 10)}/all-builds.json`);
  return res.ok ? (await res.json()).count : 0;
};

test("WEB-07: only a request that starts a build counts towards the day's builds", async ({ request }) => {
  const { id } = await readPhoto(request);
  const [before, counted] = [(await state()).dispatches.length, await buildsToday()];
  await control({ slowWrites: 100 });
  const answers = await Promise.all(Array.from({ length: 8 }, () => request.post(`/api/jobs/${id}/choices`, { data: CHOICES })));
  expect(answers.filter((r) => r.status() === 200)).toHaveLength(1);
  expect((await state()).dispatches.length).toBe(before + 1);
  expect(await buildsToday()).toBe(counted + 1);
});

test("WEB-07: one visitor can use only a share of the day's builds, over all their designs", async ({ request }) => {
  const visitor = newVisitor();
  const [first, second] = [await readPhoto(request, visitor), await readPhoto(request, visitor)];
  await request.post(`/api/jobs/${first.id}/choices`, { data: CHOICES });
  for (let round = 0; round < 5; round++) {
    await finishBuild(request, await lastRun());
    expect((await request.post(`/api/jobs/${first.id}/review`, { data: { action: "changes", text: "white gold" } })).status()).toBe(200);
  }
  const dispatched = (await state()).dispatches.length;
  expect((await request.post(`/api/jobs/${second.id}/choices`, { data: CHOICES })).status()).toBe(429);
  expect((await getJob(request, second.id)).status).toBe("choose"); // nothing is lost: it can be started tomorrow
  expect((await state()).dispatches).toHaveLength(dispatched);
  const other = await readPhoto(request);
  expect((await request.post(`/api/jobs/${other.id}/choices`, { data: CHOICES })).status()).toBe(200);
});

test("WEB-07: a visitor stays the same visitor on every day, so designs from several days share one daily limit", async ({ request }) => {
  const visitor = newVisitor();
  const { id } = await readPhoto(request, visitor);
  const ref = createHash("sha256").update(`job:${id}`).digest("hex").slice(0, 32);
  const { client } = await (await fetch(`${FAKE_URL}/_blob?path=jobs/${ref}/job.json`)).json();
  // made from the address and the secret alone: nothing in it changes with the date
  expect(client).toBe(createHmac("sha256", "test-callback-secret").update(visitor["x-real-ip"]).digest("hex").slice(0, 24));
});
