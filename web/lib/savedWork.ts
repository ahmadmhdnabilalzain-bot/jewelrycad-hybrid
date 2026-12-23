// What the engine leaves behind for the next run of the same stage: its work folder, and the records of the requests
// it paid for. A customer who starts a stage again, or asks for a change, is then never charged to us twice, and the
// engine's credit cap counts the whole design. It lives beside the order's own files (types.ts Job.saved_work), so no
// page, download or report can reach it; only GET /api/engine/runs/<id> hands it out.
import "server-only";
import { isCurrent, type EngineRun } from "./engine";
import { Refusal } from "./http";
import { updateJob } from "./store";
import type { Job, StoredFile } from "./types";

// A run may checkpoint its archive while it goes on, as work-1.zip, work-2.zip, …: a new name each time, so a machine lost
// between the upload and the report leaves the last reported one whole. Kept, and handed out, as work.zip.
const workName = (name: string) => (/^work(-\d+)?\.zip$/.test(name) ? "work.zip" : name === "engine.log" ? name : null);
const RECORD_PATH = /^[A-Za-z0-9][A-Za-z0-9._-]*(\/[A-Za-z0-9][A-Za-z0-9._-]*){0,5}$/;
const MAX_RECORDS = 200;
const MAX_RECORDS_CHARS = 500_000;

const saved = (job: Job, run: EngineRun) => ((job.saved_work ??= {})[run.stage] ??= { run_id: run.id, attempt: run.attempt, files: [] });

/** Put a report's work files away → the files that are left, which are the order's. */
export function setAside(job: Job, run: EngineRun, files: StoredFile[]): StoredFile[] {
  const work = files.flatMap((f) => {
    const name = workName(f.name);
    return name ? [{ ...f, name }] : [];
  });
  if (work.length) {
    const s = saved(job, run);
    const kept = s.files.filter((f) => !work.some((w) => w.name === f.name)); // a run without an archive leaves the last one
    Object.assign(s, { run_id: run.id, attempt: run.attempt, files: [...kept, ...work] });
  }
  return files.filter((f) => !workName(f.name));
}

export function parseRecords(value: unknown): Record<string, string> {
  const entries = value && typeof value === "object" && !Array.isArray(value) ? Object.entries(value) : null;
  if (!entries || entries.length > MAX_RECORDS) throw new Refusal(`records: at most ${MAX_RECORDS} texts by path`, 422);
  if (entries.some(([path, text]) => !RECORD_PATH.test(path) || typeof text !== "string")) throw new Refusal("records: plain relative paths and texts", 422);
  if (entries.reduce((n, [path, text]) => n + path.length + text.length, 0) > MAX_RECORDS_CHARS) throw new Refusal("records: too large", 422);
  return Object.fromEntries(entries) as Record<string, string>;
}

/**
 * Take in the paid records of a run, all of them each time. The engine sends a paid request only after this has
 * answered, so a run that is killed at any moment has told us about it, and a run nobody waits for any more is refused
 * in the same write that would have booked it.
 */
export async function bookRecords(run: EngineRun, records: Record<string, string>): Promise<void> {
  await updateJob(run.ref, (job) => {
    if (!isCurrent(job, run.id)) throw new Refusal("not the current run", 409);
    Object.assign(saved(job, run), { run_id: run.id, attempt: run.attempt, records });
    job.run!.heard_at = Date.now();
  });
}
