import { storage, verifyLocalUrl } from "@/lib/blobstore";
import { typeFor } from "@/lib/engineReports";
import { Refusal, route } from "@/lib/http";

export const runtime = "nodejs";

/** Dev and tests only: serves the signed URLs of the local store, as Vercel Blob does for the real one. */
export const GET = route("storage.get", async (req) => {
  const url = new URL(req.url);
  const path = verifyLocalUrl(url, "get");
  if (!path) throw new Refusal("not allowed", 403);
  const body = await storage().read(path);
  if (!body) throw new Refusal("not found", 404);
  const headers: Record<string, string> = {
    "Content-Type": typeFor(path),
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
  };
  if (url.searchParams.has("download")) headers["Content-Disposition"] = `attachment; filename="${path.split("/").pop()}"`;
  return new Response(body, { headers });
});

export const PUT = route("storage.put", async (req) => {
  const path = verifyLocalUrl(new URL(req.url), "put");
  if (!path) throw new Refusal("not allowed", 403);
  await storage().write(path, Buffer.from(await req.arrayBuffer()), typeFor(path));
  return Response.json({ ok: true });
});
