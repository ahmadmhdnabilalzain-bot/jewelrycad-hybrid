// Factory casting reports on a delivered order (PLAN Phase 6.3, issue #133). The report and its photos stay in
// private storage. The public GitHub issue carries an opaque report id and nothing else; the re-check reads the
// report, the photos and the delivered files from GET /api/engine/reports/<id> with the shared secret.
import "server-only";
import { randomUUID } from "node:crypto";
import { raiseAlert } from "./alerts";
import { readJson, storage } from "./blobstore";
import { REPORT_CATEGORIES, REPORT_PARTS } from "./copy";
import { Refusal } from "./http";
import { IMAGE_TYPES } from "./images";
import { log } from "./log";
import { productionNames } from "./jobs";
import { createRecord, loadByRef, saveFile, updateJob } from "./store";
import { KARATS, type FieldReport, type Job, type Karat } from "./types";

export const MAX_PHOTOS = 4;
export const MAX_PHOTO_BYTES = 4 * 1024 * 1024; // Vercel refuses request bodies over 4.5 MB; the browser shrinks photos
const MAX_REPORTS = 5;
const MAX_RESULT_CHARS = 100_000;
const LINK_SECONDS = 24 * 3600;

/** Emails and phone-like numbers are cut from free text, and it is kept to one line: nobody needs them to re-check a file. */
const clean = (value: unknown, max: number) =>
  String(value ?? "")
    .replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, "[email]")
    .replace(/\+?\d[\d\s().-]{7,}\d/g, "[number]")
    .replace(/[\s`]+/g, " ")
    .trim()
    .slice(0, max);

const recordPath = (id: string) => `reports/${id}.json`;

export async function fileReport(job: Job, body: Record<string, unknown>): Promise<{ job: Job; id: string }> {
  const category = String(body.category ?? "");
  if (!Object.hasOwn(REPORT_CATEGORIES, category)) throw new Refusal("Please choose what went wrong.", 400);
  const karat = String(body.karat || job.choices?.karat || "18k") as Karat;
  if (!KARATS.includes(karat)) throw new Refusal("Please choose the karat that was cast.", 400);
  const part = String(body.part ?? "");
  if (part && !(REPORT_PARTS as readonly string[]).includes(part)) throw new Refusal("Please choose the part of the piece.", 400);
  const id = randomUUID();
  const report: FieldReport = {
    id, at: Date.now(), category, karat, photos: [],
    part: part || undefined, printer: clean(body.printer, 120) || undefined, text: clean(body.text, 2000) || undefined,
  };
  const saved = await updateJob(job.ref, (j) => {
    if (j.status !== "paid") throw new Refusal("Casting reports are for delivered orders.");
    if ((j.field_reports?.length ?? 0) >= MAX_REPORTS)
      throw new Refusal(`You've sent ${MAX_REPORTS} reports for this design. Please contact us for anything else.`, 429);
    j.field_reports = [...(j.field_reports ?? []), report];
  });
  await createRecord(recordPath(id), { ref: job.ref });
  log("casting_report", { job: job.ref, report: id, category });
  await raiseAlert("casting_report", id);
  return { job: saved ?? job, id };
}

export async function addReportPhoto(job: Job, reportId: string, photo: File): Promise<Job> {
  const ext = IMAGE_TYPES[photo.type];
  if (!ext) throw new Refusal("Please use JPG, PNG or WebP photos.", 400);
  if (photo.size > MAX_PHOTO_BYTES) throw new Refusal("That photo is too large. Please use one under 4 MB.", 413);
  const check = (j: Job): FieldReport => {
    const report = j.field_reports?.find((r) => r.id === reportId);
    if (!report) throw new Refusal("We couldn't find this report.", 404);
    if (report.photos.length >= MAX_PHOTOS) throw new Refusal(`Please add at most ${MAX_PHOTOS} photos.`, 400);
    return report;
  };
  check(job);
  const name = `report-${randomUUID()}.${ext}`;
  const file = await saveFile(job.ref, "reports", name, Buffer.from(await photo.arrayBuffer()), photo.type);
  const saved = await updateJob(job.ref, (j) => {
    check(j).photos.push(name);
    j.files[name] = file;
  });
  return saved ?? job;
}

async function findReport(id: string): Promise<{ job: Job; report: FieldReport }> {
  const record = /^[0-9a-f-]{36}$/.test(id) ? await readJson<{ ref: string }>(recordPath(id)) : null;
  const job = record && (await loadByRef(record.ref));
  const report = job?.field_reports?.find((r) => r.id === id);
  if (!job || !report) throw new Refusal("unknown report", 404);
  return { job, report };
}

/** What the re-check found, kept with the order: private like the order, and deleted with it. */
export async function saveReportResult(id: string, result: Record<string, unknown>): Promise<void> {
  if (!Object.keys(result).length || JSON.stringify(result).length > MAX_RESULT_CHARS) throw new Refusal("a result, at most 100 kB", 400);
  const { job } = await findReport(id);
  await updateJob(job.ref, (j) => {
    const report = j.field_reports?.find((r) => r.id === id);
    if (!report) return false;
    report.result = result;
  });
  log("casting_report_checked", { report: id });
}

/** Everything the re-check needs. Only ever sent to the engine. */
export async function reportForEngine(id: string) {
  const { job, report } = await findReport(id);
  const signed = (name: string) => storage().signGet(job.files[name].path, LINK_SECONDS);
  const delivered = [...productionNames(job.build), "job_report.json"].filter((n) => job.files[n]);
  return {
    report_id: id,
    category: report.category,
    karat: report.karat,
    part: report.part ?? null,
    printer: report.printer ?? null,
    text: report.text ?? "",
    piece: job.analysis?.piece_type ?? null,
    target_id_mm: job.size.kind === "ring" ? job.size.inner_diameter_mm : null,
    photos: await Promise.all(report.photos.map(async (name) => ({ name, url: await signed(name) }))),
    result: report.result ?? null,
    files: await Promise.all(delivered.map(async (name) => ({ name, sha256: job.files[name].sha256 ?? null, url: await signed(name) }))),
  };
}
