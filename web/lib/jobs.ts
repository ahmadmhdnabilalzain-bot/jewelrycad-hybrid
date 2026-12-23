import "server-only";
import { Refusal } from "./http";
import { advanceMock } from "./mockEngine";
import { canEmail, orderNumber } from "./mail";
import { paymentsMode, PRICE_CENTS } from "./payments";
import { loadJob } from "./store";
import type { Job, PublicFiles, PublicJob } from "./types";

/** The customer's job, brought up to date when the mock engine is playing it. */
export async function getJob(id: string): Promise<Job> {
  const job = await loadJob(id);
  if (!job) throw new Refusal("We couldn't find this design.", 404);
  return (await advanceMock(job)) ? getJobAgain(id) : job;
}

async function getJobAgain(id: string): Promise<Job> {
  const job = await loadJob(id);
  if (!job) throw new Refusal("We couldn't find this design.", 404);
  return job;
}

// The engine reports at least every 5 minutes (contract §2), so this much silence means the run is gone.
const SILENT_MS = 45 * 60 * 1000;
const FINALIZING_GRACE_MS = 24 * 3600 * 1000;

/** Silent for too long: a running stage after 45 min, a build being finalized only a day after its expected time. */
export function isStale(job: Job): boolean {
  const now = Date.now();
  if (job.status === "finalizing") return now > (job.finalizing?.eta_at ?? job.updatedAt) + FINALIZING_GRACE_MS;
  const running = job.status === "analyzing" || job.status === "varying" || job.status === "building";
  return running && now - (job.run?.heard_at ?? job.run?.started_at ?? job.updatedAt) > SILENT_MS;
}

function publicFiles(job: Job): PublicFiles {
  const out: PublicFiles = {};
  for (const kind of ["stl", "3dm", "pdf"] as const) {
    const f = job.files[job.build?.deliverables[kind] ?? ""];
    if (f) out[kind] = { name: f.name, size: f.size, sha256: f.sha256 };
  }
  return out;
}

function without<T extends object, K extends keyof T>(value: T, key: K): Omit<T, K> {
  const { [key]: _hidden, ...rest } = value;
  void _hidden;
  return rest;
}

/** Built field by field, so a new internal field stays internal until someone decides otherwise. */
export function toPublic(job: Job): PublicJob {
  const paid = job.status === "paid";
  return {
    id: job.id, createdAt: job.createdAt, updatedAt: job.updatedAt, status: job.status, piece_type: job.piece_type,
    size: job.size, photo: job.photo, attempt: job.attempt, stage: job.stage, progress: job.progress, step: job.step,
    error: job.error, attention: job.attention, finalizing: job.finalizing, choices: job.choices, change_requests: job.change_requests,
    analysis: job.analysis && without(job.analysis, "spec"),
    variations: job.variations?.map((v) => without(v, "spec")),
    field_reports: job.field_reports?.map((r) => without(without(r, "photos"), "result")),
    build: job.build && { ...job.build, deliverables: paid ? publicFiles(job) : undefined },
    paid,
    order_number: orderNumber(job),
    support_email: process.env.SUPPORT_EMAIL || undefined,
    can_email: canEmail(),
    price_cents: PRICE_CENTS,
    payments: paymentsMode(),
    stale: isStale(job),
  };
}
