import { expect, test } from "@playwright/test";
import { createJob } from "../helpers";
import { control, newVisitor, state } from "./shop";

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
