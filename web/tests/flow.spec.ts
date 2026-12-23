import { expect, test } from "@playwright/test";
import { createJob, PNG, waitForStatus } from "./helpers";

test("a customer goes from one photo to downloaded files", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("one jewelry photo");

  // 1. photo, piece type, size
  await page.getByTestId("photo-input").setInputFiles({ name: "ring.png", mimeType: "image/png", buffer: PNG });
  await expect(page.getByAltText("Your jewelry photo")).toBeVisible();
  await page.getByRole("button", { name: "Ring", exact: true }).click();
  await page.getByRole("radio", { name: "EU" }).check();
  await page.getByLabel("Ring size").selectOption("56");
  await expect(page.getByText("Inside diameter 17.8 mm")).toBeVisible();
  await page.getByRole("radio", { name: "US", exact: true }).check(); // the same finger in another system
  await expect(page.getByLabel("Ring size")).toHaveValue("7.5");
  await page.getByRole("radio", { name: "EU" }).check();
  await expect(page.getByLabel("Ring size")).toHaveValue("56");
  await page.getByRole("button", { name: "Start my design" }).click();

  // 2. progress, then the choices
  await expect(page).toHaveURL(/\/design\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: "Make it yours" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("radio", { name: /22k gold/ }).check();
  await page.getByRole("radio", { name: "White gold" }).check();
  await expect(page.getByTestId("weight-recommended")).toContainText("g");
  await expect(page.getByTestId("weight-lightest")).toContainText("g");
  await page.getByRole("radio", { name: /Lightest possible/ }).check();
  await page.getByRole("radio", { name: /Moissanite/ }).check();
  await page.getByLabel(/Show me variations first/).check();
  await page.getByRole("button", { name: "Show me variations" }).click();

  // variations (Phase 3c)
  await expect(page.getByRole("heading", { name: "Pick a version" })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("radio", { name: /Twisted band/ }).check();
  await page.getByRole("button", { name: "Design this one" }).click();

  // 3–4. build progress, then renders from 8 angles
  await expect(page.getByTestId("step")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByRole("button", { name: /^Angle \d$/ })).toHaveCount(8);
  await page.getByRole("button", { name: "Angle 3" }).click();
  await expect(page.getByTestId("main-render")).toHaveAttribute("src", /render_03/);

  await expect(page.getByTestId("facts")).toContainText("Ring size EU 56");
  await expect(page.getByTestId("facts")).toContainText("of 22k gold");

  // look closer, and compare with the photo
  await page.getByRole("button", { name: /Look closer/ }).click();
  await expect(page.getByRole("dialog", { name: "Close-up" })).toBeVisible();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("radio", { name: "Your photo" }).check();
  await expect(page.getByTestId("main-render")).toHaveAttribute("src", /photo\.png/);

  // ask for a change: a new build runs
  await page.getByRole("button", { name: "Ask for changes" }).click();
  await page.getByLabel("What should we change?").fill("Make the band a little thinner");
  await page.getByRole("button", { name: "Send changes" }).click();
  await expect(page.getByRole("heading", { name: "Here's your design" })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Change rounds used: 1 of 5.")).toBeVisible();

  await expect(page.getByTestId("change-outcomes")).toContainText("We made this change: “Make the band a little thinner”");

  // approve, 5. pay (test mode), 6. download
  await page.getByRole("button", { name: "I love it, continue" }).click();
  await expect(page.getByLabel("Price")).toHaveText("$20");
  await page.getByRole("button", { name: /Pay \$20/ }).click();
  await expect(page.getByRole("heading", { name: "Your files are ready" })).toBeVisible();
  await expect(page.getByText("22k gold, white gold, lightest possible")).toBeVisible();

  const stl = await page.request.get((await page.getByTestId("download-stl").getAttribute("href"))!);
  expect(stl.status()).toBe(200);
  expect((await stl.text()).startsWith("solid")).toBe(true);
  const pdf = await page.request.get((await page.getByTestId("download-pdf").getAttribute("href"))!);
  expect((await pdf.body()).subarray(0, 5).toString()).toBe("%PDF-");
  await expect(page.getByTestId("download-3dm")).toBeVisible();

  // 7. the factory reports a casting problem (field report, issue #133)
  await page.getByTestId("report-problem").locator("summary").click();
  await page.getByLabel("What went wrong?").selectOption("broken_prong");
  await page.getByLabel("Where on the piece? (optional)").selectOption("shank"); // a ring has one
  await page.getByLabel("Photos of the problem (up to 4)").setInputFiles({ name: "claw.png", mimeType: "image/png", buffer: PNG });
  await page.getByRole("button", { name: "Send report" }).click();
  await expect(page.getByTestId("report-sent")).toBeVisible();
});

test("'Not sure': a piece nobody can name is asked for, never taken for a ring", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("photo-input").setInputFiles({ name: "ring.png", mimeType: "image/png", buffer: PNG });
  await page.getByRole("button", { name: "Not sure" }).click();
  await expect(page.getByLabel("Ring size")).toHaveCount(0);
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.getByRole("heading", { name: "What is it?" })).toBeVisible({ timeout: 30_000 });
  await page.getByLabel("What is it?").selectOption("ring");
  await page.getByRole("button", { name: "Look again" }).click();
  await expect(page.getByRole("heading", { name: "Make it yours" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel("Ring size")).toBeVisible();
  await page.getByRole("button", { name: "Design it" }).click();
  await expect(page.locator(".error")).toContainText("choose the ring size");
  await page.getByText("I don't know the size").click();
  await page.getByLabel("Inside width in millimetres").fill("17.3");
  await page.getByRole("button", { name: "Use US 7" }).click();
  await expect(page.getByLabel("Ring size")).toHaveValue("7");
  await page.getByRole("button", { name: "Design it" }).click();
  await expect(page.getByTestId("step")).toBeVisible();
});

test("asks for a photo before starting", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.locator(".error")).toContainText("add a photo");
});

test("WEB-24: a ring size is never chosen for the customer", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("photo-input").setInputFiles({ name: "ring.png", mimeType: "image/png", buffer: PNG });
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.locator(".error")).toContainText("choose what it is"); // nor the kind of piece
  await page.getByRole("button", { name: "Ring", exact: true }).click();
  await expect(page.getByLabel("Ring size")).toHaveValue("");
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page.locator(".error")).toContainText("choose the ring size");
  await expect(page).toHaveURL(/\/$/);
});

test("WEB-16: a large see-through picture is sent on white, not black", async ({ page }) => {
  await page.goto("/");
  // a transparent PNG over 1.5 MB, made in the browser: noise does not compress
  const bytes = await page.evaluate(async () => {
    const c = document.createElement("canvas");
    c.width = c.height = 900;
    const ctx = c.getContext("2d")!;
    const img = ctx.createImageData(900, 900);
    for (let i = 0; i < img.data.length; i += 4) {
      const inside = Math.hypot((i / 4) % 900 - 450, Math.floor(i / 3600) - 450) < 420;
      for (let k = 0; k < 3; k++) img.data[i + k] = Math.random() * 255;
      img.data[i + 3] = inside ? 255 : 0;
    }
    ctx.putImageData(img, 0, 0);
    const blob = await new Promise<Blob>((r) => c.toBlob((b) => r(b!), "image/png"));
    return Array.from(new Uint8Array(await blob.arrayBuffer()));
  });
  expect(bytes.length).toBeGreaterThan(1.5 * 1024 * 1024);
  await page.getByTestId("photo-input").setInputFiles({ name: "cutout.png", mimeType: "image/png", buffer: Buffer.from(bytes) });
  await page.getByRole("button", { name: "Pendant" }).click();
  await page.getByRole("button", { name: "Start my design" }).click();
  await expect(page).toHaveURL(/\/design\//);
  const corner = await page.evaluate(async (id) => {
    const bmp = await createImageBitmap(await (await fetch(`/api/jobs/${id}/files/photo.jpg`)).blob());
    const c = document.createElement("canvas");
    c.getContext("2d")!.drawImage(bmp, 0, 0);
    return Array.from(c.getContext("2d")!.getImageData(2, 2, 1, 1).data);
  }, page.url().split("/").pop());
  for (const v of corner) expect(v).toBeGreaterThan(245);
});

test("WEB-20: a design that cannot be reached for a moment is loaded as soon as it can", async ({ page, request }) => {
  const job = await (await createJob(request)).json();
  let down = true;
  await page.route(`**/api/jobs/${job.id}`, (r) => (down ? r.fulfill({ status: 503, body: "" }) : r.continue()));
  await page.goto(`/design/${job.id}`);
  await expect(page.getByText("We can't reach your design right now.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Reload the page" })).toBeVisible();
  down = false;
  await expect(page.getByLabel("Your order")).toBeVisible();
});

test("WEB-25: choices work with the arrow keys, and the new step gets the focus", async ({ page, request }) => {
  const job = await (await createJob(request)).json();
  await page.goto(`/design/${job.id}`);
  const heading = page.getByRole("heading", { name: "Make it yours" });
  await expect(heading).toBeFocused();
  await page.getByRole("radio", { name: /^18k gold/ }).focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByRole("radio", { name: /^21k gold/ })).toBeChecked();
  await page.keyboard.press("Tab"); // one stop per group
  await expect(page.getByRole("radio", { name: /As in the photo/ })).toBeFocused();
});

test("WEB-25: text and controls stand out enough", async ({ page, request }) => {
  const job = await (await createJob(request)).json();
  await waitForStatus(request, job.id, "choose");
  await request.post(`/api/jobs/${job.id}/choices`, { data: { karat: "18k", weight_version: "recommended", stone_type: "cz" } });
  await waitForStatus(request, job.id, "review", 45_000);
  await page.goto(`/design/${job.id}`);
  await expect(page.getByRole("button", { name: "I love it, continue" })).toBeVisible();
  const contrast = await page.evaluate(() => {
    const parse = (c: string) => c.match(/[\d.]+/g)!.slice(0, 3).map(Number);
    const light = (c: number[]) => {
      const [r, g, b] = c.map((v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const ratio = (a: string, b: string) => {
      const [x, y] = [light(parse(a)), light(parse(b))].sort((p, q) => q - p);
      return (x + 0.05) / (y + 0.05);
    };
    const style = (sel: string) => getComputedStyle(document.querySelector(sel)!);
    const gold = style(".btn-gold");
    return {
      gold: Math.min(...gold.backgroundImage.match(/rgb\([^)]*\)/g)!.map((c) => ratio(gold.color, c))),
      badge: ratio(style(".badge").color, style(".badge").backgroundColor),
      edge: ratio(style(".chip").borderTopColor, "rgb(255, 255, 255)"),
    };
  });
  expect(contrast.gold).toBeGreaterThanOrEqual(4.5);
  expect(contrast.badge).toBeGreaterThanOrEqual(4.5);
  expect(contrast.edge).toBeGreaterThanOrEqual(3);
});

test("WB-11: the home page invites every kind the form offers", async ({ page }) => {
  await page.goto("/");
  const invitation = page.locator(".hero p");
  for (const kind of ["ring", "bracelet", "bangle", "necklace", "pendant", "earrings"]) await expect(invitation).toContainText(kind);
});
