// Payments: Stripe Checkout in TEST mode only ($20 per design). Live keys are refused until the founder
// decides to launch. Without a Stripe key, a mock payment is allowed only when ALLOW_MOCK_PAYMENTS=1
// (dev and tests), so production never hands out files for free by accident.
import "server-only";
import Stripe from "stripe";

export const PRICE_CENTS = 2000;

export function paymentsMode(): "stripe" | "mock" | "off" {
  const key = process.env.STRIPE_SECRET_KEY;
  if (key) return key.startsWith("sk_test_") || key.startsWith("rk_test_") ? "stripe" : "off";
  if (process.env.ALLOW_MOCK_PAYMENTS === "1" || process.env.NODE_ENV === "development") return "mock";
  return "off";
}

let client: Stripe | null = null;
export function stripe(): Stripe {
  if (paymentsMode() !== "stripe") throw new Error("Stripe test key is not configured");
  client ??= new Stripe(process.env.STRIPE_SECRET_KEY as string);
  return client;
}
