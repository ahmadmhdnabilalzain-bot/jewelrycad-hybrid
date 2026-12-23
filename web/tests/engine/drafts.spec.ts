import { expect, test } from "@playwright/test";

const DRAFTS = ["terms", "privacy", "retention"];

test("WB-09: the legal drafts say they are drafts, and the site does not link to them", async ({ page }) => {
  for (const name of DRAFTS) {
    await page.goto(`/draft/${name}`);
    await expect(page.getByRole("note")).toContainText("DRAFT. Not in force");
    await expect(page.locator("main")).toContainText("To decide");
  }
  for (const path of ["/", "/terms", "/privacy"]) {
    await page.goto(path);
    await expect(page.locator('a[href^="/draft"]')).toHaveCount(0);
  }
});

test("WB-09: the privacy draft names Google and promises nothing unconfirmed about training", async ({ page }) => {
  await page.goto("/draft/privacy");
  await expect(page.locator("main")).toContainText("sent to Google to read the shape of the piece");
  await expect(page.locator("main")).toContainText("What Google may keep, and whether it may train on it");
});
