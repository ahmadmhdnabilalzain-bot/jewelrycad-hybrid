import { expect, test } from "@playwright/test";
import { getJob, report, silence, startBuild } from "./shop";

const running = (stage: string | undefined, step: string) => ({ status: "running", progress: 0.3, step, stage });

test("JB-08: the progress page shows the stages of the work and the time gone, and never steps back", async ({ page, request }) => {
  const { id, run } = await startBuild(request);
  const stages = page.getByRole("list", { name: "Stages of the work" });
  const current = stages.locator('[aria-current="step"]');

  await report(request, run, running(undefined, "Adding stone holders"));
  await page.goto(`/design/${id}`);
  await expect(page.getByTestId("step")).toHaveText("Adding stone holders");
  await expect(stages).toHaveCount(0); // an engine that names no stage: the page as it was

  await report(request, run, running("building", "Building your piece"));
  await expect(current).toHaveText("Designing your piece");
  await expect(stages.getByRole("listitem")).toHaveText(["Checking your photo", "Designing your piece", "Checking the piece", "Drawing your pictures"]);
  await expect(page.getByText("Working for less than a minute")).toBeVisible();

  // a piece sent back by the second jeweller, or a name this app does not know, moves nothing
  await report(request, run, running("reading", "Looking again"));
  await report(request, run, running("polishing", "Polishing"));
  await expect(page.getByTestId("step")).toHaveText("Polishing");
  await expect(current).toHaveText("Designing your piece");

  // the app starts a silent run again: the customer's list and clock go on
  const since = (await getJob(request, id)).work.since;
  await silence(id);
  const restarted = await getJob(request, id);
  expect(restarted.attempt).toBeGreaterThan(1);
  expect(restarted.work).toEqual({ stage: "building", since });
});
