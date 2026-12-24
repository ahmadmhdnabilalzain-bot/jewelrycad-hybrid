// Drives the app the way the real engine, Stripe and a customer do, against the stand-ins in tests/fakes.
import { createHash, randomUUID } from "node:crypto";
import { expect, type APIRequestContext, type Page } from "@playwright/test";
import Stripe from "stripe";
import { FAKE_URL } from "../../playwright.config";
import { createJob, PNG } from "../helpers";

export const AUTH = { Authorization: "Bearer test-callback-secret" };

export type Shop = {
  dispatches: { ref: string; inputs: Record<string, string> }[];
  issues: { title: string; body: string; labels: string[] }[];
  alerts: { kind: string; reference: string }[];
  mails: { to: string[]; subject: string; text: string }[];
  sessions: Record<string, { id: string; status: string; payment_status: string; metadata: { order: string }; amount_total: number }>;
  stripeCreates: number;
  blobs: string[];
};

export const state = async (): Promise<Shop> => (await fetch(`${FAKE_URL}/_state`)).json();
export const control = (body: { reset?: boolean; fail?: Record<string, number>; pay?: string; slowWrites?: number; slowCheckout?: number }) =>
  fetch(`${FAKE_URL}/_control`, { method: "POST", body: JSON.stringify(body) });
export const lastRun = async () => (await state()).dispatches.at(-1)!.inputs.run_id;

/** Every design comes from its own address, so the per-visitor cap stays out of the way. */
export const newVisitor = () => ({ "x-real-ip": randomUUID() });

export async function upload(url: string, headers: Record<string, string>, data: Buffer): Promise<void> {
  const u = new URL(url);
  const res = await fetch(`${FAKE_URL}${u.pathname}${u.search}`, { method: "PUT", headers: { ...headers, "x-fake-host": u.hostname }, body: new Uint8Array(data) });
  expect(res.status).toBe(200);
}

type Files = Record<string, Buffer>;

/** Upload result files the way the engine does; returns what goes into the report. */
export async function sendFiles(request: APIRequestContext, run: string, files: Files) {
  const listed = Object.entries(files).map(([name, data]) => ({ name, size: data.length, sha256: createHash("sha256").update(data).digest("hex") }));
  const res = await request.post(`/api/engine/runs/${run}/files`, { headers: AUTH, data: { files: listed } });
  expect(res.status()).toBe(200);
  for (const u of (await res.json()).uploads) await upload(u.url, u.headers, files[u.name]);
  return listed;
}

export const report = (request: APIRequestContext, run: string, data: Record<string, unknown>) =>
  request.post(`/api/engine/runs/${run}/report`, { headers: AUTH, data });

export const RENDERS = Array.from({ length: 6 }, (_, i) => `render_0${i + 1}.png`);
export const BUILD_FILES: Files = {
  ...Object.fromEntries(RENDERS.map((n) => [n, PNG])),
  "design_metal.stl": Buffer.from("solid x\nendsolid x\n"),
  "design.3dm": Buffer.from("3dm"),
  "design_spec.pdf": Buffer.from("%PDF-1.4"),
  "job_report.json": Buffer.from("{}"),
};
export const BUILD_RESULT = {
  renders: RENDERS,
  deliverables: { stl: "design_metal.stl", "3dm": "design.3dm", pdf: "design_spec.pdf" },
  checks: { castable: true, renders_deliverable: true },
};

/** A delivery in two weights (analysis/audit_2026-12-23/app_to_agent.md), as the jeweller's adapter sends it. */
export const TWO_FILES: Files = {
  ...BUILD_FILES,
  "light_metal.stl": Buffer.from("solid l\nendsolid l\n"),
  "light.3dm": Buffer.from("3dm light"),
  "light_spec.pdf": Buffer.from("%PDF-1.4 light"),
  "FACTORY.md": Buffer.from("# For the factory"),
  "sheet.png": PNG,
};
export const TWO_RESULT = {
  ...BUILD_RESULT,
  weights: { "18k": { recommended: { g: 4.2 }, lightest: { g: 3.1 } } },
  versions: {
    recommended: BUILD_RESULT.deliverables,
    lightest: { stl: "light_metal.stl", "3dm": "light.3dm", pdf: "light_spec.pdf" },
  },
  factory_page: "FACTORY.md",
  comparison: "sheet.png",
};
export const PRODUCTION = ["design_metal.stl", "design.3dm", "design_spec.pdf", "light_metal.stl", "light.3dm", "light_spec.pdf", "FACTORY.md"];

export async function finishTwo(request: APIRequestContext, run: string, result: Record<string, unknown> = {}, given: Files = TWO_FILES) {
  const files = await sendFiles(request, run, given);
  return report(request, run, { status: "done", result: { ...TWO_RESULT, ...result }, files });
}

/** The run has been silent for an hour: its runner is gone. */
export async function silence(id: string) {
  const ref = createHash("sha256").update(`job:${id}`).digest("hex").slice(0, 32);
  const path = `jobs/${ref}/job.json`;
  const job = await (await fetch(`${FAKE_URL}/_blob?path=${path}`)).json();
  job.run.started_at = job.run.heard_at = Date.now() - 3600_000;
  const res = await fetch(`${FAKE_URL}/api/blob?pathname=${path}`, {
    method: "PUT", body: JSON.stringify(job), headers: { "x-fake-host": "vercel.com", authorization: "Bearer x", "x-allow-overwrite": "1" },
  });
  expect(res.status).toBe(200);
}

/** What the engine reads for one run. */
export const work = async (request: APIRequestContext, run: string) => (await request.get(`/api/engine/runs/${run}`, { headers: AUTH })).json();
export const getJob = async (request: APIRequestContext, id: string) => (await request.get(`/api/jobs/${id}`)).json();

export const SPEC = { piece: { type: "ring.solitaire" }, marker: "read from the photo" };
export const ANALYSIS = { piece_type: "ring", summary: "A yellow gold ring.", has_stones: true, stone_options: [{ stone_type: "cz", name: "CZ" }], weights: {}, spec: SPEC };

export async function readPhoto(request: APIRequestContext, visitor = newVisitor()): Promise<{ id: string }> {
  const res = await createJob(request, "ring", undefined, visitor);
  expect(res.status()).toBe(201);
  const job = await res.json();
  expect((await report(request, await lastRun(), { status: "done", result: ANALYSIS })).status()).toBe(200);
  return job;
}

export const CHOICES = { karat: "18k", weight_version: "recommended", stone_type: "cz" };

export async function startBuild(request: APIRequestContext) {
  const job = await readPhoto(request);
  expect((await request.post(`/api/jobs/${job.id}/choices`, { data: CHOICES })).status()).toBe(200);
  return { id: job.id, run: await lastRun() };
}

export async function finishBuild(request: APIRequestContext, run: string, result: Record<string, unknown> = {}) {
  const files = await sendFiles(request, run, BUILD_FILES);
  return report(request, run, { status: "done", result: { ...BUILD_RESULT, ...result }, files });
}

export async function approved(request: APIRequestContext) {
  const { id, run } = await startBuild(request);
  expect(await (await finishBuild(request, run)).json()).toMatchObject({ status: "review" });
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  return { id, run };
}

/** The browser follows the app's signed link to the storage host, which no test may reach: the fake answers it. */
export async function servePictures(page: Page) {
  await page.route("**/api/jobs/*/files/*", async (route) => {
    const res = await route.fetch({ maxRedirects: 0 });
    const signed = res.headers()["location"];
    if (!signed) return route.fulfill({ response: res });
    const to = new URL(signed);
    const stored = await fetch(`${FAKE_URL}${to.pathname}${to.search}`, { headers: { "x-fake-host": to.hostname } });
    await route.fulfill({ status: stored.status, contentType: stored.headers.get("content-type") ?? undefined, body: Buffer.from(await stored.arrayBuffer()) });
  });
}

/** Every picture on the page is really there: asked for, answered, and an image. */
export async function picturesLoad(page: Page) {
  const broken = await page.locator("img").evaluateAll(async (images) => {
    const failed: string[] = [];
    for (const img of images as HTMLImageElement[]) {
      img.loading = "eager";
      await img.decode().catch(() => failed.push(img.getAttribute("src") ?? ""));
    }
    return { count: images.length, failed };
  });
  expect(broken.count).toBeGreaterThan(0);
  expect(broken.failed).toEqual([]);
}

/** The webhook Stripe sends when a session was paid, signed with the test secret. */
export async function webhook(request: APIRequestContext, session: string, secret = "whsec_fake") {
  const payload = JSON.stringify({ id: `evt_${randomUUID()}`, object: "event", type: "checkout.session.completed", data: { object: (await state()).sessions[session] } });
  const signature = Stripe.webhooks.generateTestHeaderString({ payload, secret });
  return request.post("/api/stripe/webhook", { data: payload, headers: { "stripe-signature": signature, "Content-Type": "application/json" } });
}
