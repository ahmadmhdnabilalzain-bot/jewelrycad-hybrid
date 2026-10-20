import { verifySig } from "@/lib/engine";
import { jsonError } from "@/lib/jobs";
import { loadJob, readFile } from "@/lib/store";

export const runtime = "nodejs";

/** Signed, time-limited download of a job input (the photo, a chosen variation image) for the engine. */
export async function GET(req: Request, ctx: { params: Promise<{ id: string; name: string }> }) {
  const { id, name } = await ctx.params;
  const url = new URL(req.url);
  const exp = Number(url.searchParams.get("exp"));
  if (!Number.isFinite(exp) || exp < Date.now() / 1000) return jsonError("expired", 403);
  if (!verifySig(`${id}/${name}/${exp}`, url.searchParams.get("sig"))) return jsonError("bad signature", 403);
  const job = await loadJob(id);
  const f = job && (await readFile(job, name));
  if (!f) return jsonError("not found", 404);
  return new Response(f.body, { headers: { "Content-Type": f.contentType, "Cache-Control": "no-store" } });
}
