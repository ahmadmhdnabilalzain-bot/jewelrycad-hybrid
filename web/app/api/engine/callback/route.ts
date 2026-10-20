import { applyCallback, verifyBearer, type Callback } from "@/lib/engine";
import { jsonError } from "@/lib/jobs";
import { loadJob, saveJob } from "@/lib/store";

export const runtime = "nodejs";
export const maxDuration = 60;

/** Progress and results from .github/workflows/job.yml (contract: web/ENGINE_CONTRACT.md). */
export async function POST(req: Request) {
  if (!verifyBearer(req.headers.get("authorization"))) return jsonError("unauthorized", 401);
  const cb = (await req.json().catch(() => null)) as Callback | null;
  if (!cb?.job_id || !cb.stage || typeof cb.attempt !== "number" || !cb.status) return jsonError("bad callback");
  const job = await loadJob(cb.job_id);
  if (!job) return jsonError("unknown job", 404);
  try {
    const applied = await applyCallback(job, cb);
    if (!applied) return Response.json({ ok: true, ignored: "stale attempt or stage" });
    await saveJob(job);
  } catch (e) {
    console.error("callback failed", e);
    return jsonError(`could not apply: ${(e as Error).message}`, 422);
  }
  return Response.json({ ok: true, status: job.status });
}
