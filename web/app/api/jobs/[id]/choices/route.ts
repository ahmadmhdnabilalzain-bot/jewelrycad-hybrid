import { dispatch } from "@/lib/engine";
import { baseUrl, jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { parseSize, sizeKind } from "@/lib/sizes";
import { saveJob } from "@/lib/store";
import { KARATS, WEIGHT_VERSIONS, type Karat, type WeightVersion } from "@/lib/types";

export const runtime = "nodejs";

export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (job.status !== "choose" || !job.analysis) return jsonError("These choices can't be changed right now.", 409);
  const body = (await req.json().catch(() => ({}))) as Record<string, unknown>;

  const karat = String(body.karat ?? "18k") as Karat;
  if (!KARATS.includes(karat)) return jsonError("Please choose the gold karat.");
  const weight_version = String(body.weight_version ?? "recommended") as WeightVersion;
  if (!WEIGHT_VERSIONS.includes(weight_version)) return jsonError("Please choose a weight version.");
  let stone_type: string | null = null;
  if (job.analysis.stone_options.length) {
    stone_type = String(body.stone_type ?? "");
    if (!job.analysis.stone_options.some((o) => o.stone_type === stone_type)) return jsonError("Please choose a stone type.");
  }
  // The size is asked here when the customer let the engine decide the piece type.
  const kind = sizeKind(job.analysis.piece_type);
  if ((kind === "ring" || kind === "length") && job.size.kind !== (kind === "ring" ? "ring" : "length")) {
    const size = parseSize(job.analysis.piece_type, body.size);
    if ("error" in size) return jsonError(size.error);
    job.size = size;
  }
  const variations = Boolean(body.variations);
  job.choices = { karat, weight_version, stone_type, variations, variation_id: null };
  try {
    await dispatch(job, variations ? "variations" : "build", baseUrl(req));
  } catch (e) {
    return jsonError((e as Error).message, 502);
  }
  await saveJob(job);
  return Response.json(toPublic(job));
}
