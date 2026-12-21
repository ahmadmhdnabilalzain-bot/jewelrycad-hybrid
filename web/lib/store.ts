// Jobs and their files. Every change to a job goes through updateJob(): read, change, write only if nobody else
// wrote in between, otherwise do it again on the new version. There is no way to save a whole job blindly.
import "server-only";
import { createHash } from "node:crypto";
import { ConflictError, readJson, storage, updateJson } from "./blobstore";
import type { Job, StoredFile } from "./types";

const ID_RE = /^[a-f0-9-]{36}$/;

/**
 * The internal name of a job, used for storage paths, logs, Stripe and the engine. The customer's link key cannot
 * be worked out from it, so a storage URL or a log line never opens an order.
 */
export const refOf = (id: string) => createHash("sha256").update(`job:${id}`).digest("hex").slice(0, 32);

const jobPath = (ref: string) => `jobs/${ref}/job.json`;

export const loadJob = (id: string): Promise<Job | null> => (ID_RE.test(id) ? loadByRef(refOf(id)) : Promise.resolve(null));
export const loadByRef = (ref: string): Promise<Job | null> => readJson<Job>(jobPath(ref));

export async function createJob(job: Job): Promise<void> {
  await storage().write(jobPath(job.ref), JSON.stringify(job), "application/json", null);
}

export async function deleteJob(job: Job): Promise<void> {
  await storage().remove(`jobs/${job.ref}/`);
}

/** What no change may do, whatever the caller intended: undo a payment or go back to an older attempt. */
function assertForward(before: Job, after: Job): void {
  if (before.payment?.paid_at && !after.payment?.paid_at) throw new Error("a paid job cannot become unpaid");
  if (before.status === "paid" && after.status !== "paid") throw new Error("a paid job cannot be reopened");
  if (after.attempt < before.attempt) throw new Error("an older attempt cannot replace a newer one");
}

/**
 * Change a job atomically. `change` edits the job it is given and may run more than once, so it must not have
 * effects outside it; it returns false to leave the job as it is, or throws to stop. Returns the job as stored.
 */
export async function updateJob(ref: string, change: (job: Job) => boolean | void): Promise<Job | null> {
  return updateJson<Job>(jobPath(ref), (now) => {
    if (!now) return undefined;
    const next = structuredClone(now);
    if (change(next) === false) return undefined;
    assertForward(now, next);
    next.updatedAt = Date.now();
    return next;
  });
}

/** Where a file of one engine run (or the customer's upload) lives: runs never overwrite each other's files. */
export const filePath = (ref: string, run: string, name: string) => `jobs/${ref}/files/${run}/${name}`;

export async function saveFile(ref: string, run: string, name: string, data: Buffer, contentType: string): Promise<StoredFile> {
  const path = filePath(ref, run, name);
  await storage().write(path, data, contentType);
  return { name, path, contentType, size: data.byteLength, sha256: createHash("sha256").update(data).digest("hex") };
}

/** Write a small record once. False when it was already there. */
export async function createRecord(path: string, value: unknown): Promise<boolean> {
  try {
    await storage().write(path, JSON.stringify(value), "application/json", null);
    return true;
  } catch (e) {
    if (e instanceof ConflictError) return false;
    throw e;
  }
}
