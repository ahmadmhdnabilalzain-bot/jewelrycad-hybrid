// Every kind of jewelry, not only rings: what it is and its size are the customer's or the photo's word, never a guess.
import { expect, test } from "@playwright/test";
import { createJob } from "../helpers";
import { ANALYSIS, CHOICES, control, getJob, lastRun, newVisitor, report, work } from "./shop";

test.beforeEach(() => control({ reset: true }));

const choices = (id: string, more: Record<string, unknown> = {}) => [`/api/jobs/${id}/choices`, { data: { ...CHOICES, ...more } }] as const;

test("a photo that does not say what it is: the customer is asked, and no ring is stored", async ({ page, request }) => {
  const job = await (await createJob(request, "auto", null, newVisitor())).json();
  expect(await (await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: "brooch" } })).json()).toMatchObject({ status: "choose" });
  const asked = await getJob(request, job.id);
  expect([asked.piece_type, asked.analysis]).toEqual(["auto", undefined]);
  expect((await request.post(...choices(job.id))).status()).toBe(409);
  await page.goto(`/design/${job.id}`);
  await page.getByLabel("What is it?").selectOption("earrings");
  await page.getByRole("button", { name: "Look again" }).click();
  await expect(page.getByRole("heading", { name: "Reading your photo" })).toBeVisible();
  expect((await work(request, await lastRun())).params).toMatchObject({ piece_type: "earrings", size: { kind: "none" } });
});

test("an answer without a piece keeps the customer's own word", async ({ request }) => {
  const job = await (await createJob(request, "pendant", { kind: "none" }, newVisitor())).json();
  await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: undefined } });
  expect((await getJob(request, job.id)).analysis.piece_type).toBe("pendant");
});

const LENGTH = { kind: "length", value: 18, unit: "cm" };
for (const [said, size, read, next] of [
  ["bracelet", LENGTH, "bracelet", undefined],
  ["bracelet", LENGTH, "bangle", { kind: "length", value: 21, unit: "cm" }], // around the hand, not along the wrist
  ["ring", { kind: "ring", system: "US", value: "7" }, "earrings", undefined],
  ["ring", { kind: "ring", system: "US", value: "7" }, "necklace", { kind: "length", value: 45, unit: "cm" }],
  ["auto", null, "pendant", undefined],
] as const)
  test(`the order of a ${read} said to be ${said} carries its own size`, async ({ request }) => {
    const job = await (await createJob(request, said, size, newVisitor())).json();
    await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: read } });
    const sent = await request.post(...choices(job.id));
    expect(sent.status()).toBe(next ? 400 : 200);
    if (next) expect((await request.post(...choices(job.id, { size: next }))).status()).toBe(200);
    const params = (await work(request, await lastRun())).params;
    expect(params.piece_type).toBe(read);
    const wanted = next ?? (said === read ? size : { kind: "none" });
    expect(params.size).toMatchObject(wanted as Record<string, unknown>);
  });

test("a length nobody can wear is refused", async ({ request }) => {
  for (const [piece, value] of [["bracelet", 95], ["bangle", 13], ["necklace", 20]] as const)
    expect((await createJob(request, piece, { kind: "length", value, unit: "cm" }, newVisitor())).status()).toBe(400);
});
