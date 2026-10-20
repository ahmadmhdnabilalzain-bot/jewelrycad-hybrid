import { jsonError, refreshJob } from "@/lib/jobs";
import { readFile } from "@/lib/store";

export const runtime = "nodejs";

/** Photo, variation images and renders for the customer; production files only after payment. */
export async function GET(_req: Request, ctx: { params: Promise<{ id: string; name: string }> }) {
  const { id, name } = await ctx.params;
  const job = await refreshJob(id);
  if (!job) return jsonError("Not found", 404);
  const d = job.build?.deliverables ?? {};
  const deliverable = Object.values(d).includes(name);
  const viewable =
    name === job.photo || job.build?.renders.includes(name) || job.variations?.some((v) => v.image === name);
  if (deliverable && !job.payment?.paid_at) return jsonError("Please complete the payment to download.", 402);
  if (!deliverable && !viewable) return jsonError("Not found", 404);
  const f = await readFile(job, name);
  if (!f) return jsonError("Not found", 404);
  const headers: Record<string, string> = {
    "Content-Type": f.contentType,
    "Cache-Control": "private, max-age=300",
    "X-Content-Type-Options": "nosniff",
  };
  if (f.contentType === "image/svg+xml") headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'";
  if (deliverable) headers["Content-Disposition"] = `attachment; filename="jewelry-${job.id.slice(0, 8)}-${name}"`;
  if (f.size) headers["Content-Length"] = String(f.size);
  return new Response(f.body, { headers });
}
