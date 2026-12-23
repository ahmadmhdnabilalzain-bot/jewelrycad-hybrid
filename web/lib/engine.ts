// The bridge to the heavy engine. Two modes (ENGINE_MODE):
// - github: workflow_dispatch of .github/workflows/engine.yml. The repository is public, so the run is started with
//   nothing but an opaque run id; the engine then asks the app for its work with the shared secret
//   (contract: web/ENGINE_CONTRACT.md)
// - mock:   a built-in fake engine that advances with time (lib/mockEngine.ts), for dev and the tests
import "server-only";
import { randomUUID, timingSafeEqual } from "node:crypto";
import { githubHeaders } from "./alerts";
import { readJson, storage } from "./blobstore";
import { engineMode, engineSecret, numberFromEnv, repo } from "./config";
import { Refusal } from "./http";
import { takeEngineRun } from "./limits";
import { log, logError } from "./log";
import { createRecord, updateJob } from "./store";
import type { Job, Stage } from "./types";

export type EngineRun = { id: string; ref: string; stage: Stage; attempt: number };

const RUN_ID = /^[0-9a-f-]{36}$/;
const runPath = (id: string) => `runs/${id}.json`;
const INPUT_URL_SECONDS = 6 * 3600;

/** Requests from the engine carry the shared secret; everything else is refused. */
export function requireEngine(req: Request): void {
  const secret = Buffer.from(engineSecret());
  const given = Buffer.from(req.headers.get("authorization")?.replace(/^Bearer /, "") ?? "");
  if (!secret.length || given.length !== secret.length || !timingSafeEqual(given, secret)) throw new Refusal("unauthorized", 401);
}

export async function findRun(id: string): Promise<EngineRun> {
  const run = RUN_ID.test(id) ? await readJson<EngineRun>(runPath(id)) : null;
  if (!run) throw new Refusal("unknown run", 404);
  return run;
}

/** How often a stage is started again, by the customer or by the app, before a person takes the design. */
export const MAX_RETRIES = 3;

/** Statuses in which a run of this stage may still report. A stage being finalized waits for its later `done`. */
const WAITING: Record<Stage, Job["status"][]> = {
  analyze: ["analyzing", "finalizing"],
  variations: ["varying", "finalizing"],
  build: ["building", "finalizing"],
};
export const isCurrent = (job: Job, runId: string) => job.run?.id === runId && WAITING[job.stage].includes(job.status);

/** What a run works on: the answer to GET /api/engine/runs/<id>. Only ever sent to the engine. */
export async function workOrder(run: EngineRun, job: Job) {
  const c = job.choices;
  const signed = (name: string) => storage().signGet(job.files[name].path, INPUT_URL_SECONDS);
  const chosen = c?.variation_id ? job.variations?.find((v) => v.id === c.variation_id) : undefined;
  return {
    run_id: run.id,
    escalation: job.escalation,
    stage: run.stage,
    attempt: run.attempt,
    photo_url: await signed(job.photo),
    ...(await savedWork(job, run.stage)),
    ...otherRecords(job, run.stage),
    params: {
      stage: run.stage,
      attempt: run.attempt,
      piece_type: job.piece_type,
      size: job.size,
      karat: c?.karat ?? "18k",
      gold_colour: c?.gold_colour ?? null,
      weight_version: c?.weight_version ?? "recommended",
      stone_type: c?.stone_type ?? null,
      spec: job.analysis?.spec ?? null,
      variation: chosen
        ? { id: chosen.id, title: chosen.title, description: chosen.description ?? null, spec: chosen.spec ?? null, image_url: await signed(chosen.image) }
        : null,
      stone_types: job.analysis?.stone_options.map((o) => o.stone_type) ?? [],
      changes: requestedChanges(job),
      max_seconds: numberFromEnv("ENGINE_MAX_SECONDS", 2700),
    },
  };
}

/** What the customer asked for: the open request in full, and of the earlier ones what was made, to be made again. */
const requestedChanges = (job: Job) =>
  job.change_requests.flatMap((r, i) => {
    const id = `c${i + 1}`;
    if (!r.outcomes) return [{ id, text: r.text, latest: true }];
    return r.outcomes.filter((o) => o.applied).map((o) => ({ id, text: o.text, latest: false }));
  });

/** What earlier runs of this stage left: for this run, so that it buys nothing twice, or for a person who finishes it. */
async function savedWork(job: Job, stage: Stage) {
  const saved = job.saved_work?.[stage];
  if (!saved) return {};
  return {
    saved_from: { run_id: saved.run_id, attempt: saved.attempt },
    saved_files: await Promise.all(
      saved.files.map(async ({ name, path, size, sha256 }) => ({ name, size, sha256, url: await storage().signGet(path, INPUT_URL_SECONDS) })),
    ),
    records: saved.records,
  };
}

/** What the design's other stages paid for, to read only: a limit on spending counts the whole design. */
function otherRecords(job: Job, stage: Stage) {
  const others = Object.entries(job.saved_work ?? {}).filter(([s, w]) => s !== stage && w.records && Object.keys(w.records).length);
  return others.length ? { other_records: Object.fromEntries(others.map(([s, w]) => [s, w.records])) } : {};
}

const RUNNING = { analyze: "analyzing", variations: "varying", build: "building" } as const;

/**
 * Start a stage. `prepare` checks that the job may move on (throwing a Refusal if not), records the customer's
 * choices and names the stage. The attempt is claimed in the same atomic write, so of two parallel requests one
 * starts the engine and the other is refused. Only then is the run counted and the engine called; when either says no,
 * the job goes back to where it was.
 */
export async function startStage(ref: string, prepare: (job: Job) => Stage): Promise<Job> {
  const id = randomUUID();
  let before!: Job;
  let stage!: Stage;
  const job = await updateJob(ref, (j) => {
    before = structuredClone(j);
    stage = prepare(j);
    Object.assign(j, { stage, status: RUNNING[stage], progress: 0, step: "Queued", attempt: j.attempt + 1, mock: engineMode() === "mock" || undefined });
    j.run = { id, started_at: Date.now() };
    j.error = j.attention = j.finalizing = j.escalation = undefined;
  });
  if (!job) throw new Refusal("We couldn't find this design.", 404);

  try {
    await takeEngineRun(stage, job.client);
    await createRecord(runPath(id), { id, ref, stage, attempt: job.attempt } satisfies EngineRun);
    if (engineMode() === "github") await dispatchWorkflow(id);
    log("stage_started", { job: ref, stage, attempt: job.attempt, run: id });
    return job;
  } catch (e) {
    logError("stage_not_started", e, { job: ref, stage, attempt: job.attempt, run: id });
    // Put the job back as it was, unless something newer happened. If GitHub did take the run after all, it finds
    // that it is no longer current and stops before it spends anything.
    await updateJob(ref, (j) => {
      if (j.run?.id !== id) return false;
      Object.assign(j, before, { attempt: j.attempt, payment: j.payment });
      for (const k of Object.keys(j) as (keyof Job)[]) if (!(k in before) && k !== "payment") delete j[k];
    });
    if (e instanceof Refusal) throw e;
    throw new Refusal("We couldn't start right now. Please try again in a minute.", 502);
  }
}

async function dispatchWorkflow(runId: string): Promise<void> {
  const workflow = process.env.ENGINE_WORKFLOW || "engine.yml";
  const res = await fetch(`https://api.github.com/repos/${repo()}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: githubHeaders(),
    body: JSON.stringify({ ref: process.env.ENGINE_REF || "main", inputs: { run_id: runId } }),
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) throw new Error(`workflow_dispatch: HTTP ${res.status} ${(await res.text()).slice(0, 300)}`);
}
