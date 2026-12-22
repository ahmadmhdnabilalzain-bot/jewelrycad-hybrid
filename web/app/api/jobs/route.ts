import { route, readForm, Refusal } from "@/lib/http";
import { IMAGE_TYPES } from "@/lib/images";
import { toPublic } from "@/lib/jobs";
import { clientKey, takeClientTurn } from "@/lib/limits";
import { startDesign } from "@/lib/orders";
import { parseSize } from "@/lib/sizes";
import { PIECE_TYPES, type PieceType } from "@/lib/types";

export const runtime = "nodejs";

const MAX_BYTES = 4 * 1024 * 1024; // the browser shrinks photos to ≤ 2048 px before upload

export const POST = route("jobs.create", async (req) => {
  const form = await readForm(req, "Please choose a photo.");
  const photo = form.get("photo");
  if (!(photo instanceof File) || photo.size === 0) throw new Refusal("Please choose a photo.", 400);
  const ext = IMAGE_TYPES[photo.type];
  if (!ext) throw new Refusal("Please use a JPG, PNG or WebP photo.", 400);
  if (photo.size > MAX_BYTES) throw new Refusal("That photo is too large. Please use one under 4 MB.", 413);

  const piece = String(form.get("piece_type") || "auto") as PieceType;
  if (!PIECE_TYPES.includes(piece)) throw new Refusal("Please choose what kind of piece it is.", 400);
  let sizeInput: unknown;
  try {
    sizeInput = JSON.parse(String(form.get("size") || "null"));
  } catch {
    throw new Refusal("Please enter the size.", 400);
  }
  const size = parseSize(piece, sizeInput);
  if ("error" in size) throw new Refusal(size.error, 400);

  await takeClientTurn(req, "designs");
  const job = await startDesign(clientKey(req), { name: `photo.${ext}`, type: photo.type, data: Buffer.from(await photo.arrayBuffer()) }, piece, size);
  return Response.json(toPublic(job), { status: 201 });
});
