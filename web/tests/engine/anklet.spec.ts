import { expect, test } from "@playwright/test";
import { createJob } from "../helpers";
import { ANALYSIS, CHOICES, control, finishBuild, getJob, lastRun, newVisitor, report, state, webhook, work } from "./shop";

test.beforeEach(() => control({ reset: true }));

test("WB-04: an anklet is ordered by its length, built, offered and sold", async ({ page, request }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Anklet" }).click();
  await expect(page.getByRole("spinbutton", { name: /Anklet length/ })).toHaveValue(""); // no size is chosen for the customer

  for (const value of ["19", "31"])
    expect((await createJob(request, "anklet", { kind: "length", value, unit: "cm" }, newVisitor())).status(), value).toBe(400);
  const created = await createJob(request, "anklet", { kind: "length", value: "24", unit: "cm" }, newVisitor());
  expect(created.status()).toBe(201);
  const { id } = await created.json();
  await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: "anklet" } });
  expect((await request.post(`/api/jobs/${id}/choices`, { data: CHOICES })).status()).toBe(200);
  const run = await lastRun();
  expect((await work(request, run)).params).toMatchObject({ piece_type: "anklet", size: { kind: "length", value: 24, unit: "cm" } });
  expect(await (await finishBuild(request, run)).json()).toMatchObject({ status: "review" });
  expect((await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } })).status()).toBe(200);
  await request.post(`/api/jobs/${id}/checkout`);
  const session = Object.keys((await state()).sessions)[0];
  await control({ pay: session });
  await webhook(request, session);
  expect(await getJob(request, id)).toMatchObject({ status: "paid", piece_type: "anklet" });
  await page.goto(`/design/${id}`);
  await expect(page.locator("main")).toContainText("Anklet");
});
