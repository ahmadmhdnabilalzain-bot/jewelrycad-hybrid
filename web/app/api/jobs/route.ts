import { route, readForm, Refusal } from "@/lib/http";
import { toPublic } from "@/lib/jobs";
import { clientKey, takeClientTurn } from "@/lib/limits";
import { photoIn, startDesign } from "@/lib/orders";
import { parseSize } from "@/lib/sizes";
import { type PieceType } from "@/lib/types";
import { offeredKinds } from "@/lib/kinds";

export const runtime = "nodejs";

export const POST = route("jobs.create", async (req) => {
  const form = await readForm(req, "Please choose a photo.");
  const photo = await photoIn(form, "photo");

  const piece = String(form.get("piece_type")) as PieceType;
  if (!offeredKinds().includes(piece)) throw new Refusal("Please choose what kind of piece it is.", 400);
  let sizeInput: unknown;
  try {
    sizeInput = JSON.parse(String(form.get("size") || "null"));
  } catch {
    throw new Refusal("Please enter the size.", 400);
  }
  const size = parseSize(piece, sizeInput);
  if ("error" in size) throw new Refusal(size.error, 400);

  await takeClientTurn(req, "designs");
  const job = await startDesign(clientKey(req), photo, piece, size);
  return Response.json(toPublic(job), { status: 201 });
});
