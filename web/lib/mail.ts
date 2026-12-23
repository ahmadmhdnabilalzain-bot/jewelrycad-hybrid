// The emails of an order, for customers who left an address: the link, "ready" and the files, a request for a clearer
// photo, and "still finishing". None ever says that a design failed (founder rule 50). Sent through
// Resend when RESEND_API_KEY and MAIL_FROM are set; without them the app never asks for an address.
import "server-only";
import { baseUrl } from "./config";
import { log, logError } from "./log";
import type { Job } from "./types";

export const canEmail = () => Boolean(process.env.RESEND_API_KEY && process.env.MAIL_FROM);

const MAILS = {
  started: { subject: "Your design is on its way", text: "We're working on your design. You can follow it here, and we'll write again when it's ready:" },
  ready: { subject: "Your design is ready to look at", text: "Your design is ready. Look at it from every angle, and tell us if you'd like anything changed:" },
  needs_attention: { subject: "We need a clearer photo", text: "To go on, we need a clearer photo. See what would help here:" },
  finalizing: { subject: "We're still finishing your design", text: "We're still finishing your design by hand, and we'll write when it's ready. You can follow it here:" },
  paid: { subject: "Your factory files", text: "Thank you for your order. Your files are here whenever you need them; anyone with this link can open them:" },
} as const;

/** Never stops the order: an email that could not be sent is logged. */
export async function sendMail(kind: keyof typeof MAILS, job: Job): Promise<void> {
  if (!job.email || !canEmail()) return;
  const { subject, text } = MAILS[kind];
  const support = process.env.SUPPORT_EMAIL ? `\n\nQuestions? Write to ${process.env.SUPPORT_EMAIL}.` : "";
  try {
    const res = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${process.env.RESEND_API_KEY}`,
        "Content-Type": "application/json",
        "Idempotency-Key": `${job.ref}-${kind}-${job.attempt}`,
      },
      body: JSON.stringify({
        from: process.env.MAIL_FROM,
        to: [job.email],
        subject,
        text: `${text}\n\n${baseUrl()}/design/${job.id}\n\nOrder ${orderNumber(job)}${support}`,
      }),
      signal: AbortSignal.timeout(10_000),
    });
    if (!res.ok) throw new Error(`mail service: HTTP ${res.status}`);
    log("mail_sent", { job: job.ref, kind });
  } catch (e) {
    logError("mail_not_sent", e, { job: job.ref, kind });
  }
}

export const orderNumber = (job: Pick<Job, "ref">) => job.ref.slice(0, 8).toUpperCase();

/** An address we can write to, or undefined for none. Whether it exists only shows when we write. */
export const parseEmail = (value: unknown): string | null | undefined => {
  if (value === undefined || value === null || value === "") return undefined;
  const s = String(value).trim();
  return s.length <= 254 && /^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$/.test(s) ? s : null;
};
