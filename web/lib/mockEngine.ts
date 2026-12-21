// The built-in fake engine: plays a run over time and reports through the same door as the real one.
import "server-only";
import { numberFromEnv } from "./config";
import { receiveReport } from "./engineReports";
import { mockResult } from "./mock";
import { saveFile } from "./store";
import type { Job, Stage } from "./types";

const STEPS: Record<Stage, string[]> = {
  analyze: ["Looking at your photo", "Recognising the piece and its stones", "Estimating gold weight"],
  variations: ["Keeping the core idea", "Drawing new versions"],
  build: [
    "Turning the photo into 3D",
    "Building the exact size",
    "Adding stone holders",
    "Making it castable and lighter",
    "Photographing it in the studio",
    "Preparing the factory files",
  ],
};
const SECONDS: Record<Stage, number> = { analyze: 6, variations: 6, build: 14 };

/** Bring a mock job up to the present. Returns true when it reported something. */
export async function advanceMock(job: Job): Promise<boolean> {
  if (!job.mock || !job.run) return false;
  const total = SECONDS[job.stage] * 1000 * Math.max(0.05, numberFromEnv("MOCK_SPEED", 1));
  const done = Math.min(1, (Date.now() - job.run.started_at) / total);
  if (done < 1) {
    const steps = STEPS[job.stage];
    const step = steps[Math.floor(done * steps.length)];
    if (step === job.step && Math.abs(job.progress - done) < 0.05) return false;
    await receiveReport(job.run.id, { status: "running", progress: done, step });
    return true;
  }
  const { result, files } = mockResult(job);
  const run = job.run.id;
  const saved = await Promise.all(files.map((f) => saveFile(job.ref, run, f.name, f.data, f.contentType)));
  await receiveReport(run, { status: "done", result, files: saved.map(({ name, size, sha256 }) => ({ name, size, sha256 })) });
  return true;
}
