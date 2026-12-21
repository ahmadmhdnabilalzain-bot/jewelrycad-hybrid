import { readBody, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { choose } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.choices", async (req, { id }) =>
  Response.json(toPublic(await choose(await getJob(id), await readBody(req)))),
);
