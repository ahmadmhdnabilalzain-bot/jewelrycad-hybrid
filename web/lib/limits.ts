// Daily caps on everything that costs money: one client cannot run up the bill, and neither can all of them
// together. Counters are small records in the app's own storage, so no extra service is needed.
import "server-only";
import { createHmac } from "node:crypto";
import { raiseAlert } from "./alerts";
import { updateJson } from "./blobstore";
import { engineSecret, numberFromEnv } from "./config";
import { Refusal } from "./http";

const today = () => new Date().toISOString().slice(0, 10);

/**
 * The caller's address, hashed: we count visitors, we don't keep their addresses. The same on every day, because a
 * design keeps it and may be built days later; the counters carry the date. Vercel sets these headers itself.
 */
export function clientKey(req: Request): string {
  const h = req.headers;
  const ip = h.get("x-vercel-forwarded-for") ?? h.get("x-real-ip") ?? h.get("x-forwarded-for")?.split(",")[0].trim() ?? "unknown";
  return createHmac("sha256", engineSecret()).update(ip).digest("hex").slice(0, 24);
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

/**
 * One more engine run today for a job that has just claimed it. `build` is the expensive one: it has its own, lower
 * cap, and the visitor who started the design (`client`) may use only a share of it.
 */
export async function takeEngineRun(stage: "analyze" | "variations" | "build", client: string): Promise<void> {
  const build = stage === "build";
  if (build && !(await take(`builds-${client}`, numberFromEnv("MAX_BUILDS_PER_CLIENT_PER_DAY", 12))))
    throw new Refusal("You've reached today's limit. Everything you've entered is saved; please come back tomorrow.", 429);
  if (await take(build ? "all-builds" : "all-runs", build ? numberFromEnv("MAX_BUILDS_PER_DAY", 40) : numberFromEnv("MAX_RUNS_PER_DAY", 200))) return;
  await raiseAlert("daily_limit_reached", `${today()}-${build ? "builds" : "runs"}`);
  throw new Refusal("We're fully booked for today. Please try again tomorrow; everything you've entered is saved.", 503);
}
