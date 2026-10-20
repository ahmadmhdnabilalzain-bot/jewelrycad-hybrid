// Storage for jobs and their files. Vercel Blob (private) when BLOB_READ_WRITE_TOKEN is set; otherwise a
// local folder (web/.data), which is what dev and the Playwright tests use.
import "server-only";
import { promises as fs } from "node:fs";
import path from "node:path";
import { del, get, list, put } from "@vercel/blob";
import type { Job } from "./types";

export type FileBody = { body: ReadableStream<Uint8Array>; contentType: string; size?: number };

interface Backend {
  write(p: string, data: Buffer | string, contentType: string): Promise<void>;
  read(p: string): Promise<FileBody | null>;
  remove(prefix: string): Promise<void>;
}

const ROOT = path.join(process.cwd(), ".data");

const local: Backend = {
  async write(p, data, contentType) {
    const f = path.join(ROOT, p);
    await fs.mkdir(path.dirname(f), { recursive: true });
    const tmp = `${f}.${process.pid}.${Date.now()}.tmp`;
    await fs.writeFile(tmp, data);
    await fs.rename(tmp, f);
    await fs.writeFile(`${f}.type`, contentType);
  },
  async read(p) {
    const f = path.join(ROOT, p);
    try {
      const buf = await fs.readFile(f);
      const contentType = await fs.readFile(`${f}.type`, "utf8").catch(() => "application/octet-stream");
      return { body: new Blob([new Uint8Array(buf)]).stream(), contentType, size: buf.length };
    } catch {
      return null;
    }
  },
  async remove(prefix) {
    await fs.rm(path.join(ROOT, prefix), { recursive: true, force: true });
  },
};

const blob: Backend = {
  async write(p, data, contentType) {
    await put(p, data, {
      access: "private",
      addRandomSuffix: false,
      allowOverwrite: true,
      contentType,
      cacheControlMaxAge: 60,
    });
  },
  async read(p) {
    const r = await get(p, { access: "private", useCache: false }).catch(() => null);
    if (!r || !r.stream) return null;
    return {
      body: r.stream,
      contentType: r.blob?.contentType ?? "application/octet-stream",
      size: r.blob?.size ?? undefined,
    };
  },
  async remove(prefix) {
    let cursor: string | undefined;
    do {
      const page = await list({ prefix, cursor });
      if (page.blobs.length) await del(page.blobs.map((b) => b.url));
      cursor = page.hasMore ? page.cursor : undefined;
    } while (cursor);
  },
};

export const usingBlob = () => Boolean(process.env.BLOB_READ_WRITE_TOKEN);
const backend = () => (usingBlob() ? blob : local);

const ID_RE = /^[a-f0-9-]{36}$/;
export const validId = (id: string) => ID_RE.test(id);
const jobPath = (id: string) => `jobs/${id}/job.json`;

export async function saveJob(job: Job): Promise<void> {
  job.updatedAt = Date.now();
  await backend().write(jobPath(job.id), JSON.stringify(job), "application/json");
}

export async function loadJob(id: string): Promise<Job | null> {
  if (!validId(id)) return null;
  const f = await backend().read(jobPath(id));
  if (!f) return null;
  try {
    return JSON.parse(await new Response(f.body).text()) as Job;
  } catch {
    return null;
  }
}

/** Store a job file under jobs/<id>/files/<name>; returns the internal path. */
export async function saveFile(job: Job, name: string, data: Buffer | string, contentType: string): Promise<string> {
  const p = `jobs/${job.id}/files/${name}`;
  await backend().write(p, data, contentType);
  job.files[name] = { name, path: p, contentType, size: typeof data === "string" ? data.length : data.byteLength };
  return p;
}

export async function readFile(job: Job, name: string): Promise<FileBody | null> {
  const f = job.files[name];
  if (!f) return null;
  const r = await backend().read(f.path);
  return r ? { ...r, contentType: f.contentType || r.contentType } : null;
}

export async function deleteJob(id: string): Promise<void> {
  if (validId(id)) await backend().remove(`jobs/${id}/`);
}
