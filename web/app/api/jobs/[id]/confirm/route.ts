import { jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { paymentsMode, PRICE_CENTS, stripe } from "@/lib/payments";
import { saveJob } from "@/lib/store";

export const runtime = "nodejs";

/** Called when the customer returns from Stripe Checkout (or presses the test "pay" button). */
export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (job.payment?.paid_at) return Response.json(toPublic(job));
  if (job.status !== "approved") return jsonError("This design isn't waiting for payment.", 409);
  const body = (await req.json().catch(() => ({}))) as { session_id?: string; mock?: boolean };
  const mode = paymentsMode();

  if (mode === "mock" && body.mock) {
    job.payment = { mode: "mock", paid_at: Date.now(), amount_cents: PRICE_CENTS };
  } else if (mode === "stripe" && (body.session_id || job.payment?.session_id)) {
    // the session from the return URL, or the one stored at checkout (customer closed the tab before returning)
    const sid = (body.session_id || job.payment?.session_id) as string;
    const s = await stripe().checkout.sessions.retrieve(sid).catch(() => null);
    const ok = s && s.payment_status === "paid" && s.metadata?.job_id === job.id && s.amount_total === PRICE_CENTS;
    if (!ok) return jsonError("We couldn't confirm the payment yet. If you paid, refresh in a moment.", 402);
    job.payment = { mode: "stripe", session_id: s.id, paid_at: Date.now(), amount_cents: PRICE_CENTS };
  } else {
    return jsonError("Payment not confirmed.", 402);
  }
  job.status = "paid";
  await saveJob(job);
  return Response.json(toPublic(job));
}
