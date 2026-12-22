import { readBody, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { takeClientTurn } from "@/lib/limits";
import { fileReport } from "@/lib/reports";

export const runtime = "nodejs";

/** "Report a casting problem" on a delivered order. Photos follow one at a time (./[report]/photos). */
export const POST = route<{ id: string }>("jobs.report", async (req, { id }) => {
  const job = await getJob(id);
  const body = await readBody(req);
  await takeClientTurn(req, "reports");
  const { job: saved, id: report } = await fileReport(job, body);
  return Response.json({ ...toPublic(saved), report_id: report });
});
