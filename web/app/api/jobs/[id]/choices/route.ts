import { readBody, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { sendMail } from "@/lib/mail";
import { choose } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.choices", async (req, { id }) => {
  const job = await choose(await getJob(id), await readBody(req));
  await sendMail("started", job);
  return Response.json(toPublic(job));
});
