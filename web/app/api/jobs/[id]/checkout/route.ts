import { jsonError, refreshJob } from "@/lib/jobs";
import { paymentsMode, PRICE_CENTS, stripe } from "@/lib/payments";
import { saveJob } from "@/lib/store";

export const runtime = "nodejs";

export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (job.payment?.paid_at) return Response.json({ paid: true });
  if (job.status !== "approved") return jsonError("Please approve the design first.", 409);

  const origin = new URL(req.url).origin;
  const back = `${origin}/design/${job.id}`;
  const mode = paymentsMode();
  if (mode === "mock") return Response.json({ mock: true });
  if (mode === "off") return jsonError("Payments aren't switched on yet. Please try again later.", 503);

  const session = await stripe().checkout.sessions.create({
    mode: "payment",
    line_items: [
      {
        quantity: 1,
        price_data: {
          currency: "usd",
          unit_amount: PRICE_CENTS,
          product_data: { name: "Jewelry design files", description: "Metal STL + 3DM + factory spec sheet" },
        },
      },
    ],
    client_reference_id: job.id,
    metadata: { job_id: job.id },
    success_url: `${back}?session_id={CHECKOUT_SESSION_ID}`,
    cancel_url: `${back}?cancelled=1`,
  });
  job.payment = { mode: "stripe", session_id: session.id, amount_cents: PRICE_CENTS };
  await saveJob(job);
  return Response.json({ url: session.url });
}
