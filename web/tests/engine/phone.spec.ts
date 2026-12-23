// The customer's way on a phone, for the pieces that are not rings, through the same reports the engine sends.
import { devices, expect, test, type Page } from "@playwright/test";
import { createJob } from "../helpers";
import { ANALYSIS, BUILD_RESULT, BUILD_FILES, CHOICES, control, lastRun, newVisitor, picturesLoad, report, sendFiles, servePictures, state, webhook, finishTwo, startBuild, TWO_RESULT } from "./shop";

test.use({ ...devices["Pixel 7"] });
test.beforeEach(async ({ page }) => {
  await control({ reset: true });
  await servePictures(page);
});
// a picture still being fetched when the test ends must not fail the next one
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

const fits = async (page: Page) => expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);

const length = (cm: number) => ({ kind: "length", value: cm, unit: "cm" });
const PIECES = [
  ["bracelet", "Bracelet", length(18), "18 cm"],
  ["bangle", "Bangle", length(18), "18 cm"],
  ["necklace", "Necklace / chain", length(45), "45 cm"],
  ["pendant", "Pendant", { kind: "none" }, "No size needed"],
  ["earrings", "Earrings", { kind: "none" }, "No size needed"],
] as const;

for (const [piece, label, size, shown] of PIECES) {
  test(`WB-08: ${piece} on a phone, from the slow build to the files`, async ({ page, request }) => {
    const res = await createJob(request, piece, size, newVisitor());
    expect(res.status()).toBe(201);
    const { id } = await res.json();
    await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: piece } });
    await request.post(`/api/jobs/${id}/choices`, { data: CHOICES });
    const run = await lastRun();

    // the hour of waiting: a long step, no file yet
    const step = "Checking that it casts cleanly in gold (refining the design)";
    await report(request, run, { status: "running", step, progress: 0.6 });
    await page.goto(`/design/${id}`);
    await expect(page.getByRole("heading", { name: "Making your design" })).toBeVisible();
    await expect(page.getByTestId("step")).toHaveText(step);
    const order = page.getByLabel("Your order");
    await expect(order).toContainText(label);
    await expect(order).toContainText(shown);
    await picturesLoad(page);
    await fits(page);

    const files = await sendFiles(request, run, BUILD_FILES);
    await report(request, run, { status: "done", result: BUILD_RESULT, files });
    await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible();
    await picturesLoad(page);
    await fits(page);

    await page.getByRole("button", { name: "I love it, continue" }).click();
    await expect(page.getByRole("button", { name: /Pay \$20/ })).toBeVisible();
    await picturesLoad(page);
    await fits(page);

    await request.post(`/api/jobs/${id}/checkout`);
    const session = Object.keys((await state()).sessions)[0];
    await control({ pay: session });
    expect((await webhook(request, session)).status()).toBe(200);
    await page.reload();
    for (const kind of ["stl", "3dm", "pdf"]) await expect(page.getByTestId(`download-${kind}`)).toBeVisible();
    await fits(page);

    // WB-10: the casting report speaks of this piece, not of a ring
    await page.getByTestId("report-problem").locator("summary").click();
    const wrong = page.getByLabel("What went wrong?").locator("option");
    await expect(wrong.filter({ hasText: "Wrong size" })).toHaveCount(1);
    await expect(wrong.filter({ hasText: /ring/i })).toHaveCount(0);
    await expect(page.getByLabel("Where on the piece? (optional)").locator("option").filter({ hasText: "Shank" })).toHaveCount(0);
    await fits(page);
  });
}

test("WB-03: two weights on the phone, both sets of files and the factory page after payment", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await finishTwo(request, run);
  await page.goto(`/design/${id}`);
  const facts = page.getByTestId("facts");
  await expect(facts).toContainText("Recommended: 4.2 g of 18k gold");
  await expect(facts).toContainText("Lightest possible: 3.1 g of 18k gold");
  await expect(page.getByAltText("Your photo beside your design")).toBeVisible();
  await picturesLoad(page);
  await fits(page);

  await page.getByRole("button", { name: "I love it, continue" }).click();
  await expect(page.getByRole("heading", { name: "Get your factory files" })).toBeVisible();
  await request.post(`/api/jobs/${id}/checkout`);
  const [session] = Object.keys((await state()).sessions);
  await control({ pay: session });
  await webhook(request, session);
  await page.reload();
  for (const v of ["recommended", "lightest"])
    for (const kind of ["stl", "3dm", "pdf"]) await expect(page.getByTestId(`download-${v}-${kind}`)).toBeVisible();
  await expect(page.getByTestId("download-factory")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Lightest possible.*3\.1 g/ })).toBeVisible();
  await fits(page);
});

test("WB-03: a design with one weight says so calmly, without the engine's words", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  const { recommended } = TWO_RESULT.versions;
  await finishTwo(request, run, { versions: { recommended }, weights: { "18k": { recommended: { g: 4.2 } } }, lightest_reason: "the lighter metal (hollow) fails the sign-off" });
  await page.goto(`/design/${id}`);
  await expect(page.getByTestId("facts")).toContainText("This design comes in one weight.");
  await expect(page.locator("body")).not.toContainText(/fails|sign-off/);
  expect(JSON.stringify(await (await request.get(`/api/jobs/${id}`)).json())).not.toMatch(/sign-off/);
});
