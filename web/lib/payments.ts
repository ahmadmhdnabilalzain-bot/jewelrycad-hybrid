// Payments: Stripe Checkout in TEST mode only ($20 per design). Live keys are refused until the founder decides to
// launch. The source of truth is Stripe: an order is paid when Stripe says one of its sessions is, whether we hear it
// from the webhook, from the customer coming back, or by asking before we open another session.
import "server-only";
import Stripe from "stripe";
import { raiseAlert } from "./alerts";
import { baseUrl, engineMode } from "./config";
import { Refusal } from "./http";
import { log } from "./log";
import { sendMail } from "./mail";
import { updateJob } from "./store";
import type { Job, Payment } from "./types";

export const PRICE_CENTS = 2000;

/**
 * "mock" needs ALLOW_MOCK_PAYMENTS=1 (dev and tests), so production never hands out files for free by accident.
 * Real checkout needs the real engine: the mock engine's files are placeholders and must never be sold.
 */
export function paymentsMode(): "stripe" | "mock" | "off" {
  const key = process.env.STRIPE_SECRET_KEY;
  if (key) return /^[sr]k_test_/.test(key) && engineMode() === "github" ? "stripe" : "off";
  if (process.env.ALLOW_MOCK_PAYMENTS === "1" || process.env.NODE_ENV === "development") return "mock";
  return "off";
}

let client: Stripe | null = null;
export function stripe(): Stripe {
  if (paymentsMode() !== "stripe") throw new Error("Stripe test key is not configured");
  return (client ??= new Stripe(process.env.STRIPE_SECRET_KEY as string, { httpClient: Stripe.createFetchHttpClient(), timeout: 20_000 }));
}

const newPayment = (mode: Payment["mode"]): Payment => ({ mode, amount_cents: PRICE_CENTS, sessions: [] });

const isPaidFor = (s: Stripe.Checkout.Session, job: Pick<Job, "ref">) =>
  s.payment_status === "paid" && s.metadata?.order === job.ref && s.amount_total === PRICE_CENTS && s.currency === "usd";

/** Record a payment. Safe to repeat. A second, different payment for the same order is kept for a refund. */
export async function recordPayment(ref: string, mode: Payment["mode"], sessionId?: string): Promise<Job | null> {
  let extra = false;
  let isNew = false;
  const job = await updateJob(ref, (j) => {
    extra = isNew = false;
    const p = (j.payment ??= newPayment(mode));
    if (p.paid_at) {
      extra = Boolean(sessionId && sessionId !== p.session_id);
      if (!extra || p.duplicates?.includes(sessionId!)) return false;
      p.duplicates = [...(p.duplicates ?? []), sessionId!];
      return;
    }
    if (mode === "mock" && j.status !== "approved") throw new Refusal("This design isn't waiting for payment.");
    Object.assign(p, { paid_at: Date.now(), session_id: sessionId });
    if (sessionId && !p.sessions.includes(sessionId)) p.sessions.push(sessionId);
    if (j.status === "approved") j.status = "paid";
    isNew = true;
  });
  if (!job) return null;
  log("payment_recorded", { job: ref, status: job.status, extra });
  if (isNew && job.status === "paid") await sendMail("paid", job);
  if (extra) await raiseAlert("paid_twice", ref);
  else if (isNew && job.status !== "paid") await raiseAlert("paid_while_changing", ref);
  return job;
}

/** Ask Stripe about the sessions of an unpaid order. Records a payment if there is one; otherwise says which is open. */
async function checkSessions(job: Job): Promise<{ job: Job; open?: Stripe.Checkout.Session }> {
  let open: Stripe.Checkout.Session | undefined;
  for (const id of job.payment?.sessions ?? []) {
    const s = await stripe().checkout.sessions.retrieve(id);
    if (isPaidFor(s, job)) return { job: (await recordPayment(job.ref, "stripe", s.id)) ?? job };
    if (s.status === "open") open = s;
    if (s.status === "complete") throw new Refusal("Your payment is being processed. This page updates as soon as it is through.", 402);
  }
  return { job, open };
}

/** Did the customer pay? `sessionId` comes from the return URL and is only believed if Stripe ties it to this order. */
export async function confirmPayment(job: Job, sessionId?: string): Promise<Job> {
  if (job.payment?.paid_at) return job;
  if (sessionId && !job.payment?.sessions.includes(sessionId)) {
    const s = await retrieveIfKnown(sessionId);
    if (s && isPaidFor(s, job)) return (await recordPayment(job.ref, "stripe", s.id)) ?? job;
  }
  return (await checkSessions(job)).job;
}

async function retrieveIfKnown(id: string): Promise<Stripe.Checkout.Session | null> {
  try {
    return await stripe().checkout.sessions.retrieve(id);
  } catch (e) {
    if (e instanceof Stripe.errors.StripeInvalidRequestError) return null; // an id Stripe has never seen
    throw e;
  }
}

/** The one place to pay for this order: the session that is already open, or a new one. Null when it is paid. */
export async function openCheckout(approved: Job): Promise<string | null> {
  const { job, open } = await checkSessions(approved);
  if (job.payment?.paid_at) return null;
  if (open?.url) return open.url;

  const back = `${baseUrl()}/design/${job.id}`;
  const session = await stripe().checkout.sessions.create(
    {
      mode: "payment",
      allowed_payment_method_types: ["card"], // paid or not paid on return; slow methods would leave the order in between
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
      client_reference_id: job.ref,
      metadata: { order: job.ref },
      success_url: `${back}?session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${back}?cancelled=1`,
    },
    // two clicks at once send the same key, and Stripe answers both with the same session
    { idempotencyKey: `checkout-${job.ref}-${job.payment?.sessions.length ?? 0}` },
  );
  // Recorded even when the design changed meanwhile: the number of sessions is part of the idempotency key, so a
  // session left out here would come back from Stripe, already closed, the next time the customer wants to pay.
  const saved = await updateJob(job.ref, (j) => {
    const p = (j.payment ??= newPayment("stripe"));
    if (p.sessions.includes(session.id)) return false;
    p.sessions.push(session.id);
  });
  if (saved?.status !== "approved") {
    await stripe().checkout.sessions.expire(session.id);
    throw new Refusal("This design has just changed. Please reload the page.");
  }
  return session.url;
}

/** Before an approved design is changed: nobody may pay for the old one any more. Refuses when it was already paid. */
export async function closeCheckout(approved: Job): Promise<void> {
  if (!approved.payment?.sessions.length || paymentsMode() !== "stripe") return;
  const { job, open } = await checkSessions(approved);
  if (job.payment?.paid_at) throw new Refusal("Your payment has just come through, so your files are ready. Please reload the page.");
  if (open) await stripe().checkout.sessions.expire(open.id);
}

/** A verified webhook event. Sessions that are not ours are left alone. */
export async function handleStripeEvent(event: Stripe.Event): Promise<string> {
  if (event.type !== "checkout.session.completed" && event.type !== "checkout.session.async_payment_succeeded") return "not used";
  const session = event.data.object;
  const order = session.metadata?.order;
  if (!order || !/^[0-9a-f]{32}$/.test(order) || !isPaidFor(session, { ref: order })) return "not a paid order of this shop";
  const job = await recordPayment(order, "stripe", session.id);
  if (!job) {
    await raiseAlert("payment_without_order", session.id.slice(-12));
    return "order not found";
  }
  return "recorded";
}
