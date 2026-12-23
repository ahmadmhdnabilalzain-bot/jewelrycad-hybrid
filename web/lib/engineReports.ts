// What the engine tells us about a run (contract: web/ENGINE_CONTRACT.md), and what it does to the job.
import "server-only";
import { raiseAlert } from "./alerts";
import { storage } from "./blobstore";
import { FINALIZING_MESSAGE } from "./copy";
import { findRun, isCurrent, MAX_RETRIES, startStage, type EngineRun } from "./engine";
import { Refusal } from "./http";
import { isStale } from "./jobs";
import { log } from "./log";
import { sendMail } from "./mail";
import { setAside } from "./savedWork";
import { filePath, loadByRef, updateJob } from "./store";
import { parseSize } from "./sizes";
import {
  GOLD_COLOURS, KARATS, PIECE_TYPES, WEIGHT_VERSIONS,
  type Analysis, type BuildResult, type ChangeOutcome, type GoldColour, type Job, type Karat, type StoredFile, type Variation, type WeightVersion, WORK_STAGES, type WorkStage } from "./types";

const STATUSES = ["running", "done", "failed", "finalizing", "needs_attention", "unchanged", "cannot_be_made"] as const;
export type ReportedFile = { name: string; size: number; sha256?: string };
export type EngineReport = {
  status: (typeof STATUSES)[number];
  progress?: number;
  step?: string;
  stage?: string;
  message?: string;
  result?: Record<string, unknown>;
  files?: ReportedFile[];
};

export const NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$/;
const TYPES: Record<string, string> = {
  png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", svg: "image/svg+xml",
  md: "text/markdown; charset=utf-8", stl: "model/stl", "3dm": "model/vnd.3dm", pdf: "application/pdf", json: "application/json", glb: "model/gltf-binary", zip: "application/zip",
};
export const typeFor = (name: string) => TYPES[name.split(".").pop()?.toLowerCase() ?? ""] ?? "application/octet-stream";

export function parseFiles(value: unknown): ReportedFile[] {
  if (value === undefined) return [];
  if (!Array.isArray(value) || value.length > 80) throw new Refusal("files: a list of at most 80", 422);
  return value.map((f: ReportedFile) => {
    if (!NAME_RE.test(String(f?.name)) || !Number.isInteger(f.size) || f.size < 0) throw new Refusal("files: each needs a plain name and a size", 422);
    return { name: f.name, size: f.size, sha256: /^[0-9a-f]{64}$/.test(String(f.sha256)) ? f.sha256 : undefined };
  });
}

export function parseReport(body: Record<string, unknown>): EngineReport {
  if (!STATUSES.includes(body.status as EngineReport["status"])) throw new Refusal("bad status", 422);
  return { ...body, files: parseFiles(body.files) } as EngineReport;
}

/** The files the engine says it uploaded, checked against what storage really holds. */
async function confirmUploads(run: EngineRun, files: ReportedFile[]): Promise<StoredFile[]> {
  return Promise.all(
    files.map(async (f) => {
      const path = filePath(run.ref, run.id, f.name);
      const stored = await storage().stat(path);
      if (stored?.size !== f.size) throw new Refusal(`file ${f.name}: ${stored ? `${stored.size} of ${f.size} bytes` : "not"} uploaded`, 422);
      return { ...f, path, contentType: typeFor(f.name) };
    }),
  );
}

/** Take in one report. Repeats and reports of an older run change nothing, so the engine may always send again. */
export async function receiveReport(runId: string, report: EngineReport): Promise<{ status?: Job["status"]; ignored?: string }> {
  const run = await findRun(runId);
  const seen = await loadByRef(run.ref);
  if (!seen) throw new Refusal("unknown job", 404);
  if (!isCurrent(seen, runId)) return { ignored: "not the current run, or already received" };
  const files = await confirmUploads(run, report.files ?? []);

  let outcome: Outcome | null = null;
  const job = await updateJob(run.ref, (j) => {
    outcome = null;
    if (!isCurrent(j, runId)) return false;
    outcome = apply(j, report, setAside(j, run, files));
  });
  const o = outcome as Outcome | null; // set inside the callback, which TypeScript cannot see
  if (!job || !o) return { ignored: "not the current run, or already received" };
  if (report.status !== "running")
    log("stage_reported", { job: run.ref, run: runId, stage: run.stage, attempt: run.attempt, reported: report.status, status: job.status, problem: o.problem });
  if (report.status === "cannot_be_made") await raiseAlert("design_cannot_be_made", runId, job.escalation!.reason);
  else if (job.status === "finalizing") await raiseAlert("design_needs_a_person", runId, o.problem);
  // one calm mail when it goes to a person, so that nobody waits in silence
  if (job.status === "finalizing" && seen.status !== "finalizing") await sendMail("finalizing", job);
  if (job.status === "review") await sendMail("ready", job);
  if (job.status === "needs_attention") await sendMail("needs_attention", job);
  if (job.status !== "failed") return { status: job.status };
  await raiseAlert("stage_stopped", runId);
  return { status: (await recover(job, o.problem)).status };
}

/**
 * A stopped reading or variations run, and any run gone silent, is started again without asking: the customer only
 * sees it going on (founder rule 50). When no further run may start, a person takes the design. A replaced run that is
 * still alive is refused from here on, its paid bookings included.
 */
export async function recover(job: Job, reason = "the run stopped or went silent"): Promise<Job> {
  const silent = job.status !== "finalizing" && isStale(job);
  if (job.status !== "failed" && !silent) return job;
  const runId = job.run!.id;
  const unmoved = (j: Job) => j.run?.id === runId && j.status === job.status;
  if (job.retries < MAX_RETRIES) {
    try {
      return await startStage(job.ref, (j) => {
        if (!unmoved(j)) throw new Refusal("moved on");
        j.retries += 1;
        return j.stage;
      });
    } catch (e) {
      if (!(e instanceof Refusal)) throw e; // a Refusal: someone else moved it, or no run can start now
      reason = `${reason}; not started again: ${e.message}`;
    }
  }
  let given = false;
  await updateJob(job.ref, (j) => {
    given = unmoved(j);
    if (!given) return false;
    finalize(j, {}, [], reason);
  });
  const now = (await loadByRef(job.ref))!;
  if (given) {
    await raiseAlert("design_needs_a_person", runId, reason);
    await sendMail("finalizing", now);
  }
  return now;
}

type Outcome = { problem?: string };

/** The state change for one report. Pure: it only touches the job it is given. */
export function apply(job: Job, report: EngineReport, files: StoredFile[]): Outcome {
  job.run!.heard_at = Date.now();
  if (typeof report.progress === "number") job.progress = Math.max(0, Math.min(1, report.progress));
  const result = report.result ?? {};
  switch (report.status) {
    case "running":
      // a build waiting for a person keeps its own message; steps of the work behind it are not the customer's
      if (report.step && job.status !== "finalizing") job.step = report.step.slice(0, 140);
      if (job.stage === "build") reach(job, report.stage);
      return {};
    case "failed":
      // nothing is shown as failed (ledger #50): a build goes to a person, the other stages are started again
      if (job.stage === "build" || job.status === "finalizing") return finalize(job, {}, files, `engine: ${report.message ?? "stopped"}`);
      job.status = "failed";
      return { problem: `engine: ${report.message ?? "stopped"}` };
    case "finalizing":
      return finalize(job, (result.finalizing ?? {}) as FinalizingInfo, files, "engine: finalizing");
    case "needs_attention":
      return askForPhoto(job, (result.needs_attention ?? {}) as AttentionInfo, files, report.message);
    case "cannot_be_made":
      return escalate(job, files, (result.finalizing ?? {}) as FinalizingInfo, report.message);
    case "unchanged":
      return keepDesign(job, result);
    case "done":
      return finish(job, result, files);
  }
}

const DEFAULT_ETA_MINUTES = 240;
type FinalizingInfo = { eta_minutes?: unknown; attempts?: unknown };
type AttentionInfo = { reasons?: unknown; attempts?: unknown; photo?: unknown };
const count = (n: unknown) => (typeof n === "number" && Number.isFinite(n) ? n : undefined);

/** The design stays with us until it is right. The customer sees no failure and pays nothing (ledger #50). */
function finalize(job: Job, info: FinalizingInfo, files: StoredFile[], problem: string): Outcome {
  const eta = Math.max(1, Math.min(10080, Math.round(count(info.eta_minutes) ?? DEFAULT_ETA_MINUTES)));
  const now = Date.now();
  keep(job, files);
  job.status = "finalizing";
  job.error = job.attention = job.build = undefined;
  job.step = FINALIZING_MESSAGE;
  job.finalizing = { eta_minutes: eta, eta_at: now + eta * 60_000, attempts: count(info.attempts), since: job.finalizing?.since ?? now };
  job.mock = undefined; // the mock must not finish this attempt on its own
  return { problem };
}

export const PHOTO_REQUEST_MESSAGE = "Please upload a sharper photo of the piece, from the front, on a plain background.";

function askForPhoto(job: Job, info: AttentionInfo, files: StoredFile[], message?: string): Outcome {
  if (info.photo !== true) return finalize(job, { attempts: info.attempts }, files, "engine: needs attention");
  job.status = "needs_attention";
  job.mock = undefined;
  job.error = message?.slice(0, 400) || PHOTO_REQUEST_MESSAGE;
  job.attention = {
    reasons: (Array.isArray(info.reasons) ? info.reasons : []).map((r) => String(r).slice(0, 200)).slice(0, 8),
    attempts: count(info.attempts),
  };
  return {};
}

const keep = (job: Job, files: StoredFile[]) => files.forEach((f) => (job.files[f.name] = f));

function outcomes(result: Record<string, unknown>): ChangeOutcome[] {
  const list = Array.isArray(result.changes) ? (result.changes as Partial<ChangeOutcome>[]) : [];
  return list.slice(0, 20).map((c) => ({ text: String(c.text ?? "").slice(0, 300), applied: c.applied === true, note: c.note ? String(c.note).slice(0, 300) : undefined }));
}

/** Only forward: a piece the second jeweller sends back must not read as a failure (founder rule 50). */
function reach(job: Job, stage?: string): void {
  const order = Object.keys(WORK_STAGES);
  if (stage && order.indexOf(stage) > order.indexOf(job.work?.stage ?? ""))
    job.work = { stage: stage as WorkStage, since: job.work?.since ?? job.run!.started_at };
}

/** Every requested change gets an answer. One the engine did not mention counts as not made. */
function recordChanges(job: Job, result: Record<string, unknown>): void {
  const latest = job.change_requests.at(-1);
  if (!latest || latest.outcomes) return;
  const reported = outcomes(result);
  latest.outcomes = reported.length ? reported : [{ text: latest.text, applied: false }];
}

/** The parts of the order the engine changed on request ("in white gold"), so every page and the next build agree. */
function takeOrder(job: Job, order: unknown): void {
  const o = (order ?? {}) as Partial<Record<"karat" | "gold_colour" | "weight_version" | "stone_type" | "size", unknown>>;
  const c = job.choices;
  if (!c || !job.analysis) return;
  if (KARATS.includes(o.karat as Karat)) c.karat = o.karat as Karat;
  if (GOLD_COLOURS.includes(o.gold_colour as GoldColour)) c.gold_colour = o.gold_colour as GoldColour;
  if (WEIGHT_VERSIONS.includes(o.weight_version as WeightVersion)) c.weight_version = o.weight_version as WeightVersion;
  const stone = job.analysis.stone_options.find((s) => s.stone_type === o.stone_type);
  if (stone) c.stone_type = stone.stone_type;
  const size = o.size ? parseSize(job.analysis.piece_type, o.size) : null;
  if (size && !("error" in size)) job.size = size;
}

/** None of the requested changes could be made, so nothing was rebuilt: back to the design as it was. */
function keepDesign(job: Job, result: Record<string, unknown>): Outcome {
  if (!job.previous_build) return finalize(job, {}, [], "engine: unchanged, but there is no earlier design");
  recordChanges(job, result);
  job.build = job.previous_build;
  job.previous_build = undefined;
  job.finalizing = undefined;
  job.status = "review";
  return { problem: "no requested change could be made" };
}

/** The customer is never told a design cannot be made (founder rule 50): it is finalizing, and a person takes it over. */
function escalate(job: Job, files: StoredFile[], info: FinalizingInfo, message?: string): Outcome {
  job.escalation = { reason: message?.slice(0, 300) || "no reason given" };
  return finalize(job, info, files, `engine: cannot be made: ${job.escalation.reason}`);
}

const isPiece = (p?: Job["piece_type"]): p is Analysis["piece_type"] => p !== undefined && p !== "auto" && PIECE_TYPES.includes(p);

function finish(job: Job, result: Record<string, unknown>, files: StoredFile[]): Outcome {
  if (job.stage === "build") return finishBuild(job, result as Partial<BuildResult>, files);
  keep(job, files);
  job.progress = 1;
  job.finalizing = job.escalation = undefined; // a person may have delivered it
  if (job.stage === "analyze") {
    const a = result as Partial<Analysis>;
    const piece = [a.piece_type, job.piece_type].find(isPiece);
    job.status = "choose";
    if (!piece) return { problem: "the reading does not say what the piece is: the customer is asked" };
    job.analysis = {
      piece_type: piece,
      summary: a.summary ?? "",
      has_stones: Boolean(a.has_stones ?? a.stone_options?.length),
      gold_colour: a.gold_colour && GOLD_COLOURS.includes(a.gold_colour) ? a.gold_colour : undefined,
      stone_options: a.stone_options ?? [],
      weights: a.weights ?? {},
      needs_size: a.needs_size,
      spec: a.spec,
    };
    return {};
  }
  job.variations = ((result.variations as Variation[] | undefined) ?? []).filter((v) => files.some((f) => f.name === v.image));
  job.status = job.variations.length ? "pick_variation" : "failed";
  return job.variations.length ? {} : { problem: "no variation came with a picture" };
}

export const MIN_RENDERS = 6;

/** Why a finished build may not be offered for sale, or null when it may. */
export function whyNotForSale(b: Partial<BuildResult>, files: StoredFile[]): string | null {
  const has = (name?: string | null) => Boolean(name) && files.some((f) => f.name === name && f.size > 0);
  if (b.checks?.castable !== true) return "castability is not confirmed";
  if (b.checks.renders_deliverable !== true) return "the pictures are not confirmed as final";
  const renders = (b.renders ?? []).filter(has);
  if (renders.length < MIN_RENDERS) return `${renders.length} of ${MIN_RENDERS} pictures`;
  const missing = (["stl", "3dm", "pdf"] as const).filter((k) => !has(b.deliverables?.[k]));
  if (missing.length) return `missing: ${missing.join(", ")}`;
  return whyNotBothWeights(b, has);
}

/** A second weight and the factory page are promised only when they are all there and are separate files. */
function whyNotBothWeights(b: Partial<BuildResult>, has: (name?: string | null) => boolean): string | null {
  const names: string[] = [];
  for (const v of b.versions ? WEIGHT_VERSIONS : []) {
    const files = b.versions![v]; // a delivery in versions always has both
    for (const kind of ["stl", "3dm", "pdf"] as const) {
      if (!has(files?.[kind])) return `missing: ${v} ${kind}`;
      names.push(files![kind]!);
    }
  }
  if (new Set(names).size !== names.length) return "the two weights share a file";
  if (b.factory_page && !has(b.factory_page)) return "missing: the factory page";
  if (b.comparison && !has(b.comparison)) return "missing: the comparison";
  const sold = [...names, ...Object.values(b.deliverables ?? {}), b.factory_page];
  return b.comparison && sold.includes(b.comparison) ? "the comparison is a production file" : null;
}

function finishBuild(job: Job, b: Partial<BuildResult>, files: StoredFile[]): Outcome {
  const problem = whyNotForSale(b, files);
  if (problem) return finalize(job, {}, files, problem);
  const has = (name: string) => files.some((f) => f.name === name);
  keep(job, files);
  recordChanges(job, b as Record<string, unknown>);
  takeOrder(job, (b as Record<string, unknown>).order);
  job.build = {
    renders: b.renders!.filter(has),
    renders_metal_only: (b.renders_metal_only ?? []).filter(has),
    previews: Object.fromEntries(Object.entries(b.previews ?? {}).filter(([, preview]) => has(preview))),
    weights: b.weights,
    deliverables: b.deliverables!,
    versions: b.versions,
    factory_page: b.factory_page,
    comparison: b.comparison,
    lightest_reason: typeof b.lightest_reason === "string" ? b.lightest_reason.slice(0, 300) : undefined,
    checks: b.checks,
  };
  job.previous_build = job.finalizing = undefined;
  job.progress = 1;
  job.status = "review";
  return {};
}
