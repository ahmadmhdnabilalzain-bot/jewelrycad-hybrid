import { recover } from "@/lib/engineReports";
import { route } from "@/lib/http";
import { getJob, toPublic } from "@/lib/jobs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export const GET = route<{ id: string }>("jobs.get", async (_req, { id }) =>
  Response.json(toPublic(await recover(await getJob(id))), { headers: { "Cache-Control": "no-store" } }),
);
