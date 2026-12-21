// Which outside services this deployment uses. Every "is it safe to run like this?" question is answered here.
import "server-only";
import { randomUUID } from "node:crypto";

export const engineMode = (): "github" | "mock" => {
  const m = process.env.ENGINE_MODE;
  if (m === "github" || m === "mock") return m;
  return process.env.GITHUB_TOKEN ? "github" : "mock";
};

/** Public base URL of the app: Stripe returns here, the local store's signed URLs and the emails point here. */
export function baseUrl(): string {
  const url =
    process.env.PUBLIC_APP_URL ||
    (process.env.VERCEL_PROJECT_PRODUCTION_URL && `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`) ||
    `http://localhost:${process.env.PORT || 3000}`;
  return url.replace(/\/$/, "");
}

/**
 * The secret shared with the engine. Without one the app never falls back to a value someone could know: the mock
 * engine gets a random secret per process (it only signs local file URLs), the real engine gets none.
 */
export function engineSecret(): string {
  if (process.env.ENGINE_CALLBACK_SECRET) return process.env.ENGINE_CALLBACK_SECRET;
  if (engineMode() !== "mock") return "";
  return ((globalThis as { __devSecret?: string }).__devSecret ??= randomUUID());
}

export const repo = () => process.env.GITHUB_REPO || "ahmadmhdnabilalzain-bot/jewelrycad-hybrid";

export const numberFromEnv = (name: string, fallback: number): number => {
  const n = Number(process.env[name]);
  return process.env[name] && Number.isFinite(n) && n >= 0 ? n : fallback;
};
