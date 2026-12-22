import { Refusal, route } from "@/lib/http";
import { getJob } from "@/lib/jobs";
import { openCheckout, paymentsMode } from "@/lib/payments";

export const runtime = "nodejs";

export const POST = route<{ id: string }>("jobs.checkout", async (_req, { id }) => {
  const job = await getJob(id);
  if (job.status === "paid") return Response.json({ paid: true });
  if (job.status !== "approved") throw new Refusal("Please approve the design first.");
  const mode = paymentsMode();
  if (mode === "mock") return Response.json({ mock: true });
  if (mode === "off") throw new Refusal("Payments aren't switched on yet. Please try again later.", 503);
  const url = await openCheckout(job);
  return Response.json(url ? { url } : { paid: true });
});
