// Is this deployment set up to serve customers? Names of what is missing, never values.
import "server-only";
import { usingBlob } from "./blobstore";
import { engineMode } from "./config";
import { paymentsMode } from "./payments";

export function health() {
  const problems: string[] = [];
  const set = (name: string) => Boolean(process.env[name]);
  if (engineMode() === "mock" && set("STRIPE_SECRET_KEY")) problems.push("payments are off: a Stripe key is set, but the engine is the mock");
  if (engineMode() === "github") for (const name of ["GITHUB_TOKEN", "ENGINE_CALLBACK_SECRET"]) if (!set(name)) problems.push(`${name} is not set`);
  if (paymentsMode() === "stripe" && !set("STRIPE_WEBHOOK_SECRET")) problems.push("STRIPE_WEBHOOK_SECRET is not set");
  if ((engineMode() === "github" || process.env.VERCEL_ENV === "production") && !set("ALERT_WEBHOOK_URL"))
    problems.push("ALERT_WEBHOOK_URL is not set: nobody is told why a customer is waiting");
  if (process.env.VERCEL_ENV === "production") {
    if (!usingBlob()) problems.push("BLOB_READ_WRITE_TOKEN is not set: designs are lost when the server restarts");
    if (!set("ALERT_WEBHOOK_URL") && !set("GITHUB_TOKEN")) problems.push("alerts have nowhere to go: set ALERT_WEBHOOK_URL or GITHUB_TOKEN");
  }
  return { ok: problems.length === 0, engine: engineMode(), payments: paymentsMode(), storage: usingBlob() ? "blob" : "local", problems };
}
