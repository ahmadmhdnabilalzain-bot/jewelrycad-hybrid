import { expect, test, type APIRequestContext } from "@playwright/test";
import { createJob, PNG } from "../helpers";
import { ANALYSIS, approved, BUILD_FILES, CHOICES, control, finishBuild, lastRun, newVisitor, picturesLoad, readPhoto, report, servePictures, startBuild, state, webhook, work } from "./shop";

test.beforeEach(async ({ page }) => {
  await control({ reset: true });
  await servePictures(page);
});
// a picture still being fetched when the test ends must not fail the next one
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

test("a design being finalized shows an ETA, no failure, and the renders once they land", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "finalizing", result: { finalizing: { eta_minutes: 240 } } });
  await page.goto(`/design/${id}`);
  const card = page.getByTestId("finalizing");
  await expect(card.getByRole("heading", { name: "Your design is being finalized" })).toBeVisible();
  await expect(page.getByTestId("finalizing-eta")).toContainText(/Expected ready: about 4 hours \(by .+\)/);
  await expect(card).toContainText("You won't be charged until your verified files are ready.");
  await expect(card).not.toContainText(/couldn't|failed|wrong|engine/i);
  await expect(page.getByRole("button", { name: /Pay/ })).toHaveCount(0);
  await finishBuild(request, run);
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 30_000 }); // polls slowly
});

test("WB-12: a reading that stops goes on by itself: progress, never a failure or a button", async ({ page, request }) => {
  const job = await (await createJob(request, "ring", undefined, newVisitor())).json();
  const first = await lastRun();
  await report(request, first, { status: "failed", message: "Traceback (most recent call last)" });
  await page.goto(`/design/${job.id}`);
  await expect(page.getByRole("heading", { name: "Reading your photo" })).toBeVisible();
  await expect(page.locator("main")).not.toContainText(/failed|error|Traceback|wrong|engine|another go/i);
  await expect(page.getByRole("button", { name: /again/i })).toHaveCount(0);
  expect(await lastRun()).not.toBe(first);
});

test("WEB-02: back from paying, the page waits for the confirmation and never offers to pay again", async ({ page, request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  const [session] = Object.keys((await state()).sessions);
  await page.goto(`/design/${id}?session_id=${session}`); // Stripe has not settled it yet
  await expect(page.getByTestId("confirming")).toBeVisible();
  await expect(page.getByRole("button", { name: /Pay \$20/ })).toHaveCount(0);
  await control({ fail: { stripe: 500 } });
  await page.waitForTimeout(3500);
  await expect(page.getByTestId("confirming")).toBeVisible();
  expect(page.url()).toContain(session); // a reload still knows about the payment
  await control({ fail: {}, pay: session });
  await expect(page.getByRole("heading", { name: "Your files are ready" })).toBeVisible();
  expect(page.url()).not.toContain("session_id");
  await expect(page.getByTestId("download-stl")).toContainText("1 KB");
});

test("after a change the page shows the new pictures, not the browser's copy of the old ones", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await finishBuild(request, run);
  const pictures = () => page.locator('img[src*="render_01"]').evaluateAll((all) => all.map((i) => i.getAttribute("src")));
  await page.goto(`/design/${id}`);
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible();
  const before = await pictures();
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "white gold" } });
  await finishBuild(request, await lastRun());
  await page.goto(`/design/${id}`);
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible();
  const after = await pictures();
  expect(before.length && after.length).toBeTruthy();
  expect(after.filter((src) => before.includes(src))).toEqual([]);
});

test("WEB-18, JUDGE-05: change something on the payment page, and hear what could be done", async ({ page, request }) => {
  const { id } = await approved(request);
  await page.goto(`/design/${id}`);
  await page.getByRole("button", { name: "Change something first" }).click();
  await page.getByLabel("What should we change?").fill("white gold and engrave Sara");
  await page.getByRole("button", { name: "Send changes" }).click();
  await expect(page.getByRole("heading", { name: "Making your design" })).toBeVisible();
  await finishBuild(request, await lastRun(), { changes: [{ text: "white gold", applied: true }, { text: "engrave Sara", applied: false, note: "engraving is done by hand after casting" }] });
  const answer = page.getByTestId("change-outcomes");
  await expect(answer).toContainText("We made this change: “white gold”.");
  await expect(answer).toContainText("We couldn't make this change: “engrave Sara” (engraving is done by hand after casting).");
});

test("WEB-22: the page loads small previews and opens the full picture", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  const { sendFiles, BUILD_RESULT, RENDERS } = await import("./shop");
  const files = await sendFiles(request, run, { ...BUILD_FILES, "small_01.webp": BUILD_FILES["render_01.png"], "metal_only_render_01.png": BUILD_FILES["render_01.png"] });
  await report(request, run, { status: "done", files, result: { ...BUILD_RESULT, previews: { [RENDERS[0]]: "small_01.webp" }, renders_metal_only: ["metal_only_render_01.png"] } });
  await page.goto(`/design/${id}`);
  await expect(page.getByTestId("main-render")).toHaveAttribute("src", /small_01\.webp/);
  await picturesLoad(page);
  await page.getByRole("button", { name: /Look closer/ }).click();
  await expect(page.getByRole("dialog").getByRole("img")).toHaveAttribute("src", /render_01\.png/);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("radio", { name: "Without stones" }).check();
  await expect(page.getByTestId("main-render")).toHaveAttribute("src", /metal_only_render_01/);
});

test("WEB-23: a customer who leaves an email hears from us three times, and it stays private", async ({ request }) => {
  const job = await readPhoto(request);
  expect((await request.post(`/api/jobs/${job.id}/choices`, { data: { ...CHOICES, email: "not an email" } })).status()).toBe(400);
  const seen = await (await request.post(`/api/jobs/${job.id}/choices`, { data: { ...CHOICES, email: "sara@example.test" } })).json();
  expect(seen).toMatchObject({ can_email: true, support_email: "help@example.test", order_number: expect.stringMatching(/^[0-9A-F]{8}$/) });
  expect(JSON.stringify(seen)).not.toContain("sara@");
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${job.id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${job.id}/checkout`);
  const [session] = Object.keys((await state()).sessions);
  await control({ pay: session });
  await Promise.all([webhook(request, session), request.post(`/api/jobs/${job.id}/confirm`, { data: { session_id: session } })]);
  const { mails, issues } = await state();
  expect(mails.map((m) => m.subject)).toEqual(["Your design is on its way", "Your design is ready to look at", "Your factory files"]);
  for (const m of mails) expect(m).toMatchObject({ to: ["sara@example.test"], text: expect.stringContaining(`/design/${job.id}`) });
  expect(issues).toEqual([]);
});

test("WEB-26: a wrong reading can be corrected, and drawbacks look different from benefits", async ({ page, request }) => {
  const job = await (await createJob(request, "ring", undefined, newVisitor())).json();
  await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, gold_colour: "white", stone_options: [{ stone_type: "cz", name: "CZ", recommended: true, price_tier: "$", pros: ["Bright"], cons: ["Scratches"] }] } });
  await page.goto(`/design/${job.id}`);
  await expect(page.getByRole("radio", { name: "As in the photo (white gold)" })).toBeChecked();
  const stone = page.locator(".option", { hasText: "Best match" });
  await expect(stone).toContainText("Lowest cost");
  await expect(stone.locator(".pro")).toContainText("Bright");
  await expect(stone.locator(".con")).toContainText("Scratches");
  await page.getByText("That's not what it is").click();
  await page.getByLabel("What is it?").selectOption("pendant");
  await page.getByRole("button", { name: "Look again" }).click();
  await expect(page.getByRole("heading", { name: "Reading your photo" })).toBeVisible();
});

test("WB-02: the page never says a design cannot be made", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "cannot_be_made", message: "This piece has no part we can cast." });
  await page.goto(`/design/${id}`);
  await expect(page.getByRole("heading", { name: "Your design is being finalized" })).toBeVisible();
  await expect(page.locator("body")).not.toContainText(/can.t make|cannot|no part we can cast/i);
});

test("WB-02: after the expected time the page does not keep promising 'very soon'", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await report(request, run, { status: "finalizing", result: { finalizing: { eta_minutes: 30 } } });
  await page.clock.setFixedTime(Date.now() + 2 * 3600_000);
  await page.goto(`/design/${id}`);
  await expect(page.getByTestId("finalizing-eta")).toHaveText("This is taking longer than we expected.");
  // a person gives a new time: the open page shows it
  await report(request, run, { status: "finalizing", result: { finalizing: { eta_minutes: 6 * 60 } } });
  await page.reload();
  await expect(page.getByTestId("finalizing-eta")).toContainText("Expected ready: about 4 hours");
});

test("WB-05: mail asks for a clearer photo, or says we are still finishing; never that a design failed", async ({ request }) => {
  const still = "We're still finishing your design";
  const cases: [Record<string, unknown>, string[], Record<string, unknown>?][] = [
    [{ status: "needs_attention", result: { needs_attention: { photo: true } } }, ["We need a clearer photo"]],
    [{ status: "cannot_be_made", message: "No part of it can be cast." }, [still]],
    [{ status: "finalizing" }, [still]],
    [{ status: "failed" }, [still]], // a build that stops goes to a person
    [{ status: "failed" }, [], { variations: true }], // the page offers it again; we are alerted
  ];
  for (const [ending, subjects, extra] of cases) {
    await control({ reset: true });
    const job = await readPhoto(request);
    await request.post(`/api/jobs/${job.id}/choices`, { data: { ...CHOICES, ...extra, email: "sara@example.test" } });
    const run = await lastRun();
    await report(request, run, ending);
    await report(request, run, ending); // the engine may send again
    const { mails } = await state();
    expect(mails.map((m) => m.subject), String(ending.status)).toEqual(["Your design is on its way", ...subjects]);
    expect(JSON.stringify(mails), String(ending.status)).not.toMatch(/can't|cannot|couldn't|didn't|fail|No part/i);
    for (const m of mails) expect(m).toMatchObject({ to: ["sara@example.test"], text: expect.stringContaining(`/design/${job.id}`) });
  }
});

const askForPhoto = async (request: APIRequestContext) =>
  report(request, await lastRun(), { status: "needs_attention", result: { needs_attention: { photo: true, reasons: ["in focus"] } } });

test("WB-06: a clearer photo goes onto the same design, and size and choices are kept", async ({ page, request }) => {
  const { id } = await readPhoto(request);
  await request.post(`/api/jobs/${id}/choices`, { data: { karat: "22k", gold_colour: "white", weight_version: "lightest", stone_type: "cz" } });
  await askForPhoto(request);
  await page.goto(`/design/${id}`);
  await page.getByLabel("Upload a clearer photo").setInputFiles({ name: "sharp.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByRole("heading", { name: "Reading your photo" })).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/design/${id}$`));

  const order = await work(request, await lastRun());
  expect(order).toMatchObject({ stage: "analyze", params: { size: { kind: "ring", value: "7" } } });
  expect(order.photo_url).toContain("photo_");

  await report(request, await lastRun(), { status: "done", result: ANALYSIS });
  await expect(page.getByRole("radio", { name: /^22k gold/ })).toBeChecked();
  await expect(page.getByRole("radio", { name: "White gold" })).toBeChecked();
  await expect(page.getByTestId("weight-lightest").getByRole("radio")).toBeChecked();
  await expect(page.getByLabel("Your order")).toContainText("Ring size US 7");
});

test("WB-06: a new photo is taken only when one was asked for, and only a few times", async ({ request }) => {
  const { id } = await readPhoto(request);
  const send = (type = "image/png") => request.post(`/api/jobs/${id}/photo`, { multipart: { photo: { name: "a.png", mimeType: type, buffer: PNG } } });
  expect((await send()).status()).toBe(409);
  await request.post(`/api/jobs/${id}/choices`, { data: CHOICES });
  await askForPhoto(request);
  expect((await send("text/html")).status()).toBe(400);
  const answers: number[] = [];
  for (let i = 0; i < 4; i++) {
    answers.push((await send()).status());
    await askForPhoto(request);
  }
  expect(answers).toEqual([200, 200, 200, 429]);
});
