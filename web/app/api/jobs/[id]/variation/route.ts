import { dispatch } from "@/lib/engine";
import { baseUrl, jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { saveJob } from "@/lib/store";

export const runtime = "nodejs";

export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (job.status !== "pick_variation" || !job.choices) return jsonError("Variations can't be picked right now.", 409);
  const body = (await req.json().catch(() => ({}))) as { variation_id?: string | null };
  const id = body.variation_id ?? null;
  if (id !== null && !job.variations?.some((v) => v.id === id)) return jsonError("Please pick one of the versions.");
  job.choices.variation_id = id;
  try {
    await dispatch(job, "build", baseUrl(req));
  } catch (e) {
    return jsonError((e as Error).message, 502);
  }
  await saveJob(job);
  return Response.json(toPublic(job));
}
