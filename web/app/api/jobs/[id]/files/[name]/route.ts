import { storage } from "@/lib/blobstore";
import { Refusal, route } from "@/lib/http";
import { getJob, productionNames } from "@/lib/jobs";

export const runtime = "nodejs";

const LINK_SECONDS = 15 * 60;

/**
 * Photo, variation pictures and renders for the customer; production files only after payment. The answer is a
 * short-lived signed link: files can be hundreds of MB and must not pass through a function that stops after 60 s.
 */
export const GET = route<{ id: string; name: string }>("jobs.file", async (_req, { id, name }) => {
  const job = await getJob(id);
  const b = job.build;
  const deliverable = productionNames(b).includes(name);
  if (deliverable && job.status !== "paid") throw new Refusal("Please complete the payment to download.", 402);
  const viewable = [job.photo, ...(b?.renders ?? []), ...(b?.renders_metal_only ?? []), ...Object.values(b?.previews ?? {}), b?.comparison, ...(job.variations ?? []).map((v) => v.image)];
  const file = job.files[name];
  if (!file || !(deliverable || viewable.includes(name))) throw new Refusal("Not found", 404);
  const url = await storage().signGet(file.path, LINK_SECONDS, deliverable);
  return new Response(null, { status: 302, headers: { Location: url, "Cache-Control": `private, max-age=${deliverable ? 0 : LINK_SECONDS - 300}` } });
});
