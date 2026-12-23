import Stripe from "stripe";
import { Refusal, route } from "@/lib/http";
import { log } from "@/lib/log";
import { handleStripeEvent, paymentsMode, stripe } from "@/lib/payments";

export const runtime = "nodejs";

/** Stripe tells us about payments here, whether or not the customer comes back. 5xx makes Stripe send it again. */
export const POST = route("stripe.webhook", async (req) => {
  const secret = process.env.STRIPE_WEBHOOK_SECRET;
  if (paymentsMode() !== "stripe" || !secret) throw new Refusal("not configured", 503);
  let event: Stripe.Event;
  try {
    event = await stripe().webhooks.constructEventAsync(await req.text(), req.headers.get("stripe-signature") ?? "", secret);
  } catch (e) {
    if (e instanceof Stripe.errors.StripeSignatureVerificationError) throw new Refusal("bad signature", 400);
    throw e;
  }
  const outcome = await handleStripeEvent(event);
  log("stripe_event", { type: event.type, outcome });
  return Response.json({ received: true });
});
