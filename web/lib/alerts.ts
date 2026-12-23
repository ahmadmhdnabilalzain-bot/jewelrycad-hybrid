// Tells the people who run the shop that something needs them. The repository and its issues are public, so an
// alert only ever carries a kind and an opaque reference; what it stands for is read from the app with the secret
// (GET /api/engine/runs/<reference>, or /api/engine/reports/<reference> for a casting report).
import "server-only";
import { createRecord } from "./store";
import { repo } from "./config";
import { log, logError } from "./log";

const KINDS = {
  design_needs_a_person: "A design could not be finished automatically. The customer sees “being finalized”.",
  design_cannot_be_made: "URGENT: the engine says it cannot make a design. The customer sees “being finalized”: a person takes it over.",
  stage_stopped: "An engine stage stopped before it was finished. The app starts it again; the customer sees no failure.",
  paid_twice: "An order was paid more than once. Refund the extra payment in Stripe.",
  paid_while_changing: "A payment arrived while the design was being changed. Check the order.",
  payment_without_order: "Stripe reported a payment for an order we don't have. Look it up in Stripe.",
  daily_limit_reached: "Today's limit on engine runs is used up: new customers are asked to come back tomorrow.",
  casting_report: "A factory reported a casting problem on a delivered order.",
} as const;
export type AlertKind = keyof typeof KINDS;

async function openIssue(kind: AlertKind, reference: string): Promise<void> {
  const res = await fetch(`https://api.github.com/repos/${repo()}/issues`, {
    method: "POST",
    headers: githubHeaders(),
    body: JSON.stringify({
      title: `Order alert: ${kind} ${reference}`,
      // the ```json block is what engine/field_report.py reads
      body: `${KINDS[kind]}\n\n\`\`\`json\n${JSON.stringify({ [kind === "casting_report" ? "report_id" : "reference"]: reference })}\n\`\`\`\n`,
      labels: [kind === "casting_report" ? "field-report" : "order-alert"],
    }),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) throw new Error(`GitHub issue: HTTP ${res.status}`);
}

async function postToWebhook(url: string, kind: AlertKind, reference: string, reason?: string): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: `${KINDS[kind]} Reference: ${reference}${reason ? ` Reason: ${reason}` : ""}`, kind, reference, reason }),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) throw new Error(`alert webhook: HTTP ${res.status}`);
}

export const githubHeaders = () => ({
  Accept: "application/vnd.github+json",
  Authorization: `Bearer ${process.env.GITHUB_TOKEN}`,
  "X-GitHub-Api-Version": "2022-11-28",
  "Content-Type": "application/json",
});

/**
 * Raise an alert once per kind and reference. It never stops the customer's request: a channel that is down is logged.
 * `reason` goes to the private webhook only, never into the public issue.
 */
export async function raiseAlert(kind: AlertKind, reference: string, reason?: string): Promise<void> {
  try {
    if (!(await createRecord(`alerts/${kind}-${reference}.json`, { kind, reference, at: Date.now() }))) return;
  } catch (e) {
    logError("alert_not_recorded", e, { kind, reference });
  }
  log("alert", { kind, reference });
  const channels: Promise<void>[] = [];
  if (process.env.ALERT_WEBHOOK_URL) channels.push(postToWebhook(process.env.ALERT_WEBHOOK_URL, kind, reference, reason));
  if (process.env.GITHUB_TOKEN) channels.push(openIssue(kind, reference));
  for (const r of await Promise.allSettled(channels))
    if (r.status === "rejected") logError("alert_not_sent", r.reason, { kind, reference });
}
