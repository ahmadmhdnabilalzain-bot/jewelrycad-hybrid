import { jsonError, refreshJob, toPublic } from "@/lib/jobs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  return Response.json(toPublic(job), { headers: { "Cache-Control": "no-store" } });
}
