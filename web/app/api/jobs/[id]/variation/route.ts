import { readBody, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { pickVariation } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.variation", async (req, { id }) =>
  Response.json(toPublic(await pickVariation(await getJob(id), (await readBody(req)).variation_id))),
);
