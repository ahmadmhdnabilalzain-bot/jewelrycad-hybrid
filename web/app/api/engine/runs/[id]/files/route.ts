import { storage } from "@/lib/blobstore";
import { findRun, isCurrent, requireEngine } from "@/lib/engine";
import { parseFiles } from "@/lib/engineReports";
import { readBody, Refusal, route } from "@/lib/http";
import { filePath, loadByRef } from "@/lib/store";

export const runtime = "nodejs";

const MAX_FILE_BYTES = 2 * 1024 ** 3;
const UPLOAD_SECONDS = 3600;

/** Permission to upload result files straight to private storage: one signed URL per file, for one hour. */
export const POST = route<{ id: string }>("engine.files", async (req, { id }) => {
  requireEngine(req);
  const run = await findRun(id);
  const files = parseFiles((await readBody(req)).files);
  if (files.some((f) => f.size > MAX_FILE_BYTES)) throw new Refusal("files: at most 2 GB each", 413);
  const job = await loadByRef(run.ref);
  if (!job || !isCurrent(job, id)) throw new Refusal("not the current run", 409);
  const uploads = await Promise.all(
    files.map(async (f) => ({ name: f.name, ...(await storage().signPut(filePath(run.ref, id, f.name), UPLOAD_SECONDS, Math.max(f.size, 1))) })),
  );
  return Response.json({ uploads });
});
