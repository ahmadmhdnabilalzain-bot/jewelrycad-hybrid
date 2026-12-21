import { readBody, Refusal, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { approve, requestChanges } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.review", async (req, { id }) => {
  const job = await getJob(id);
  const { action, text } = await readBody(req);
  if (action === "approve") return Response.json(toPublic(await approve(job)));
  if (action === "changes") return Response.json(toPublic(await requestChanges(job, String(text ?? "").trim())));
  throw new Refusal("Please approve the design or describe the changes.", 400);
});
