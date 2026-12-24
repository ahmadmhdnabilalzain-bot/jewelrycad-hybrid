import { useRef, useState } from "react";
import { formatGrams, WEIGHT_INFO } from "@/lib/copy";
import { sizeLabel } from "@/lib/sizes";
import type { PublicJob } from "@/lib/types";
import { fileUrl, previewUrl } from "../client";
import { Radio } from "../Radio";
import { ChangeForm } from "./ChangeForm";
import { useAction, type StepProps } from "./useAction";

type View = "design" | "metal" | "photo";

export function Review({ job, onJob }: StepProps) {
  const [changing, setChanging] = useState(false);
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card">
      <h2>Here&apos;s your design</h2>
      <p className="lead">These pictures are made from the exact 3D model the factory will cast. Look at every angle.</p>
      <ChangeOutcomes job={job} />
      <Gallery job={job} />
      {job.build?.comparison && (
        <figure style={{ margin: "16px 0 0" }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={fileUrl(job, job.build.comparison)} alt="Your photo beside your design" style={{ width: "100%" }} />
          <figcaption className="hint">Your photo beside your design</figcaption>
        </figure>
      )}
      <Facts job={job} />
      {changing ? (
        <ChangeForm job={job} onJob={onJob} onCancel={() => setChanging(false)} />
      ) : (
        <div className="actions">
          <button className="btn btn-gold" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/review`, { action: "approve" })}>
            I love it, continue
          </button>
          <button className="btn btn-ghost" onClick={() => setChanging(true)}>Ask for changes</button>
        </div>
      )}
      {job.change_requests.length > 0 && <p className="hint">Change rounds used: {job.change_requests.length} of 5.</p>}
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

function Gallery({ job }: { job: PublicJob }) {
  const renders = job.build?.renders ?? [];
  const metal = job.build?.renders_metal_only ?? [];
  const [i, setI] = useState(0);
  const [view, setView] = useState<View>("design");
  const closeUp = useRef<HTMLDialogElement>(null);
  const shown = view === "metal" ? (metal[i] ?? metal[0]) : renders[i];
  /** Start at the middle of the picture, where the piece is. */
  const openCloseUp = () => {
    if (!closeUp.current?.open) closeUp.current?.showModal();
    const area = closeUp.current?.querySelector(".closeup-scroll");
    area?.scrollTo((area.scrollWidth - area.clientWidth) / 2, (area.scrollHeight - area.clientHeight) / 2);
  };
  const full = view === "photo" ? fileUrl(job, job.photo) : fileUrl(job, shown);
  const alt = view === "photo" ? "Your photo" : `Render ${i + 1} of ${renders.length}${view === "metal" ? ", without stones" : ""}`;
  return (
    <>
      <div className="chips" role="radiogroup" aria-label="What to look at" style={{ marginBottom: 12 }}>
        <Radio name="view" className="chip" checked={view === "design"} onSelect={() => setView("design")}>Your design</Radio>
        {metal.length > 0 && <Radio name="view" className="chip" checked={view === "metal"} onSelect={() => setView("metal")}>Without stones</Radio>}
        <Radio name="view" className="chip" checked={view === "photo"} onSelect={() => setView("photo")}>Your photo</Radio>
      </div>
      <button type="button" className="hero-render" onClick={openCloseUp} aria-label={`${alt}. Look closer`}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={view === "photo" ? full : previewUrl(job, shown)} alt="" data-testid="main-render" />
        <span className="badge zoom">Look closer</span>
      </button>
      <div className="thumbs" aria-label="Angles">
        {renders.map((r, k) => (
          <button key={r} aria-current={view !== "photo" && k === i} onClick={() => { setI(k); if (view === "photo") setView("design"); }} aria-label={`Angle ${k + 1}`}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={previewUrl(job, r)} alt="" loading="lazy" />
          </button>
        ))}
      </div>
      <dialog ref={closeUp} className="closeup" aria-label="Close-up">
        <form method="dialog"><button className="btn btn-primary">Close</button></form>
        {/* full size: scroll with a mouse, pinch and drag on a phone */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <div className="closeup-scroll"><img src={full} alt={alt} loading="lazy" onLoad={() => closeUp.current?.open && openCloseUp()} /></div>
      </dialog>
    </>
  );
}

/** The things a customer must have right before paying. */
function Facts({ job }: { job: PublicJob }) {
  const karat = job.choices?.karat ?? "18k";
  const weights = (job.build?.weights ?? job.analysis?.weights)?.[karat];
  const g = weights?.[job.choices?.weight_version ?? "recommended"];
  const offered = job.build?.weights_offered;
  const grams = (w: NonNullable<typeof g>) => formatGrams(w).replace("≈ ", "");
  return (
    <ul className="pros checked" data-testid="facts">
      {job.size.kind !== "none" && <li className="pro">{sizeLabel(job.size)}</li>}
      {!offered && g && <li className="pro">About {grams(g)} of {karat} gold</li>}
      {offered?.map((v) => weights?.[v] && <li key={v} className="pro">{WEIGHT_INFO[v].title}: {grams(weights[v])} of {karat} gold</li>)}
      {job.build?.checks?.castable && <li className="pro">This exact model passed our casting checks</li>}
    </ul>
  );
}

/** What became of the last request, change by change. */
function ChangeOutcomes({ job }: { job: PublicJob }) {
  const last = job.change_requests.at(-1)?.outcomes;
  if (!last?.length) return null;
  const made = last.filter((c) => c.applied);
  const not = last.filter((c) => !c.applied);
  return (
    <div className="notice" data-testid="change-outcomes" style={{ marginBottom: 16 }}>
      {made.length > 0 && <>We made {made.length === 1 ? "this change" : "these changes"}: {made.map((c) => `“${c.text}”`).join(", ")}.</>}
      {not.length > 0 && (
        <div>
          We couldn&apos;t make {not.length === 1 ? "this change" : "these changes"}: {not.map((c) => `“${c.text}”${c.note ? ` (${c.note})` : ""}`).join(", ")}.
          {made.length === 0 && " Your design is as it was before."}
        </div>
      )}
    </div>
  );
}
