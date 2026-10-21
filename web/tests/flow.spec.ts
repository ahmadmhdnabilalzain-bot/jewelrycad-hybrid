import { expect, test } from "@playwright/test";
import { createJob, PNG, waitForStatus } from "./helpers";

test("a customer goes from one photo to downloaded files", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("one jewelry photo");

  // 1. photo, piece type, size
  await page.getByTestId("photo-input").setInputFiles({ name: "ring.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByAltText("Your jewelry photo")).toBeVisible();
  await page.getByRole("button", { name: "Ring", exact: true }).click();
  await page.getByRole("radio", { name: "EU" }).click();
  await page.getByLabel("Ring size").selectOption("56");
  await expect(page.getByText("Inside diameter 17.8 mm")).toBeVisible();
  await page.getByRole("button", { name: "Start my design" }).click();

  // 2. progress, then the choices
  await expect(page).toHaveURL(/\/design\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: "Make it yours" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("radio", { name: /22k gold/ }).click();
  await expect(page.getByTestId("weight-recommended")).toContainText("g");
  await expect(page.getByTestId("weight-lightest")).toContainText("g");
  await page.getByTestId("weight-lightest").click();
  await page.getByRole("radio", { name: /Moissanite/ }).click();
  await page.getByLabel(/Show me variations first/).check();
  await page.getByRole("button", { name: "Show me variations" }).click();

  // variations (Phase 3c)
  await expect(page.getByRole("heading", { name: "Pick a version" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("radio", { name: /Twisted band/ }).click();
  await page.getByRole("button", { name: "Design this one" }).click();

  // 3–4. build progress, then renders from 8 angles
  await expect(page.getByTestId("step")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByRole("button", { name: /^Angle \d$/ })).toHaveCount(8);
  await page.getByRole("button", { name: "Angle 3" }).click();
  await expect(page.getByTestId("main-render")).toHaveAttribute("src", /render_03/);

  // ask for a change: a new build runs
  await page.getByRole("button", { name: "Ask for changes" }).click();
  await page.getByLabel("What should we change?").fill("Make the band a little thinner");
  await page.getByRole("button", { name: "Send changes" }).click();
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Change rounds used: 1 of 5.")).toBeVisible();

  // approve, 5. pay (test mode), 6. download
  await page.getByRole("button", { name: "I love it, continue" }).click();
  await expect(page.getByLabel("Price")).toHaveText("$20");
  await page.getByRole("button", { name: /Pay \$20/ }).click();
  await expect(page.getByRole("heading", { name: "Your files are ready" })).toBeVisible();
  await expect(page.getByText("22k gold, lightest possible")).toBeVisible();

  const stl = await page.request.get((await page.getByTestId("download-stl").getAttribute("href"))!);
  expect(stl.status()).toBe(200);
  expect((await stl.text()).startsWith("solid")).toBe(true);
  const pdf = await page.request.get((await page.getByTestId("download-pdf").getAttribute("href"))!);
  expect((await pdf.body()).subarray(0, 5).toString()).toBe("%PDF-");
  await expect(page.getByTestId("download-3dm")).toBeVisible();

  // 7. the factory reports a casting problem (field report, issue #133)
  await page.getByTestId("report-problem").locator("summary").click();
  await page.getByLabel("What went wrong?").selectOption("broken_prong");
  await page.getByLabel("Where on the piece? (optional)").selectOption("prong");
  await page.getByLabel("Photos of the problem (up to 4)").setInputFiles({ name: "claw.png", mimeType: "image/png", buffer: PNG });
  await page.getByRole("button", { name: "Send report" }).click();
  await expect(page.getByTestId("report-sent")).toBeVisible();
});

test("'Not sure' lets the engine decide and asks for the size afterwards", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("photo-input").setInputFiles({ name: "ring.png", mimeType: "image/png", buffer: PNG });
  await page.getByRole("button", { name: "Not sure" }).click();
  await expect(page.getByLabel("Ring size")).toHaveCount(0);
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.getByRole("heading", { name: "Make it yours" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel("Ring size")).toBeVisible();
  await page.getByRole("button", { name: "Design it" }).click();
  await expect(page.getByTestId("step")).toBeVisible();
});

test("asks for a photo before starting", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.locator(".error")).toContainText("add a photo");
});

test("a design being finalized shows an ETA, no failure, and the renders once they land", async ({ page, request }) => {
  const job = await (await createJob(request)).json();
  await waitForStatus(request, job.id, "choose");
  const building = await (
    await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "18k", weight_version: "recommended", stone_type: "cz" } })
  ).json();
  const auth = { Authorization: "Bearer test-callback-secret" };
  const cb = { job_id: job.id, stage: "build", attempt: building.attempt };
  await request.post("/api/engine/callback", {
    data: { ...cb, status: "finalizing", message: "Your design is being finalized.", result: { finalizing: { eta_minutes: 240 } } },
    headers: auth,
  });

  await page.goto(`/design/${job.id}`);
  const card = page.getByTestId("finalizing");
  await expect(card.getByRole("heading", { name: "Your design is being finalized" })).toBeVisible();
  await expect(page.getByTestId("finalizing-eta")).toContainText(/Expected ready: about 4 hours \(by .+\)/);
  await expect(card).toContainText("You won't be charged until your verified files are ready.");
  await expect(card).not.toContainText(/couldn't|failed|wrong/i);
  await expect(page.getByRole("button", { name: /Pay/ })).toHaveCount(0);

  const renders = Array.from({ length: 6 }, (_, i) => `render_0${i + 1}.png`);
  await request.post("/api/engine/callback", {
    data: {
      ...cb, status: "done", result: { renders, deliverables: {} },
      files: renders.map((name) => ({ name, data_base64: PNG.toString("base64"), content_type: "image/png" })),
    },
    headers: auth,
  });
  // the page polls slowly while finalizing
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 30_000 });
});
