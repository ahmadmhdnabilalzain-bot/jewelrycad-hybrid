// The bridge to the heavy engine job. Two modes:
// - github: workflow_dispatch of .github/workflows/engine.yml on GitHub Actions; the job reports back by POSTing
//   to /api/engine/callback (contract: web/ENGINE_CONTRACT.md)
// - mock:   a built-in fake engine that advances with time, used in dev, the tests and until engine.yml is merged
import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { FINALIZING_MESSAGE } from "./copy";
import { saveFile } from "./store";
import type { Analysis, BuildResult, Job, Stage, Variation } from "./types";

export const engineMode = (): "github" | "mock" => {
  const m = process.env.ENGINE_MODE;
  if (m === "github" || m === "mock") return m;
  return process.env.GITHUB_TOKEN ? "github" : "mock";
};

const secret = () => process.env.ENGINE_CALLBACK_SECRET || (engineMode() === "mock" ? "mock-secret" : "");

export function sign(value: string): string {
  const s = secret();
  if (!s) throw new Error("ENGINE_CALLBACK_SECRET is not set");
  return createHmac("sha256", s).update(value).digest("hex");
}

export function verifySig(value: string, sig: string | null): boolean {
  if (!sig || !secret()) return false;
  const a = Buffer.from(sign(value));
  const b = Buffer.from(sig);
  return a.length === b.length && timingSafeEqual(a, b);
}

export function verifyBearer(header: string | null): boolean {
  const s = secret();
  if (!s || !header?.startsWith("Bearer ")) return false;
  const a = Buffer.from(header.slice(7));
  const b = Buffer.from(s);
  return a.length === b.length && timingSafeEqual(a, b);
}

/** A time-limited URL the engine can download a job input from (photo, chosen variation image). */
export function signedFileUrl(base: string, job: Job, name: string, ttlSec = 6 * 3600): string {
  const exp = Math.floor(Date.now() / 1000) + ttlSec;
  const sig = sign(`${job.id}/${name}/${exp}`);
  return `${base}/api/engine/file/${job.id}/${encodeURIComponent(name)}?exp=${exp}&sig=${sig}`;
}

/** Engine parameters for a stage (the `params` input of engine.yml, as JSON). */
export function stageParams(job: Job, stage: Stage, base: string) {
  const c = job.choices;
  const chosen = c?.variation_id ? job.variations?.find((v) => v.id === c.variation_id) : undefined;
  return {
    stage,
    attempt: job.attempt,
    piece_type: job.analysis?.piece_type ?? job.piece_type,
    size: job.size,
    karat: c?.karat ?? "18k",
    weight_version: c?.weight_version ?? "recommended",
    stone_type: c?.stone_type ?? null,
    variation: chosen ? { id: chosen.id, title: chosen.title, image_url: signedFileUrl(base, job, chosen.image) } : null,
    change_requests: job.change_requests.map((r) => r.text),
  };
}

export async function dispatch(job: Job, stage: Stage, base: string): Promise<void> {
  job.attempt += 1;
  job.stage = stage;
  job.status = ({ analyze: "analyzing", variations: "varying", build: "building" } as const)[stage];
  job.progress = 0;
  job.step = "Queued";
  job.error = undefined;
  job.attention = undefined;
  job.finalizing = undefined;
  if (engineMode() === "mock") {
    job.mock = { stage, startedAt: Date.now(), attempt: job.attempt };
    return;
  }
  const repo = process.env.GITHUB_REPO || "ahmadmhdnabilalzain-bot/jewelrycad-hybrid";
  const workflow = process.env.ENGINE_WORKFLOW || "engine.yml";
  const ref = process.env.ENGINE_REF || "main";
  const res = await fetch(`https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${process.env.GITHUB_TOKEN}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      ref,
      inputs: {
        job_id: job.id,
        stage,
        photo_url: signedFileUrl(base, job, job.photo),
        params: JSON.stringify(stageParams(job, stage, base)),
        callback_url: `${base}/api/engine/callback`,
      },
    }),
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    console.error("workflow_dispatch failed", res.status, text.slice(0, 500));
    throw new Error("We couldn't start the design engine. Please try again in a minute.");
  }
}

// ---- callbacks (shared by the real engine and the mock) --------------------------------------------

export type CallbackFile = { name: string; url?: string; data_base64?: string; content_type?: string };
export type Callback = {
  job_id: string;
  stage: Stage;
  attempt: number;
  status: "running" | "done" | "failed" | "finalizing" | "needs_attention";
  progress?: number;
  step?: string;
  message?: string;
  result?: Partial<Analysis> | { variations: Variation[] } | Partial<BuildResult>;
  files?: CallbackFile[];
};

const NAME_RE = /^[A-Za-z0-9._-]{1,120}$/;
const TYPES: Record<string, string> = {
  png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", svg: "image/svg+xml",
  stl: "model/stl", "3dm": "model/vnd.3dm", pdf: "application/pdf", json: "application/json", glb: "model/gltf-binary",
};
export const typeFor = (name: string) => TYPES[name.split(".").pop()?.toLowerCase() ?? ""] ?? "application/octet-stream";

async function fetchFile(f: CallbackFile): Promise<Buffer> {
  if (f.data_base64) return Buffer.from(f.data_base64, "base64");
  if (!f.url) throw new Error(`file ${f.name}: no url or data`);
  const u = new URL(f.url);
  if (u.protocol !== "https:") throw new Error(`file ${f.name}: https only`);
  const headers: Record<string, string> = {};
  // Release assets of a private repo: the API asset URL with the same token used for dispatch.
  if (u.hostname === "api.github.com" && process.env.GITHUB_TOKEN) {
    headers.Authorization = `Bearer ${process.env.GITHUB_TOKEN}`;
    headers.Accept = "application/octet-stream";
  }
  const res = await fetch(u, { headers, redirect: "follow" });
  if (!res.ok) throw new Error(`file ${f.name}: HTTP ${res.status}`);
  return Buffer.from(await res.arrayBuffer());
}

export { FINALIZING_MESSAGE };

export const PHOTO_REQUEST_MESSAGE =
  "Please upload a sharper photo of the piece, from the front, on a plain background. You haven't been charged.";

const DEFAULT_ETA_MINUTES = 240;

/**
 * The engine is still finishing and verifying the design internally (ledger #50): the customer is never shown a
 * failure. No files, no payment; a later `done` for the same attempt moves the job to review.
 */
function setFinalizing(job: Job, info: { eta_minutes?: unknown; attempts?: unknown }, message?: string) {
  const eta = typeof info.eta_minutes === "number" && Number.isFinite(info.eta_minutes)
    ? Math.max(1, Math.min(10080, Math.round(info.eta_minutes)))
    : DEFAULT_ETA_MINUTES;
  const now = Date.now();
  job.status = "finalizing";
  job.error = undefined;
  job.attention = undefined;
  job.build = undefined;
  job.step = (message || FINALIZING_MESSAGE).slice(0, 400);
  job.finalizing = {
    eta_minutes: eta,
    eta_at: now + eta * 60_000,
    attempts: typeof info.attempts === "number" ? info.attempts : undefined,
    since: job.finalizing?.since ?? now,
  };
  // the escalation is the engine's now: the mock must not finish this attempt on its own
  job.mock = undefined;
}

/** Apply an engine report to the job. Returns false when the report is stale (older attempt). */
export async function applyCallback(job: Job, cb: Callback): Promise<boolean> {
  if (cb.attempt !== job.attempt || cb.stage !== job.stage) return false;
  const expected: Record<Stage, Job["status"][]> = {
    analyze: ["analyzing"],
    variations: ["varying"],
    // a build still being finalized keeps accepting reports for the same attempt, above all its later `done`
    build: ["building", "finalizing"],
  };
  if (!expected[cb.stage].includes(job.status)) return false;

  if (typeof cb.progress === "number") job.progress = Math.max(0, Math.min(1, cb.progress));
  if (cb.step) job.step = String(cb.step).slice(0, 140);

  if (cb.status === "failed") {
    job.status = "failed";
    job.error = cb.message?.slice(0, 400) || "The design engine stopped with an error.";
    return true;
  }
  if (cb.status === "finalizing") {
    const fin = ((cb.result ?? {}) as { finalizing?: { eta_minutes?: unknown; attempts?: unknown } }).finalizing ?? {};
    setFinalizing(job, fin, cb.message);
    return true;
  }
  if (cb.status === "needs_attention") {
    const na = ((cb.result ?? {}) as { needs_attention?: { reasons?: unknown; attempts?: unknown; photo?: unknown } })
      .needs_attention ?? {};
    if (na.photo !== true) {
      // a legacy engine's "could not verify": an internal escalation, never a failure for the customer (ledger #50)
      setFinalizing(job, { attempts: na.attempts });
      return true;
    }
    // the photo is too poor to use (ENGINE_CONTRACT §2): ask for a clearer one; no files, never charged
    job.status = "needs_attention";
    job.mock = undefined;
    job.error = cb.message?.slice(0, 400) || PHOTO_REQUEST_MESSAGE;
    job.attention = {
      reasons: (Array.isArray(na.reasons) ? na.reasons : []).map((r) => String(r).slice(0, 200)).slice(0, 8),
      attempts: typeof na.attempts === "number" ? na.attempts : undefined,
    };
    return true;
  }
  if (cb.status !== "done") return true;

  for (const f of cb.files ?? []) {
    if (!NAME_RE.test(f.name)) throw new Error(`bad file name ${f.name}`);
    await saveFile(job, f.name, await fetchFile(f), f.content_type || typeFor(f.name));
  }
  const r = (cb.result ?? {}) as Record<string, unknown>;
  job.progress = 1;
  if (cb.stage === "analyze") {
    const a = r as Partial<Analysis>;
    job.analysis = {
      piece_type: a.piece_type ?? (job.piece_type === "auto" ? "ring" : job.piece_type),
      summary: a.summary ?? "",
      has_stones: Boolean(a.has_stones ?? a.stone_options?.length),
      stone_options: a.stone_options ?? [],
      weights: a.weights ?? {},
      needs_size: a.needs_size,
    };
    job.status = "choose";
  } else if (cb.stage === "variations") {
    const vs = ((r.variations as Variation[]) ?? []).filter((v) => job.files[v.image]);
    job.variations = vs;
    job.status = vs.length ? "pick_variation" : "failed";
    if (!vs.length) job.error = "No variations came back. Please try again.";
  } else {
    const b = r as Partial<BuildResult>;
    const renders = (b.renders ?? []).filter((n) => job.files[n]);
    if (!renders.length) {
      job.status = "failed";
      job.error = "The renders are missing. Please try again.";
      return true;
    }
    if (b.checks?.castable === false) {
      // belt and braces: a build the engine itself marks not castable is never offered for payment; it stays
      // with the engine (finalizing) instead of showing the customer a failure
      setFinalizing(job, {});
      return true;
    }
    job.build = { renders, weights: b.weights, deliverables: b.deliverables ?? {}, checks: b.checks };
    job.finalizing = undefined;
    job.status = "review";
  }
  return true;
}

// ---- mock engine ------------------------------------------------------------------------------------

const MOCK_STEPS: Record<Stage, string[]> = {
  analyze: ["Looking at your photo", "Recognising the piece and its stones", "Estimating gold weight"],
  variations: ["Keeping the core idea", "Drawing new versions"],
  build: [
    "Turning the photo into 3D",
    "Building the exact size",
    "Adding stone holders",
    "Making it castable and lighter",
    "Photographing it in the studio",
    "Preparing the factory files",
  ],
};

const mockSpeed = () => Math.max(0.05, Number(process.env.MOCK_SPEED || 1));
const MOCK_SECONDS: Record<Stage, number> = { analyze: 6, variations: 6, build: 14 };

/** Advance a mock job based on elapsed time. Mutates the job; returns true if anything changed. */
export async function advanceMock(job: Job): Promise<boolean> {
  const m = job.mock;
  if (engineMode() !== "mock" || !m || m.attempt !== job.attempt) return false;
  const total = MOCK_SECONDS[m.stage] * 1000 * mockSpeed();
  const frac = Math.min(1, (Date.now() - m.startedAt) / total);
  const steps = MOCK_STEPS[m.stage];
  const { mockResult } = await import("./mock");
  if (frac < 1) {
    const step = steps[Math.min(steps.length - 1, Math.floor(frac * steps.length))];
    if (step === job.step && Math.abs(job.progress - frac) < 0.05) return false;
    return applyCallback(job, { job_id: job.id, stage: m.stage, attempt: m.attempt, status: "running", progress: frac, step });
  }
  job.mock = undefined;
  const { result, files } = mockResult(job, m.stage);
  return applyCallback(job, { job_id: job.id, stage: m.stage, attempt: m.attempt, status: "done", step: "Done", result, files });
}
