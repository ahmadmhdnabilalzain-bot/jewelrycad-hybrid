import Link from "next/link";
import { FINALIZING_MESSAGE } from "@/lib/copy";
import { prepareImage } from "../client";
import { useAction, type StepProps } from "./useAction";

const TITLE = {
  analyze: ["Reading your photo", "This usually takes a minute or two."],
  variations: ["Designing new versions", "This takes a few minutes."],
  build: ["Making your design", "We build it in 3D at your size, check it for casting and photograph it. This often takes up to an hour, and a detailed piece can take longer."],
} as const;

export function Progress({ job, onJob }: StepProps) {
  const [title, sub] = TITLE[job.stage];
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card progress-wrap" aria-live="polite">
      <h2>{title}</h2>
      <p className="lead">{sub} You can close this page and come back to it any time.</p>
      <div className="spinner-ring" aria-hidden="true" />
      <div className="step-text" data-testid="step">{job.step}</div>
      <div className="bar" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(job.progress * 100)}>
        <div style={{ width: `${Math.max(4, job.progress * 100)}%` }} />
      </div>
      <p className="hint">Keep this link, it opens your design: <span style={{ wordBreak: "break-all" }}>{typeof window !== "undefined" ? window.location.href : ""}</span></p>
      {job.stale && (
        <div className="notice" style={{ marginTop: 16 }}>
          This is taking longer than usual.{" "}
          <button className="btn btn-ghost" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Try again</button>
        </div>
      )}
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

/** A stage stopped before it was done. (A build never ends here: it goes to a person and shows as finalizing.) */
export function Stopped({ job, onJob }: StepProps) {
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card">
      <h2>Let&apos;s give that another go</h2>
      <p className="lead">We didn&apos;t get all the way through this step. Your photo and choices are saved, and you haven&apos;t been charged.</p>
      <div className="actions">
        <button className="btn btn-primary" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Try again</button>
        <Link className="btn btn-ghost" href="/">Start over with another photo</Link>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

/** "Expected ready: about 4 hours (by 18:40)" in the browser's locale; says so once that time has passed. */
function etaText(etaAt: number | undefined): string {
  if (!etaAt) return "Expected ready: soon";
  if (etaAt < Date.now()) return "This is taking longer than we expected.";
  const mins = Math.round((etaAt - Date.now()) / 60_000);
  if (mins <= 1) return "Expected ready: very soon";
  const span = mins < 60 ? `${mins} minutes` : mins < 90 ? "1 hour" : mins < 48 * 60 ? `${Math.round(mins / 60)} hours` : `${Math.round(mins / 1440)} days`;
  const at = new Date(etaAt);
  const sameDay = at.toDateString() === new Date().toDateString();
  const when = sameDay
    ? at.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : at.toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });
  return `Expected ready: about ${span} (by ${when})`;
}

/** The design is being finished and verified on our side (ledger #50). Never a failure. */
export function Finalizing({ job, onJob }: StepProps) {
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card progress-wrap" aria-live="polite" data-testid="finalizing">
      <h2>Your design is being finalized</h2>
      <p className="lead">{FINALIZING_MESSAGE}</p>
      <div className="spinner-ring" aria-hidden="true" />
      <p className="step-text" data-testid="finalizing-eta">{etaText(job.finalizing?.eta_at)}</p>
      <p className="hint">You can close this page and come back to this link any time.</p>
      {job.stale && (
        <div className="notice" style={{ marginTop: 16 }}>
          You can have us start it again.{" "}
          <button className="btn btn-ghost" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Start it again</button>
        </div>
      )}
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

/** The end of a design we cannot deliver: the reason, and the way on. */
export function CannotBeMade({ job }: StepProps) {
  return (
    <section className="card" data-testid="cannot-be-made">
      <h2>We can&apos;t make this one</h2>
      <p className="lead">{job.error}</p>
      <p className="sub">You haven&apos;t been charged. A photo of another piece, or a clearer view of this one, may work.</p>
      <div className="actions">
        <Link className="btn btn-primary" href="/">Start with another photo</Link>
      </div>
    </section>
  );
}

/** The photo is too poor to use, the only reason a photo is declined (ledger #50): ask for a clearer one. */
export function PhotoRequest({ job, onJob }: StepProps) {
  const { busy, error, run } = useAction(onJob);
  const requests = job.attention?.reasons ?? [];
  const upload = async (file: File | undefined) => {
    if (!file) return;
    const form = new FormData();
    const photo = await prepareImage(file);
    form.append("photo", photo, photo.name);
    run(`/api/jobs/${job.id}/photo`, form);
  };
  return (
    <section className="card" data-testid="photo-request">
      <h2>We need a clearer photo</h2>
      <p className="lead">{job.error || "Please upload a sharper photo of the piece."} You haven&apos;t been charged.</p>
      {requests.length > 0 && (
        <div className="section">
          <span className="label">What would help</span>
          <ul>{requests.map((r) => <li key={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</li>)}</ul>
        </div>
      )}
      <p className="sub">A sharp photo of the piece from the front, on a plain background, works best.</p>
      <div className="actions">
        <label className="btn btn-primary">
          Upload a clearer photo
          <input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={(e) => upload(e.target.files?.[0])} />
        </label>
        <button className="btn btn-ghost" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Try this photo again</button>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}
