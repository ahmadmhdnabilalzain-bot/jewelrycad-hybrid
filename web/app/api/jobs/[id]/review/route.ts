import { dispatch } from "@/lib/engine";
import { baseUrl, jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { saveJob } from "@/lib/store";

export const runtime = "nodejs";

const MAX_CHANGE_ROUNDS = 5;

export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (job.status !== "review") return jsonError("This design isn't waiting for your review.", 409);
  const body = (await req.json().catch(() => ({}))) as { action?: string; text?: string };
  if (body.action === "approve") {
    job.status = "approved";
    await saveJob(job);
    return Response.json(toPublic(job));
  }
  if (body.action !== "changes") return jsonError("Please approve the design or describe the changes.");
  const text = String(body.text ?? "").trim();
  if (text.length < 3) return jsonError("Please tell us what to change.");
  if (job.change_requests.length >= MAX_CHANGE_ROUNDS)
    return jsonError(`You've used all ${MAX_CHANGE_ROUNDS} change rounds for this design. You can start a new design.`, 429);
  job.change_requests.push({ at: Date.now(), text: text.slice(0, 1000) });
  try {
    await dispatch(job, "build", baseUrl(req));
  } catch (e) {
    job.change_requests.pop();
    return jsonError((e as Error).message, 502);
  }
  job.build = undefined;
  await saveJob(job);
  return Response.json(toPublic(job));
}
