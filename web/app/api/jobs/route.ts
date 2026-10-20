import { randomUUID } from "node:crypto";
import { dispatch } from "@/lib/engine";
import { baseUrl, jsonError, toPublic } from "@/lib/jobs";
import { parseSize } from "@/lib/sizes";
import { saveFile, saveJob } from "@/lib/store";
import { PIECE_TYPES, type Job, type PieceType } from "@/lib/types";

export const runtime = "nodejs";

const MAX_BYTES = 4 * 1024 * 1024; // the browser shrinks photos to ≤ 2048 px before upload
const IMAGE_TYPES: Record<string, string> = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };

export async function POST(req: Request) {
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return jsonError("Please choose a photo.");
  }
  const photo = form.get("photo");
  if (!(photo instanceof File) || photo.size === 0) return jsonError("Please choose a photo.");
  const ext = IMAGE_TYPES[photo.type];
  if (!ext) return jsonError("Please use a JPG, PNG or WebP photo.");
  if (photo.size > MAX_BYTES) return jsonError("That photo is too large. Please use one under 4 MB.", 413);

  const piece = String(form.get("piece_type") || "auto") as PieceType;
  if (!PIECE_TYPES.includes(piece)) return jsonError("Please choose what kind of piece it is.");
  let sizeInput: unknown = null;
  try {
    sizeInput = JSON.parse(String(form.get("size") || "null"));
  } catch {
    return jsonError("Please enter the size.");
  }
  const size = parseSize(piece, sizeInput);
  if ("error" in size) return jsonError(size.error);

  const now = Date.now();
  const job: Job = {
    id: randomUUID(),
    createdAt: now,
    updatedAt: now,
    status: "analyzing",
    piece_type: piece,
    size,
    photo: `photo.${ext}`,
    attempt: 0,
    stage: "analyze",
    progress: 0,
    step: "Queued",
    change_requests: [],
    files: {},
  };
  await saveFile(job, job.photo, Buffer.from(await photo.arrayBuffer()), photo.type);
  try {
    await dispatch(job, "analyze", baseUrl(req));
  } catch (e) {
    return jsonError((e as Error).message, 502);
  }
  await saveJob(job);
  return Response.json(toPublic(job), { status: 201 });
}
