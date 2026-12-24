import { route, readForm } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { newPhoto } from "@/lib/orders";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.photo", async (req, { id }) => {
  const job = await getJob(id);
  return Response.json(toPublic(await newPhoto(job, await readForm(req, "Please choose a photo."))));
});
