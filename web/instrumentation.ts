// Said once at start, loudly, and never stopping the start: what keeps this deployment from serving customers well.
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { health } = await import("./lib/health");
  const { logError } = await import("./lib/log");
  for (const problem of health().problems) logError("config_problem", problem);
}
