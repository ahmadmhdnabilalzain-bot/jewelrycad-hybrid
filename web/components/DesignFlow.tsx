"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { COLOUR_LABEL, KARAT_INFO, PIECE_LABEL, WEIGHT_INFO } from "@/lib/copy";
import { sizeLabel } from "@/lib/sizes";
import type { PublicJob } from "@/lib/types";
import { fileUrl } from "./client";
import { Choices } from "./flow/Choices";
import { Downloads } from "./flow/Downloads";
import { Pay } from "./flow/Pay";
import { PickVariation } from "./flow/PickVariation";
import { Review } from "./flow/Review";
import type { StepProps } from "./flow/useAction";
import { CannotBeMade, Finalizing, PhotoRequest, Progress, Stopped } from "./flow/Waiting";

const STEPS = ["Photo", "Choices", "Renders", "Pay", "Files"];

type Step = { index: number; Show: (p: StepProps) => React.ReactNode; pollMs?: number };
const POLL_MS = 2500;
const STEP: Record<PublicJob["status"], Step> = {
  analyzing: { index: 0, Show: Progress, pollMs: POLL_MS },
  choose: { index: 1, Show: Choices },
  varying: { index: 1, Show: Progress, pollMs: POLL_MS },
  pick_variation: { index: 1, Show: PickVariation },
  building: { index: 2, Show: Progress, pollMs: POLL_MS },
  finalizing: { index: 2, Show: Finalizing, pollMs: 15_000 }, // can take hours
  review: { index: 2, Show: Review },
  approved: { index: 3, Show: Pay },
  paid: { index: 4, Show: Downloads },
  needs_attention: { index: 0, Show: PhotoRequest },
  cannot_be_made: { index: -1, Show: CannotBeMade },
  failed: { index: -1, Show: Stopped },
};

const RETRY_MS = [1000, 2000, 5000, 10_000, 20_000];
const SAY_SO_AFTER = 3;

/** The job, loaded and kept up to date. When the server doesn't answer we keep asking, more and more slowly. */
function useJob(id: string) {
  const [job, setJob] = useState<PublicJob | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [misses, setMisses] = useState(0);
  const load = useCallback(async () => {
    try {
      const res = await fetch(`/api/jobs/${id}`, { cache: "no-store" });
      if (res.status === 404) return setNotFound(true);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setJob(await res.json());
      setMisses(0);
    } catch {
      setMisses((n) => n + 1);
    }
  }, [id]);

  const pollMs = job ? STEP[job.status].pollMs : undefined;
  const wait = misses ? RETRY_MS[Math.min(misses, RETRY_MS.length) - 1] : job ? pollMs : 0;
  useEffect(() => {
    if (wait === undefined || notFound) return;
    const t = setTimeout(load, wait);
    return () => clearTimeout(t);
  }, [wait, misses, job, notFound, load]);
  return { job, setJob, notFound, unreachable: misses >= SAY_SO_AFTER };
}

export function DesignFlow({ id }: { id: string }) {
  const { job, setJob, notFound, unreachable } = useJob(id);
  const body = useRef<HTMLDivElement>(null);

  // when the step changes, a keyboard or screen-reader user continues at its heading
  const status = job?.status;
  const before = useRef(status);
  useEffect(() => {
    if (before.current && status !== before.current) {
      const heading = body.current?.querySelector("h2");
      heading?.setAttribute("tabindex", "-1");
      heading?.focus();
    }
    before.current = status;
  }, [status]);

  if (notFound)
    return (
      <div className="card">
        <h2>We couldn&apos;t find this design</h2>
        <p className="lead">The link may be wrong or the design was removed.</p>
        <Link className="btn btn-primary" href="/">Start a new design</Link>
      </div>
    );
  if (!job)
    return (
      <div className="card progress-wrap" aria-busy="true" aria-live="polite">
        <div className="spinner-ring" aria-hidden="true" />
        {unreachable ? (
          <>
            <p>We can&apos;t reach your design right now. It&apos;s safe, and we keep trying.</p>
            <button className="btn btn-primary" onClick={() => window.location.reload()}>Reload the page</button>
          </>
        ) : (
          <p>Loading your design…</p>
        )}
      </div>
    );

  const { index, Show } = STEP[job.status];
  return (
    <>
      <ol className="stepper" aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s} className={i < index ? "done" : i === index ? "current" : ""} aria-current={i === index ? "step" : undefined}>
            <span>{s}</span>
          </li>
        ))}
      </ol>
      <div ref={body}>
        <Show key={`${job.status}-${job.attempt}`} job={job} onJob={setJob} />
      </div>
      <DesignSummary job={job} />
    </>
  );
}

function DesignSummary({ job }: { job: PublicJob }) {
  const piece = job.analysis?.piece_type ?? job.piece_type;
  return (
    <section className="card" aria-label="Your order">
      <div className="row" style={{ alignItems: "flex-start" }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img className="photo-mini" src={fileUrl(job, job.photo)} alt="Your photo" />
        <dl className="summary">
          <dt>Piece</dt><dd>{PIECE_LABEL[piece]}</dd>
          <dt>Size</dt><dd>{sizeLabel(job.size)}</dd>
          {job.choices && (<><dt>Gold</dt><dd>{KARAT_INFO[job.choices.karat].title}{job.choices.gold_colour ? `, ${COLOUR_LABEL[job.choices.gold_colour].toLowerCase()}` : ""}, {WEIGHT_INFO[job.choices.weight_version].title.toLowerCase()}</dd></>)}
          {job.choices?.stone_type && (<><dt>Stones</dt><dd>{job.analysis?.stone_options.find((o) => o.stone_type === job.choices?.stone_type)?.name ?? job.choices.stone_type}</dd></>)}
        </dl>
      </div>
    </section>
  );
}
