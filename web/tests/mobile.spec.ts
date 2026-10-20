import { expect, test } from "@playwright/test";

test("home page fits a phone screen", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Start my design" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
