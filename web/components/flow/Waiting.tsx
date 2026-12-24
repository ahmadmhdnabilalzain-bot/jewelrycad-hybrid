import { useEffect, useState } from "react";
import { FINALIZING_MESSAGE } from "@/lib/copy";
import { WORK_STAGES } from "@/lib/types";
import { prepareImage } from "../client";
import { useAction, type StepProps } from "./useAction";

const TITLE = {
  analyze: ["Reading your photo", "This usually takes a minute or two."],
  variations: ["Designing new versions", "This takes a few minutes."],
  build: ["Making your design", "We build it in 3D at your size, check it for casting and photograph it. This often takes up to an hour, and a detailed piece can take longer."],
} as const;

function WorkStages({ stage, since }: NonNullable<StepProps["job"]["work"]>) {
  const now = Object.keys(WORK_STAGES).indexOf(stage);
  const [at, setAt] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setAt(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);
  const minutes = Math.floor((at - since) / 60_000);
  return (
    <>
      <ol className="work-stages" aria-label="Stages of the work">
        {Object.entries(WORK_STAGES).map(([key, label], i) => (
          <li key={key} className={i < now ? "done" : undefined} aria-current={i === now ? "step" : undefined}>{label}</li>
        ))}
      </ol>
      <p className="hint">Working for {minutes < 1 ? "less than a minute" : `${minutes} min`}</p>
    </>
  );
}

export function Progress({ job }: StepProps) {
  const [title, sub] = TITLE[job.stage];
  return (
    <section className="card progress-wrap" aria-live="polite">
      <h2>{title}</h2>
      <p className="lead">{sub} You can close this page and come back to it any time.</p>
      <div className="spinner-ring" aria-hidden="true" />
      <div className="step-text" data-testid="step">{job.step}</div>
      <div className="bar" role="progressbar" aria-label={title} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(job.progress * 100)}>
        <div style={{ width: `${Math.max(4, job.progress * 100)}%` }} />
      </div>
      {job.stage === "build" && job.work && <WorkStages {...job.work} />}
      <p className="hint">Keep this link, it opens your design: <span style={{ wordBreak: "break-all" }}>{typeof window !== "undefined" ? window.location.href : ""}</span></p>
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
export function Finalizing({ job }: StepProps) {
  return (
    <section className="card progress-wrap" aria-live="polite" data-testid="finalizing">
      <h2>Your design is being finalized</h2>
      <p className="lead">{FINALIZING_MESSAGE}</p>
      <div className="spinner-ring" aria-hidden="true" />
      <p className="step-text" data-testid="finalizing-eta">{etaText(job.finalizing?.eta_at)}</p>
      <p className="hint">You can close this page and come back to this link any time.</p>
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
