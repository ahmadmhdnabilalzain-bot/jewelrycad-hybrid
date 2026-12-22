import { useEffect, useState } from "react";
import { FILE_INFO } from "@/lib/copy";
import { previewUrl, send } from "../client";
import { ChangeForm } from "./ChangeForm";
import { Support } from "./Support";
import { useAction, type StepProps } from "./useAction";

const query = (name: string) => (typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get(name));

export function Pay({ job, onJob }: StepProps) {
  const [returned, setReturned] = useState(() => query("session_id"));
  if (returned) return <Confirming job={job} onJob={onJob} sessionId={returned} onGiveUp={() => setReturned(null)} />;
  return <PayForm job={job} onJob={onJob} />;
}

const ASK_EVERY_MS = 3000;
const ASK_TIMES = 20;

/** Back from the payment page. We keep asking until Stripe confirms, and never show the Pay button meanwhile. */
function Confirming({ job, onJob, sessionId, onGiveUp }: StepProps & { sessionId: string; onGiveUp: () => void }) {
  const [asked, setAsked] = useState(0);
  const slow = asked >= ASK_TIMES;
  useEffect(() => {
    if (slow) return;
    const t = setTimeout(async () => {
      try {
        onJob(await send(`/api/jobs/${job.id}/confirm`, { session_id: sessionId }));
        window.history.replaceState(null, "", `/design/${job.id}`);
      } catch {
        setAsked((n) => n + 1); // not confirmed yet, or a connection that dropped: ask again
      }
    }, asked === 0 ? 0 : ASK_EVERY_MS);
    return () => clearTimeout(t);
  }, [asked, slow, job.id, sessionId, onJob]);
  return (
    <section className="card progress-wrap" aria-live="polite" data-testid="confirming">
      <h2>Confirming your payment</h2>
      {slow ? (
        <>
          <p className="lead">This is taking longer than usual. If you paid, your files appear at this link as soon as the bank confirms; you don&apos;t need to pay again.</p>
          <div className="actions" style={{ justifyContent: "center" }}>
            <button className="btn btn-primary" onClick={() => setAsked(0)}>Check again</button>
            <button className="btn btn-ghost" onClick={onGiveUp}>I didn&apos;t pay yet</button>
          </div>
          <Support job={job} />
        </>
      ) : (
        <>
          <p className="lead">One moment, your files are next.</p>
          <div className="spinner-ring" aria-hidden="true" />
        </>
      )}
    </section>
  );
}

function PayForm({ job, onJob }: StepProps) {
  const [changing, setChanging] = useState(false);
  const { busy, error, run } = useAction(onJob);
  const price = `$${(job.price_cents / 100).toFixed(0)}`;
  async function pay() {
    const data = await run<{ url?: string; mock?: boolean; paid?: boolean }>(`/api/jobs/${job.id}/checkout`);
    if (data?.url) window.location.href = data.url;
    else if (data?.mock || data?.paid) await run(`/api/jobs/${job.id}/confirm`, { mock: data.mock });
  }
  return (
    <section className="card">
      <h2>Get your factory files</h2>
      <p className="lead">One payment, everything a gold factory needs to make this piece.</p>
      <div className="row" style={{ justifyContent: "space-between" }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={previewUrl(job, job.build!.renders[0])} alt="Your design" style={{ width: 120, borderRadius: 10, border: "1px solid var(--line)" }} />
        <div className="price" aria-label="Price">{price}</div>
      </div>
      <ul className="pros" style={{ fontSize: 15 }}>
        {Object.values(FILE_INFO).map((f) => <li key={f.title}>{f.title}: {f.sub}</li>)}
      </ul>
      {query("cancelled") && <div className="notice" style={{ marginTop: 12 }}>You haven&apos;t paid yet. You can continue whenever you&apos;re ready.</div>}
      {job.payments === "mock" && <div className="notice" style={{ marginTop: 12 }}>Test mode: no real payment is taken.</div>}
      {job.payments === "off" && <div className="notice" style={{ marginTop: 12 }}>Payments open soon. Your design is saved at this link.</div>}
      {error && <div className="error" role="alert">{error}</div>}
      {changing ? (
        <ChangeForm job={job} onJob={onJob} onCancel={() => setChanging(false)} />
      ) : (
        <div className="actions">
          <button className="btn btn-gold btn-block" disabled={busy || job.payments === "off"} onClick={pay}>
            {busy ? "Opening checkout…" : `Pay ${price} and download`}
          </button>
          <button className="btn btn-ghost btn-block" disabled={busy} onClick={() => setChanging(true)}>Change something first</button>
        </div>
      )}
      <p className="hint" style={{ textAlign: "center" }}>Secure card payment by Stripe.</p>
      <Support job={job} />
    </section>
  );
}
