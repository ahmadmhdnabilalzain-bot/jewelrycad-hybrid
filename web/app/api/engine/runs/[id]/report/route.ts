import { requireEngine } from "@/lib/engine";
import { parseReport, receiveReport } from "@/lib/engineReports";
import { readBody, route } from "@/lib/http";

export const runtime = "nodejs";

/** Progress and results of a run. 2xx: received, don't send again. 422: a file is not there yet. 5xx: send again. */
export const POST = route<{ id: string }>("engine.report", async (req, { id }) => {
  requireEngine(req);
  return Response.json({ ok: true, ...(await receiveReport(id, parseReport(await readBody(req)))) });
});
