import type { PublicJob } from "@/lib/types";

/** Talk to our API. The error message is always a sentence the customer can read. */
export async function send<T = PublicJob>(url: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  const res = await fetch(url, {
    method: "POST",
    headers: form ? undefined : { "Content-Type": "application/json" },
    body: form ? body : JSON.stringify(body ?? {}),
  }).catch(() => {
    throw new Error("We can't reach the studio right now. Please check your connection and try again.");
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "We hit a snag on our side. Please try again in a minute.");
  return data as T;
}

/** `v`: every build uses the same file names, and the browser keeps a picture for some minutes. */
export const fileUrl = (job: PublicJob, name: string) => `/api/jobs/${job.id}/files/${encodeURIComponent(name)}?v=${job.attempt}`;
/** The small version of a render when there is one: full renders are several MB each. */
export const previewUrl = (job: PublicJob, name: string) => fileUrl(job, job.build?.previews?.[name] ?? name);

const MAX_SIDE = 2048;
const SMALL_ENOUGH = 1.5 * 1024 * 1024;

/** Shrink big phone photos in the browser so uploads stay small and fast. */
export async function prepareImage(file: File): Promise<File> {
  if (file.size < SMALL_ENOUGH && ["image/jpeg", "image/png", "image/webp"].includes(file.type)) return file;
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "#fff"; // JPEG has no transparency: a cut-out would land on black
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(bmp, 0, 0, canvas.width, canvas.height);
    const out = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.9));
    return out ? new File([out], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch {
    return file; // a photo this browser cannot draw: the server says which types we take
  }
}
