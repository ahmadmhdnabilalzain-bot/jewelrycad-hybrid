import { expect, test } from "@playwright/test";
import { finishTwo, servePictures, startBuild } from "./shop";

test("WB-13: the progress card keeps its sides, the comparison is captioned and draft sections stand apart", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  await page.goto(`/design/${id}`);
  await expect(page.locator(".progress-wrap")).not.toHaveCSS("padding-left", "0px");

  await finishTwo(request, run);
  await servePictures(page);
  await page.reload();
  await expect(page.locator("figcaption")).toHaveText("Your photo beside your design");

  await page.goto("/draft/terms");
  await expect(page.locator("main section").nth(1)).toHaveCSS("margin-top", "24px");
});
