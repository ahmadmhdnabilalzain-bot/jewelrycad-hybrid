import { dispatch } from "@/lib/engine";
import { baseUrl, jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { saveJob } from "@/lib/store";

export const runtime = "nodejs";

/**
 * Run the last stage again after a failure, a photo request, or when it has been silent for too long. A build being
 * finalized stays with the engine (ledger #50) until it is a day past its expected time.
 */
export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  const pub = toPublic(job);
  if (job.status === "finalizing" && !pub.stale) return jsonError("Your design is being finalized.", 409);
  if (job.status !== "failed" && job.status !== "needs_attention" && !pub.stale) return jsonError("This design is still being worked on.", 409);
  try {
    await dispatch(job, job.stage, baseUrl(req));
  } catch (e) {
    return jsonError((e as Error).message, 502);
  }
  await saveJob(job);
  return Response.json(toPublic(job));
}
