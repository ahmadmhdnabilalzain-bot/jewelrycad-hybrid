import "server-only";
import { advanceMock, engineMode } from "./engine";
import { paymentsMode, PRICE_CENTS } from "./payments";
import { loadJob, saveJob } from "./store";
import type { Job, PublicJob } from "./types";

/** Public base URL the engine can reach (callbacks, signed input URLs). */
export function baseUrl(req: Request): string {
  const env = process.env.PUBLIC_APP_URL || (process.env.VERCEL_PROJECT_PRODUCTION_URL && `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`);
  if (env) return env.replace(/\/$/, "");
  return new URL(req.url).origin;
}

/** Load a job and, with the mock engine, move it forward in time. */
export async function refreshJob(id: string): Promise<Job | null> {
  const job = await loadJob(id);
  if (!job) return null;
  if (engineMode() === "mock" && (await advanceMock(job))) await saveJob(job);
  return job;
}

const STALE_MS = 45 * 60 * 1000;
const FINALIZING_GRACE_MS = 24 * 3600 * 1000;

/** Silent for too long: a running stage after 45 min, a finalizing build only a day after its expected time. */
function isStale(job: Job): boolean {
  const now = Date.now();
  if (job.status === "finalizing") {
    const etaAt = job.finalizing?.eta_at ?? (job.finalizing?.since ?? job.updatedAt) + 240 * 60_000;
    return now > etaAt + FINALIZING_GRACE_MS;
  }
  const running = job.status === "analyzing" || job.status === "varying" || job.status === "building";
  return running && now - job.updatedAt > STALE_MS;
}

export function toPublic(job: Job): PublicJob {
  const paid = Boolean(job.payment?.paid_at);
  const { files: _files, mock: _mock, payment: _payment, build, field_reports, ...rest } = job;
  void _files; void _mock; void _payment;
  return {
    ...rest,
    field_reports: field_reports?.map(({ issue: _i, photos: _p, ...r }) => (void _i, void _p, r)),
    build: build && { ...build, deliverables: paid ? build.deliverables : undefined },
    paid,
    price_cents: PRICE_CENTS,
    payments: paymentsMode(),
    stale: isStale(job),
  };
}

export const jsonError = (message: string, status = 400) => Response.json({ error: message }, { status });
