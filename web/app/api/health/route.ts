import { engineMode } from "@/lib/engine";
import { paymentsMode } from "@/lib/payments";
import { usingBlob } from "@/lib/store";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ ok: true, engine: engineMode(), payments: paymentsMode(), storage: usingBlob() ? "blob" : "local" });
}
