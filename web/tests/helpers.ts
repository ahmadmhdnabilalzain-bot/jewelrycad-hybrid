import type { APIRequestContext } from "@playwright/test";

// a tiny valid PNG (8×8, gold) so the tests need no fixture files
export const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEUlEQVR4nGO4tioAK2IYWhIAdOt0AY3UCwYAAAAASUVORK5CYII=",
  "base64",
);

export async function createJob(request: APIRequestContext, piece = "ring", size: unknown = { kind: "ring", system: "US", value: "7" }, headers: Record<string, string> = {}) {
  const res = await request.post("/api/jobs", {
    headers,
    multipart: {
      photo: { name: "ring.png", mimeType: "image/png", buffer: PNG },
      piece_type: piece,
      size: JSON.stringify(size),
    },
  });
  return res;
}

export async function waitForStatus(request: APIRequestContext, id: string, status: string, timeoutMs = 30_000) {
  const end = Date.now() + timeoutMs;
  for (;;) {
    const job = await (await request.get(`/api/jobs/${id}`)).json();
    if (job.status === status) return job;
    if (Date.now() > end) throw new Error(`job ${id} stuck in ${job.status}, wanted ${status}`);
    await new Promise((r) => setTimeout(r, 400));
  }
}
