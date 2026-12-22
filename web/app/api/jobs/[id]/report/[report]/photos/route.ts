import { readForm, Refusal, route } from "@/lib/http";
import { getJob } from "@/lib/jobs";
import { addReportPhoto } from "@/lib/reports";

export const runtime = "nodejs";

export const POST = route<{ id: string; report: string }>("jobs.report.photo", async (req, { id, report }) => {
  const photo = (await readForm(req, "Please choose a photo.")).get("photo");
  if (!(photo instanceof File) || photo.size === 0) throw new Refusal("Please choose a photo.", 400);
  await addReportPhoto(await getJob(id), report, photo);
  return Response.json({ ok: true });
});
