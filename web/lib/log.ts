// One JSON line per event, so an order can be followed through the logs by its job id. The job id is the
// internal one; the customer's link key, signed URLs and free text never go into a log line.
import "server-only";

type Fields = Record<string, string | number | boolean | null | undefined>;

export function log(event: string, fields: Fields = {}): void {
  console.log(JSON.stringify({ level: "info", event, ...fields }));
}

export function logError(event: string, error: unknown, fields: Fields = {}): void {
  const e = error instanceof Error ? error : new Error(String(error));
  console.error(JSON.stringify({ level: "error", event, ...fields, error: `${e.name}: ${e.message}`.slice(0, 500) }));
}
