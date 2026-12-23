import { expect, test } from "@playwright/test";
import { createJob, PNG } from "../helpers";
// Written by engine/test_agent_shapes.py from engine/handed_over.py's real output; it fails when this is out of date.
import DELIVERIES from "./fixtures/agent_deliveries.json" with { type: "json" };
import { ANALYSIS, CHOICES, control, getJob, lastRun, newVisitor, report, sendFiles, servePictures, state, webhook } from "./shop";

const WISH = "add a second row of leaves";
const LENGTH = { bracelet: "18", bangle: "18", necklace: "45" } as Record<string, string>;
const bytes = (name: string) =>
  name.endsWith(".png") || name.endsWith(".webp") ? PNG : Buffer.from(name.endsWith(".pdf") ? "%PDF-1.4" : `made up ${name}`);

test.beforeEach(() => control({ reset: true }));

for (const [kind, sent] of Object.entries(DELIVERIES)) {
  test(`WB-01: an agent's ${kind} delivery is offered, its change is answered as made, and it is sold`, async ({ page, request }) => {
    const piece = kind === "brooch" ? "pendant" : kind; // no brooch in the app yet: its delivery, on a pendant's order
    const size = LENGTH[piece] ? { kind: "length", value: LENGTH[piece], unit: "cm" } : null;
    const created = await createJob(request, piece, size, newVisitor());
    expect(created.status()).toBe(201);
    const { id } = await created.json();
    await report(request, await lastRun(), { status: "done", result: { ...ANALYSIS, piece_type: piece } });
    expect((await request.post(`/api/jobs/${id}/choices`, { data: CHOICES })).status()).toBe(200);

    const files: Record<string, Buffer> = Object.fromEntries(sent.files.map((name) => [name, bytes(name)]));
    const deliver = async () => {
      const run = await lastRun();
      const answer = await report(request, run, { status: "done", result: sent.result, files: await sendFiles(request, run, files) });
      expect(await answer.json()).toMatchObject({ status: "review" });
    };
    await deliver();
    expect((await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: WISH } })).status()).toBe(200);
    await deliver();
    expect((await getJob(request, id)).change_requests.at(-1).outcomes).toEqual([{ text: WISH, applied: true }]);

    await servePictures(page);
    await page.goto(`/design/${id}`);
    await expect(page.getByTestId("change-outcomes")).toContainText("We made this change");
    await expect(page.locator("main")).not.toContainText(/\bring\b/i);

    expect((await request.get(`/api/jobs/${id}/files/design.stl`, { maxRedirects: 0 })).status()).toBe(402);
    await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
    await request.post(`/api/jobs/${id}/checkout`);
    const session = Object.keys((await state()).sessions)[0];
    await control({ pay: session });
    await webhook(request, session);
    for (const name of ["design.stl", "lightest_design.stl", "FACTORY.md"])
      expect((await request.get(`/api/jobs/${id}/files/${name}`, { maxRedirects: 0 })).status(), name).toBe(302);
  });
}
