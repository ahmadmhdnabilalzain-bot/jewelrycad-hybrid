import { useState } from "react";
import type { PublicJob } from "@/lib/types";
import { send } from "../client";

export type StepProps = { job: PublicJob; onJob: (j: PublicJob) => void };

/** Run one customer action: busy while it runs, its message when it is refused, the new job when it worked. */
export function useAction(onJob: (j: PublicJob) => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async <T = PublicJob>(url: string, body?: unknown): Promise<T | undefined> => {
    setBusy(true);
    setError(null);
    try {
      const data = await send<T>(url, body);
      if (data && typeof data === "object" && "status" in data && "id" in data) onJob(data as unknown as PublicJob);
      return data;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, run };
}
