// Private object storage: Vercel Blob when BLOB_READ_WRITE_TOKEN is set, otherwise a local folder (web/.data) for
// dev and the tests. Both give the same guarantees: conditional writes by ETag, and time-limited signed URLs so
// large files never pass through a serverless function (4.5 MB request limit, 60 s).
import "server-only";
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";
import { promises as fs } from "node:fs";
import path from "node:path";
import {
  BlobError, BlobNotFoundError, BlobPreconditionFailedError, del, get, head, issueSignedToken, list, presignUrl, put,
} from "@vercel/blob";
import { baseUrl, engineSecret } from "./config";

export type ObjectInfo = { size: number; etag: string };
export type UploadTarget = { url: string; headers: Record<string, string>; multipart_url?: string };

/** Someone else changed (or created) the object since it was read. */
export class ConflictError extends Error {}

interface Backend {
  /** `ifMatch`: the ETag that must still be current. `null`: the object must not exist yet. */
  write(p: string, data: Buffer | string, contentType: string, ifMatch?: string | null): Promise<void>;
  read(p: string): Promise<ReadableStream<Uint8Array> | null>;
  stat(p: string): Promise<ObjectInfo | null>;
  remove(prefix: string): Promise<void>;
  signGet(p: string, ttlSec: number, download?: boolean): Promise<string>;
  signPut(p: string, ttlSec: number, maxBytes: number): Promise<UploadTarget>;
}

// ---- Vercel Blob ------------------------------------------------------------------------------------

const blob: Backend = {
  async write(p, data, contentType, ifMatch) {
    try {
      await put(p, data, {
        access: "private",
        addRandomSuffix: false,
        contentType,
        cacheControlMaxAge: 60,
        ...(ifMatch ? { ifMatch } : { allowOverwrite: ifMatch !== null }),
      });
    } catch (e) {
      if (e instanceof BlobPreconditionFailedError) throw new ConflictError(p);
      // the SDK has no error class for "already exists": a create that was refused is a conflict only if it exists
      if (ifMatch === null && e instanceof BlobError && (await blob.stat(p))) throw new ConflictError(p);
      throw e;
    }
  },
  async read(p) {
    // useCache false: the CDN copy may be 60 s old
    const r = await get(p, { access: "private", useCache: false });
    return r?.stream ?? null;
  },
  async stat(p) {
    try {
      const h = await head(p);
      return { size: h.size, etag: h.etag };
    } catch (e) {
      if (e instanceof BlobNotFoundError) return null;
      throw e;
    }
  },
  async remove(prefix) {
    let cursor: string | undefined;
    do {
      const page = await list({ prefix, cursor });
      if (page.blobs.length) await del(page.blobs.map((b) => b.url));
      cursor = page.hasMore ? page.cursor : undefined;
    } while (cursor);
  },
  async signGet(p, ttlSec, download) {
    const validUntil = Date.now() + ttlSec * 1000;
    const token = await issueSignedToken({ pathname: p, operations: ["get"], validUntil });
    const { presignedUrl } = await presignUrl(token, { operation: "get", pathname: p, access: "private", validUntil });
    // like getDownloadUrl(): "download" is not one of the signed parameters
    return download ? `${presignedUrl}&download=1` : presignedUrl;
  },
  async signPut(p, ttlSec, maxBytes) {
    const validUntil = Date.now() + ttlSec * 1000;
    const limits = { validUntil, maximumSizeInBytes: maxBytes };
    const token = await issueSignedToken({ pathname: p, operations: ["put"], ...limits });
    const { presignedUrl } = await presignUrl(token, {
      operation: "put", pathname: p, access: "private", addRandomSuffix: false, allowOverwrite: true, ...limits,
    });
    // One "put" signature covers the single PUT and the multipart POST, which lives at /mpu (SDK: buildPresignedPutUrl
    // and multipart/create). The API version header is the one this SDK version speaks.
    const multipart = new URL(presignedUrl);
    multipart.pathname = `${multipart.pathname.replace(/\/$/, "")}/mpu`;
    return {
      url: presignedUrl,
      multipart_url: multipart.toString(),
      headers: { "x-vercel-blob-access": "private", "x-api-version": "12" },
    };
  },
};

// ---- local folder -----------------------------------------------------------------------------------

const ROOT = path.join(process.cwd(), ".data");
const localFile = (p: string) => {
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT + path.sep)) throw new Error(`path outside the store: ${p}`);
  return f;
};

// Read-compare-write must be one step. The routes are separate bundles in one process, so the queue is global.
const queues = ((globalThis as { __localStoreQueues?: Map<string, Promise<unknown>> }).__localStoreQueues ??= new Map());
function serial<T>(key: string, run: () => Promise<T>): Promise<T> {
  const next = (queues.get(key) ?? Promise.resolve()).then(run, run);
  queues.set(key, next);
  return next.finally(() => queues.get(key) === next && queues.delete(key));
}

const localSecret = engineSecret;
const localSig = (op: string, p: string, exp: number) =>
  createHmac("sha256", localSecret()).update(`${op}:${p}:${exp}`).digest("hex");

function localUrl(op: "get" | "put", p: string, ttlSec: number): string {
  if (!localSecret()) throw new Error("ENGINE_CALLBACK_SECRET is not set");
  const exp = Math.floor(Date.now() / 1000) + ttlSec;
  return `${baseUrl()}/api/storage?${new URLSearchParams({ op, path: p, exp: String(exp), sig: localSig(op, p, exp) })}`;
}

/** Checks a URL made by the local store; the path it allows, or null. */
export function verifyLocalUrl(url: URL, op: "get" | "put"): string | null {
  const q = url.searchParams;
  const [p, exp, sig] = [q.get("path") ?? "", Number(q.get("exp")), Buffer.from(q.get("sig") ?? "")];
  if (usingBlob() || !localSecret() || q.get("op") !== op || !(exp > Date.now() / 1000)) return null;
  const want = Buffer.from(localSig(op, p, exp));
  return sig.length === want.length && timingSafeEqual(sig, want) ? p : null;
}

const local: Backend = {
  write(p, data, _contentType, ifMatch) {
    return serial(p, async () => {
      const f = localFile(p);
      const now = await local.stat(p);
      if (ifMatch === null ? now : ifMatch !== undefined && now?.etag !== ifMatch) throw new ConflictError(p);
      await fs.mkdir(path.dirname(f), { recursive: true });
      const tmp = `${f}.${randomUUID()}.tmp`;
      await fs.writeFile(tmp, data);
      await fs.rename(tmp, f);
    });
  },
  async read(p) {
    try {
      return new Blob([new Uint8Array(await fs.readFile(localFile(p)))]).stream();
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return null;
      throw e;
    }
  },
  async stat(p) {
    try {
      const s = await fs.stat(localFile(p), { bigint: true });
      return { size: Number(s.size), etag: `${s.ino}-${s.mtimeNs}` };
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return null;
      throw e;
    }
  },
  async remove(prefix) {
    await fs.rm(localFile(prefix), { recursive: true, force: true });
  },
  signGet: async (p, ttlSec, download) => localUrl("get", p, ttlSec) + (download ? "&download=1" : ""),
  signPut: async (p, ttlSec) => ({ url: localUrl("put", p, ttlSec), headers: {} }),
};

export const usingBlob = () => Boolean(process.env.BLOB_READ_WRITE_TOKEN);
export const storage = (): Backend => (usingBlob() ? blob : local);

/** A JSON record and the ETag it must still have to be replaced. */
export async function readJson<T>(p: string): Promise<T | null> {
  const body = await storage().read(p);
  return body ? ((await new Response(body).json()) as T) : null;
}

const MAX_TRIES = 12;

/**
 * Read, change and write one JSON record as a single step: the write only succeeds on the version that was read,
 * otherwise the change is applied again to the new version. `change` gets null when the record does not exist and
 * returns the new value, or undefined to leave it as it is.
 */
export async function updateJson<T extends object>(p: string, change: (now: T | null) => T | undefined | Promise<T | undefined>): Promise<T | null> {
  for (let i = 0; i < MAX_TRIES; i++) {
    if (i) await new Promise((r) => setTimeout(r, Math.random() * Math.min(800, 25 * 2 ** i)));
    // the ETag is read before the content: a write in between makes the content newer, never older, and the
    // conditional write then fails and starts over
    const info = await storage().stat(p);
    const now = info && (await readJson<T>(p));
    const next = await change(now);
    if (next === undefined) return now;
    const written = JSON.stringify({ ...next, rev: randomUUID() }); // `rev` makes every write recognisable, see below
    try {
      await storage().write(p, written, "application/json", info?.etag ?? null);
      return next;
    } catch (e) {
      if (!(e instanceof ConflictError)) throw e;
      // the client library repeats a write whose answer got lost; the repeat then conflicts with our own write
      const stored = await storage().read(p);
      if (stored && (await new Response(stored).text()) === written) return next;
    }
  }
  throw new Error(`${MAX_TRIES} conflicting writes in a row`);
}
