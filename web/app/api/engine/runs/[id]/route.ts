import { findRun, isCurrent, requireEngine, workOrder } from "@/lib/engine";
import { Refusal, route } from "@/lib/http";
import { loadByRef } from "@/lib/store";

export const runtime = "nodejs";

/** The engine asks what it has to do. 409: the order has moved on, so there is nothing to spend money on. */
export const GET = route<{ id: string }>("engine.run", async (req, { id }) => {
  requireEngine(req);
  const run = await findRun(id);
  const job = await loadByRef(run.ref);
  if (!job) throw new Refusal("unknown job", 404);
  if (!isCurrent(job, id)) throw new Refusal("not the current run", 409);
  return Response.json(await workOrder(run, job), { headers: { "Cache-Control": "no-store" } });
});
