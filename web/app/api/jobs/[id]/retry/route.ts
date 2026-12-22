import { route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { retry } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.retry", async (_req, { id }) => Response.json(toPublic(await retry(await getJob(id)))));
