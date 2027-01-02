import { expect, test } from "@playwright/test";

test("home page fits a phone screen", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Start my design" })).toBeVisible();
  // against the screen: a phone browser widens window.innerWidth to fit whatever is too wide
  const overflow = (await page.evaluate(() => document.documentElement.scrollWidth)) - page.viewportSize()!.width;
  expect(overflow).toBeLessThanOrEqual(0);
});
