import { requireEngine } from "@/lib/engine";
import { route } from "@/lib/http";
import { reportForEngine } from "@/lib/reports";

export const runtime = "nodejs";

export const GET = route<{ id: string }>("engine.casting_report", async (req, { id }) => {
  requireEngine(req);
  return Response.json(await reportForEngine(id), { headers: { "Cache-Control": "no-store" } });
});
