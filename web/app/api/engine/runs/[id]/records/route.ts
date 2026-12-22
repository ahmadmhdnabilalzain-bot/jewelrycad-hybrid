import { findRun, requireEngine } from "@/lib/engine";
import { readBody, route } from "@/lib/http";
import { bookRecords, parseRecords } from "@/lib/savedWork";

export const runtime = "nodejs";

/** The records of everything this run has paid for, sent before each paid request. 409: do not send it. */
export const POST = route<{ id: string }>("engine.records", async (req, { id }) => {
  requireEngine(req);
  const run = await findRun(id);
  await bookRecords(run, parseRecords((await readBody(req)).records));
  return Response.json({ ok: true });
});
