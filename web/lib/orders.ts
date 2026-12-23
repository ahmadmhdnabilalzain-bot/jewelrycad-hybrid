// What the customer can do with a design, step by step. Each action checks where the job is and changes it in one go.
import "server-only";
import { randomUUID } from "node:crypto";
import { startStage } from "./engine";
import { Refusal } from "./http";
import { closeCheckout } from "./payments";
import { isStale } from "./jobs";
import { canEmail, parseEmail, sendMail } from "./mail";
import { parseSize, sizeKind, sizeWanted } from "./sizes";
import { IMAGE_TYPES } from "./images";
import { createJob, deleteJob, refOf, saveFile, updateJob } from "./store";
import {
  GOLD_COLOURS, KARATS, PIECE_TYPES, WEIGHT_VERSIONS,
  type Analysis, type GoldColour, type Job, type Karat, type MainSize, type PieceType, type WeightVersion,
} from "./types";

export const MAX_CHANGE_ROUNDS = 5;
export const MAX_RETRIES = 3;

export type Photo = { name: string; type: string; data: Buffer };

const MAX_PHOTO_BYTES = 4 * 1024 * 1024; // the browser shrinks photos to ≤ 2048 px before upload

/** The photo of an upload form, checked. `name` is without its extension. */
export async function photoIn(form: FormData, name: string): Promise<Photo> {
  const photo = form.get("photo");
  if (!(photo instanceof File) || photo.size === 0) throw new Refusal("Please choose a photo.", 400);
  const ext = IMAGE_TYPES[photo.type];
  if (!ext) throw new Refusal("Please use a JPG, PNG or WebP photo.", 400);
  if (photo.size > MAX_PHOTO_BYTES) throw new Refusal("That photo is too large. Please use one under 4 MB.", 413);
  return { name: `${name}.${ext}`, type: photo.type, data: Buffer.from(await photo.arrayBuffer()) };
}

export async function startDesign(client: string, photo: Photo, piece: PieceType, size: MainSize): Promise<Job> {
  const id = randomUUID();
  const ref = refOf(id);
  const now = Date.now();
  const job: Job = {
    id,
    ref,
    client,
    createdAt: now,
    updatedAt: now,
    status: "analyzing",
    piece_type: piece,
    size,
    photo: photo.name,
    attempt: 0,
    retries: 0,
    stage: "analyze",
    progress: 0,
    step: "Queued",
    change_requests: [],
    files: { [photo.name]: await saveFile(ref, "upload", photo.name, photo.data, photo.type) },
  };
  await createJob(job);
  try {
    return await startStage(ref, () => "analyze");
  } catch (e) {
    await deleteJob(job); // the customer has no link to it yet
    throw e;
  }
}

function oneOf<T extends string>(value: unknown, allowed: readonly T[], message: string): T {
  if (!allowed.includes(value as T)) throw new Refusal(message, 400);
  return value as T;
}

/** The customer's choices after the reading: start the build, or the variations first. */
export function choose(job: Job, body: Record<string, unknown>): Promise<Job> {
  return startStage(job.ref, (j) => {
    if (j.status !== "choose" || !j.analysis) throw new Refusal("These choices can't be changed right now.");
    const karat = oneOf<Karat>(body.karat, KARATS, "Please choose the gold karat.");
    const weight_version = oneOf<WeightVersion>(body.weight_version ?? "recommended", WEIGHT_VERSIONS, "Please choose a weight version.");
    const gold_colour = body.gold_colour ? oneOf<GoldColour>(body.gold_colour, GOLD_COLOURS, "Please choose the gold colour.") : null;
    const stones = j.analysis.stone_options;
    if (stones.length && !stones.some((o) => o.stone_type === body.stone_type)) throw new Refusal("Please choose a stone type.", 400);
    // the size is asked here when the photo shows another piece than the customer named, or they named none
    const piece = j.analysis.piece_type;
    if (sizeWanted(j, piece)) {
      const size = parseSize(piece, body.size);
      if ("error" in size) throw new Refusal(size.error, 400);
      j.size = size;
    } else if (sizeKind(piece) === "none") j.size = { kind: "none" };
    j.piece_type = piece; // what they saw and ordered
    // an address given before stays when the field is left empty on a second round of choices
    const email = canEmail() ? parseEmail(body.email) : undefined;
    if (email === null) throw new Refusal("That email address doesn't look right.", 400);
    j.email = email ?? j.email;
    j.choices = {
      karat, weight_version, gold_colour, stone_type: stones.length ? String(body.stone_type) : null,
      variations: Boolean(body.variations), variation_id: null,
    };
    return j.choices.variations ? "variations" : "build";
  });
}

/** "That's not what it is": read the photo again, this time told what the piece is. */
export function correctPiece(job: Job, piece: unknown): Promise<Job> {
  const known = PIECE_TYPES.filter((p): p is Analysis["piece_type"] => p !== "auto");
  return startStage(job.ref, (j) => {
    if (j.status !== "choose") throw new Refusal("This can't be changed right now.");
    const right = oneOf(piece, known, "Please choose what kind of piece it is.");
    if (right === j.analysis?.piece_type) throw new Refusal("That is what we have already.", 400);
    countRetry(j);
    j.piece_type = right;
    j.size = { kind: "none" }; // it was the size of something else
    j.analysis = undefined;
    return "analyze";
  });
}

export function pickVariation(job: Job, variationId: unknown): Promise<Job> {
  return startStage(job.ref, (j) => {
    if (j.status !== "pick_variation" || !j.choices) throw new Refusal("Variations can't be picked right now.");
    const id = variationId ?? null;
    if (id !== null && !j.variations?.some((v) => v.id === id)) throw new Refusal("Please pick one of the versions.", 400);
    j.choices.variation_id = id as string | null;
    return "build";
  });
}

export async function approve(job: Job): Promise<Job> {
  const saved = await updateJob(job.ref, (j) => {
    if (j.status !== "review") throw new Refusal("This design isn't waiting for your review.");
    j.status = j.payment?.paid_at ? "paid" : "approved";
  });
  if (saved?.status === "paid") await sendMail("paid", saved); // paid while it was being changed
  return saved ?? job;
}

/** Ask for changes, from the review or after approving, as long as nothing was paid. */
export async function requestChanges(job: Job, text: string): Promise<Job> {
  if (text.length < 3) throw new Refusal("Please tell us what to change.", 400);
  if (job.status === "approved") await closeCheckout(job);
  return startStage(job.ref, (j) => {
    if (j.status !== "review" && j.status !== "approved") throw new Refusal("This design isn't waiting for your review.");
    // a payment page opened since we closed the last one
    if (j.payment?.paid_at || (j.payment?.sessions.length ?? 0) !== (job.payment?.sessions.length ?? 0))
      throw new Refusal("This design has just changed. Please reload the page.");
    if (j.change_requests.length >= MAX_CHANGE_ROUNDS)
      throw new Refusal(`You've used all ${MAX_CHANGE_ROUNDS} change rounds for this design. You can start a new design.`, 429);
    j.change_requests.push({ at: Date.now(), text: text.slice(0, 1000) });
    j.previous_build = j.build;
    j.build = undefined;
    return "build";
  });
}

function countRetry(j: Job): void {
  if (j.retries >= MAX_RETRIES) throw new Refusal("We've tried this photo a few times now. Please start again with another photo.", 429);
  j.retries += 1;
}

/**
 * Run the last stage again: after a stop, after a photo request, or when it has gone silent. A build being finalized
 * stays with us (ledger #50) until it is a day past its expected time.
 */
export function retry(job: Job): Promise<Job> {
  return startStage(job.ref, (j) => {
    if (j.status !== "failed" && j.status !== "needs_attention" && !isStale(j))
      throw new Refusal(
        j.status === "finalizing" ? "Your design is being finalized."
          : j.status === "cannot_be_made" ? "We can't make this design. Please start with another photo."
          : "This design is still being worked on.");
    countRetry(j);
    return j.stage;
  });
}

/**
 * A clearer photo for the same design. The reading came from the old one, so the photo is read again; size, piece
 * and choices stay. It counts as one of the retries.
 */
export async function newPhoto(job: Job, form: FormData): Promise<Job> {
  const check = (j: Job) => {
    if (j.status !== "needs_attention") throw new Refusal("This design isn't waiting for a new photo.");
    if (j.retries >= MAX_RETRIES) throw new Refusal("We've tried a few photos now. Please start again with another piece.", 429);
  };
  check(job); // before anything is stored
  const photo = await photoIn(form, `photo_${randomUUID().slice(0, 8)}`);
  const stored = await saveFile(job.ref, "upload", photo.name, photo.data, photo.type);
  return startStage(job.ref, (j) => {
    check(j);
    j.retries += 1;
    j.photo = photo.name;
    j.files[photo.name] = stored;
    j.analysis = j.variations = j.build = j.previous_build = undefined;
    return "analyze";
  });
}
