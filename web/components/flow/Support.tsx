import type { PublicJob } from "@/lib/types";

/** Where to ask, with the number to quote. Shown once the shop has a support address (SUPPORT_EMAIL). */
export function Support({ job }: { job: PublicJob }) {
  if (!job.support_email) return null;
  const subject = encodeURIComponent(`Order ${job.order_number}`);
  return (
    <p className="hint" style={{ textAlign: "center" }}>
      Order {job.order_number}. Questions? <a href={`mailto:${job.support_email}?subject=${subject}`}>{job.support_email}</a>
    </p>
  );
}
