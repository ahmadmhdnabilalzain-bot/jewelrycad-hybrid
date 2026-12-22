import { useState } from "react";
import { fileUrl } from "../client";
import { Radio } from "../Radio";
import { useAction, type StepProps } from "./useAction";

export function PickVariation({ job, onJob }: StepProps) {
  const [pick, setPick] = useState<string | null>(job.variations?.[0]?.id ?? null);
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card">
      <h2>Pick a version</h2>
      <p className="lead">Each one keeps the idea of your photo. Or keep the original.</p>
      <div className="variation-grid" role="radiogroup" aria-label="Versions">
        <Radio name="version" checked={pick === null} onSelect={() => setPick(null)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={fileUrl(job, job.photo)} alt="Your original photo" />
          <span className="title">Keep my original</span>
          <span className="sub">Exactly like the photo</span>
        </Radio>
        {job.variations?.map((v) => (
          <Radio key={v.id} name="version" checked={pick === v.id} onSelect={() => setPick(v.id)}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={fileUrl(job, v.image)} alt="" />
            <span className="title">{v.title}</span>
            {v.description && <span className="sub">{v.description}</span>}
          </Radio>
        ))}
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      <div className="actions">
        <button className="btn btn-primary btn-block" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/variation`, { variation_id: pick })}>
          {busy ? "Starting…" : "Design this one"}
        </button>
      </div>
    </section>
  );
}
