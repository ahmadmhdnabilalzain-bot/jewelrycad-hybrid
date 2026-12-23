import { requireEngine } from "@/lib/engine";
import { readBody, route } from "@/lib/http";
import { reportForEngine, saveReportResult } from "@/lib/reports";

export const runtime = "nodejs";

export const GET = route<{ id: string }>("engine.casting_report", async (req, { id }) => {
  requireEngine(req);
  return Response.json(await reportForEngine(id), { headers: { "Cache-Control": "no-store" } });
});

export const POST = route<{ id: string }>("engine.casting_report_result", async (req, { id }) => {
  requireEngine(req);
  await saveReportResult(id, await readBody(req));
  return Response.json({ ok: true });
});
