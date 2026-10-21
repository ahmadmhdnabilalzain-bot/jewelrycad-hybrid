import { randomUUID } from "node:crypto";
import { signedFileUrl } from "@/lib/engine";
import { baseUrl, jsonError, refreshJob, toPublic } from "@/lib/jobs";
import { isCategory, MAX_PHOTO_BYTES, MAX_PHOTOS, MAX_REPORTS, openIssue, PARTS, PHOTO_LINK_TTL, type Part } from "@/lib/reports";
import { saveFile, saveJob } from "@/lib/store";
import { KARATS, type FieldReport, type Karat } from "@/lib/types";

export const runtime = "nodejs";

const IMAGE_TYPES: Record<string, string> = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };

/** Emails and phone-like numbers are cut from the free text: the issue carries no customer PII (issue #133). */
const redact = (s: string) =>
  s.replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, "[email]").replace(/\+?\d[\d\s().-]{7,}\d/g, "[number]");

/** "Report a casting problem" on a delivered (paid) order: stored with the order, then a `field-report` issue. */
export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const job = await refreshJob((await ctx.params).id);
  if (!job) return jsonError("We couldn't find this design.", 404);
  if (!job.payment?.paid_at) return jsonError("Casting reports are for delivered orders.", 409);
  if ((job.field_reports?.length ?? 0) >= MAX_REPORTS)
    return jsonError(`You've sent ${MAX_REPORTS} reports for this design. Please contact us for anything else.`, 429);
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return jsonError("Please choose what went wrong.");
  }
  const category = String(form.get("category") || "");
  if (!isCategory(category)) return jsonError("Please choose what went wrong.");
  const karat = String(form.get("karat") || job.choices?.karat || "18k") as Karat;
  if (!KARATS.includes(karat)) return jsonError("Please choose the karat that was cast.");
  const part = String(form.get("part") || "");
  if (part && !PARTS.includes(part as Part)) return jsonError("Please choose the part of the piece.");
  const printer = String(form.get("printer") || "").trim().slice(0, 120);
  const text = redact(String(form.get("text") || "").trim()).slice(0, 2000);
  const photos = form.getAll("photos").filter((p): p is File => p instanceof File && p.size > 0);
  if (photos.length > MAX_PHOTOS) return jsonError(`Please add at most ${MAX_PHOTOS} photos.`);
  for (const p of photos) {
    if (!IMAGE_TYPES[p.type]) return jsonError("Please use JPG, PNG or WebP photos.");
    if (p.size > MAX_PHOTO_BYTES) return jsonError("A photo is too large. Please use ones under 8 MB.", 413);
  }

  const rid = randomUUID().slice(0, 8);
  const report: FieldReport = {
    id: rid,
    at: Date.now(),
    category,
    karat,
    ...(printer && { printer }),
    ...(part && { part }),
    ...(text && { text }),
    photos: [],
  };
  for (const [i, p] of photos.entries()) {
    const name = `report-${rid}-${i + 1}.${IMAGE_TYPES[p.type]}`;
    await saveFile(job, name, Buffer.from(await p.arrayBuffer()), p.type);
    report.photos.push(name);
  }
  await saveFile(job, `report-${rid}.json`, JSON.stringify(report), "application/json");
  const base = baseUrl(req);
  try {
    report.issue = await openIssue(job, report, report.photos.map((n) => signedFileUrl(base, job, n, PHOTO_LINK_TTL)));
  } catch (e) {
    await saveJob(job); // the photos are kept; the customer can send the report again
    return jsonError((e as Error).message, 502);
  }
  job.field_reports = [...(job.field_reports ?? []), report];
  await saveJob(job);
  return Response.json({ ...toPublic(job), report_id: rid });
}
