import { readBody, Refusal, route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";
import { confirmPayment, paymentsMode, recordPayment } from "@/lib/payments";

export const runtime = "nodejs";

/** The customer is back from Stripe, or pressed the test "pay" button. We ask Stripe; the URL alone proves nothing. */
export const POST = route<{ id: string }>("jobs.confirm", async (req, { id }) => {
  let job = await getJob(id);
  if (job.status === "paid") return Response.json(toPublic(job));
  if (job.status !== "approved") throw new Refusal("This design isn't waiting for payment.");
  const { mock, session_id } = await readBody(req);
  const mode = paymentsMode();
  if (mode === "mock" && mock === true) job = (await recordPayment(job.ref, "mock")) ?? job;
  if (mode === "stripe") job = await confirmPayment(job, typeof session_id === "string" ? session_id : undefined);
  if (job.status !== "paid") throw new Refusal("We don't see a payment for this design yet.", 402);
  return Response.json(toPublic(job));
});
