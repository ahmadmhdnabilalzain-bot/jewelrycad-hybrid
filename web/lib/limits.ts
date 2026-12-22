// Daily caps on everything that costs money: one client cannot run up the bill, and neither can all of them
// together. Counters are small records in the app's own storage, so no extra service is needed.
import "server-only";
import { createHmac } from "node:crypto";
import { raiseAlert } from "./alerts";
import { updateJson } from "./blobstore";
import { engineSecret, numberFromEnv } from "./config";
import { Refusal } from "./http";

const today = () => new Date().toISOString().slice(0, 10);

/** The caller's address, hashed: we count visitors, we don't keep their addresses. Vercel sets these headers itself. */
function clientKey(req: Request): string {
  const h = req.headers;
  const ip = h.get("x-vercel-forwarded-for") ?? h.get("x-real-ip") ?? h.get("x-forwarded-for")?.split(",")[0].trim() ?? "unknown";
  return createHmac("sha256", engineSecret()).update(`${today()}:${ip}`).digest("hex").slice(0, 24);
}

/** Count one use; false when the cap was already reached. */
async function take(counter: string, cap: number): Promise<boolean> {
  let taken = false;
  await updateJson<{ count: number }>(`limits/${today()}/${counter}.json`, (now) => {
    const count = now?.count ?? 0;
    taken = count < cap;
    return taken ? { count: count + 1 } : undefined;
  });
  return taken;
}

/** One more design or report from this visitor today. */
export async function takeClientTurn(req: Request, what: "designs" | "reports"): Promise<void> {
  const cap = numberFromEnv(what === "designs" ? "MAX_DESIGNS_PER_CLIENT_PER_DAY" : "MAX_REPORTS_PER_CLIENT_PER_DAY", 10);
  if (!(await take(`${what}-${clientKey(req)}`, cap)))
    throw new Refusal("You've reached today's limit. Your designs are saved at their links; please come back tomorrow.", 429);
}

/** One more engine run today, over all customers. `build` is the expensive one and has its own, lower cap. */
export async function takeEngineRun(stage: "analyze" | "variations" | "build"): Promise<void> {
  const cap = stage === "build" ? numberFromEnv("MAX_BUILDS_PER_DAY", 40) : numberFromEnv("MAX_RUNS_PER_DAY", 200);
  if (await take(stage === "build" ? "all-builds" : "all-runs", cap)) return;
  await raiseAlert("daily_limit_reached", `${today()}-${stage === "build" ? "builds" : "runs"}`);
  throw new Refusal("We're fully booked for today. Please try again tomorrow; everything you've entered is saved.", 503);
}
