import { readBody, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { correctPiece } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.piece", async (req, { id }) =>
  Response.json(toPublic(await correctPiece(await getJob(id), (await readBody(req)).piece_type))),
);
