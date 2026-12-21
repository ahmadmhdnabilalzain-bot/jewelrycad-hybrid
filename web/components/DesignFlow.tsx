"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { FILE_INFO, FINALIZING_MESSAGE, KARAT_INFO, PIECE_LABEL, PRICE_TIER, REPORT_CATEGORIES, REPORT_PARTS, WEIGHT_INFO } from "@/lib/copy";
import { sizeKind, sizeLabel } from "@/lib/sizes";
import { KARATS, WEIGHT_VERSIONS, type Karat, type PublicJob, type WeightVersion } from "@/lib/types";
import { SizeInput, defaultSize, type SizeValue } from "./SizeInput";

const POLL_MS = 2500;
const FINALIZING_POLL_MS = 15_000;
const fileUrl = (job: PublicJob, name: string) => `/api/jobs/${job.id}/files/${encodeURIComponent(name)}`;

async function post(url: string, body: unknown) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

const STEPS = ["Photo", "Choices", "Renders", "Pay", "Files"];
function stepIndex(s: PublicJob["status"]) {
  return { analyzing: 0, choose: 1, varying: 1, pick_variation: 1, building: 2, finalizing: 2, review: 2, approved: 3, paid: 4, needs_attention: 0, failed: -1 }[s];
}

export function DesignFlow({ id }: { id: string }) {
  const [job, setJob] = useState<PublicJob | null>(null);
  const [notFound, setNotFound] = useState(false);
  const confirming = useRef(false);

  const load = useCallback(async () => {
    const res = await fetch(`/api/jobs/${id}`, { cache: "no-store" });
    if (res.status === 404) return setNotFound(true);
    if (res.ok) setJob(await res.json());
  }, [id]);

  // first load, then poll while the engine works
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- initial fetch
    load();
  }, [load]);
  const running = job && ["analyzing", "varying", "building"].includes(job.status);
  useEffect(() => {
    if (!running) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [running, load]);
  // a design being finalized can take hours: poll slowly so its verified renders show up when they land
  const finalizing = job?.status === "finalizing";
  useEffect(() => {
    if (!finalizing) return;
    const t = setInterval(load, FINALIZING_POLL_MS);
    return () => clearInterval(t);
  }, [finalizing, load]);

  // back from Stripe Checkout
  useEffect(() => {
    if (!job || job.paid || job.status !== "approved" || confirming.current) return;
    const sid = new URLSearchParams(window.location.search).get("session_id");
    // also re-check a checkout that was paid but never returned to this page
    if (!sid && job.payments !== "stripe") return;
    confirming.current = true;
    post(`/api/jobs/${id}/confirm`, sid ? { session_id: sid } : {})
      .then(setJob)
      .catch(() => undefined)
      .finally(() => sid && window.history.replaceState(null, "", `/design/${id}`));
  }, [job, id]);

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
      <div className="card progress-wrap" aria-busy="true">
        <div className="spinner-ring" />
        <p>Loading your design…</p>
      </div>
    );

  const si = stepIndex(job.status);
  return (
    <>
      <ol className="stepper" aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s} className={i < si ? "done" : i === si ? "current" : ""} aria-current={i === si ? "step" : undefined}>
            <span>{s}</span>
          </li>
        ))}
      </ol>
      {job.status === "failed" ? (
        <Failed job={job} onJob={setJob} />
      ) : job.status === "needs_attention" ? (
        <PhotoRequest job={job} onJob={setJob} />
      ) : job.status === "finalizing" ? (
        <Finalizing job={job} onJob={setJob} />
      ) : running ? (
        <Progress job={job} onJob={setJob} />
      ) : job.status === "choose" ? (
        <ChoicesForm job={job} onJob={setJob} />
      ) : job.status === "pick_variation" ? (
        <PickVariation job={job} onJob={setJob} />
      ) : job.status === "review" ? (
        <Review job={job} onJob={setJob} />
      ) : job.status === "approved" ? (
        <Pay job={job} onJob={setJob} />
      ) : (
        <Downloads job={job} />
      )}
      <DesignSummary job={job} />
    </>
  );
}

type Props = { job: PublicJob; onJob: (j: PublicJob) => void };

function useAction(onJob: (j: PublicJob) => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (url: string, body?: unknown) => {
    setBusy(true);
    setError(null);
    try {
      const data = await post(url, body);
      if (data.id) onJob(data);
      return data;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, run };
}

const PROGRESS_TITLE = {
  analyze: ["Reading your photo", "This usually takes under a minute."],
  variations: ["Designing new versions", "A few minutes. You can leave this page open or come back later."],
  build: ["Making your design", "Building it in 3D at your size and photographing it. This can take 10–20 minutes; you can come back to this page any time."],
} as const;

function Progress({ job, onJob }: Props) {
  const [title, sub] = PROGRESS_TITLE[job.stage];
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card progress-wrap" aria-live="polite">
      <h2>{title}</h2>
      <p className="lead">{sub}</p>
      <div className="spinner-ring" aria-hidden="true" />
      <div className="step-text" data-testid="step">{job.step}</div>
      <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(job.progress * 100)}>
        <div style={{ width: `${Math.max(4, job.progress * 100)}%` }} />
      </div>
      <p className="hint">Bookmark this page: <span style={{ wordBreak: "break-all" }}>{typeof window !== "undefined" ? window.location.href : ""}</span></p>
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

function Failed({ job, onJob }: Props) {
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card">
      <h2>Something went wrong</h2>
      <p className="lead">{job.error || "The design engine stopped unexpectedly."} You haven&apos;t been charged.</p>
      <div className="actions">
        <button className="btn btn-primary" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Try again</button>
        <Link className="btn btn-ghost" href="/">Start over with another photo</Link>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

/** "about 4 hours (by 18:40)" in the browser's locale; "very soon" once the expected time has passed. */
function etaText(etaAt: number | undefined): string {
  if (!etaAt) return "soon";
  const mins = Math.round((etaAt - Date.now()) / 60_000);
  if (mins <= 1) return "very soon";
  const span = mins < 60 ? `${mins} minutes` : mins < 90 ? "1 hour" : mins < 48 * 60 ? `${Math.round(mins / 60)} hours` : `${Math.round(mins / 1440)} days`;
  const at = new Date(etaAt);
  const sameDay = at.toDateString() === new Date().toDateString();
  const when = sameDay
    ? at.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })
    : at.toLocaleString(undefined, { weekday: "short", hour: "2-digit", minute: "2-digit" });
  return `about ${span} (by ${when})`;
}

/** The engine is still finishing and verifying the design internally (ledger #50). Never a failure. */
function Finalizing({ job, onJob }: Props) {
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card progress-wrap" aria-live="polite" data-testid="finalizing">
      <h2>Your design is being finalized</h2>
      <p className="lead">{FINALIZING_MESSAGE}</p>
      <div className="spinner-ring" aria-hidden="true" />
      <p className="step-text" data-testid="finalizing-eta">Expected ready: {etaText(job.finalizing?.eta_at)}</p>
      <p className="hint">You won&apos;t be charged until your verified files are ready. You can close this page and come back to this link any time.</p>
      {job.stale && (
        <div className="notice" style={{ marginTop: 16 }}>
          This is taking longer than we expected.{" "}
          <button className="btn btn-ghost" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Start it again</button>
        </div>
      )}
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

/** The photo is too poor to use, the only reason a photo is declined (ledger #50): ask for a clearer one. */
function PhotoRequest({ job, onJob }: Props) {
  const { busy, error, run } = useAction(onJob);
  const requests = job.attention?.reasons ?? [];
  return (
    <section className="card" data-testid="photo-request">
      <h2>We need a clearer photo</h2>
      <p className="lead">
        {job.error || "Please upload a sharper photo of the piece."} You haven&apos;t been charged.
      </p>
      {requests.length > 0 && (
        <div className="section">
          <span className="label">What would help</span>
          <ul>
            {requests.map((r) => (
              <li key={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</li>
            ))}
          </ul>
        </div>
      )}
      <p className="sub">A sharp photo of the piece from the front, on a plain background, works best.</p>
      <div className="actions">
        <Link className="btn btn-primary" href="/">Upload a clearer photo</Link>
        <button className="btn btn-ghost" disabled={busy} onClick={() => run(`/api/jobs/${job.id}/retry`)}>Try this photo again</button>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </section>
  );
}

function ChoicesForm({ job, onJob }: Props) {
  const a = job.analysis!;
  const [karat, setKarat] = useState<Karat>("18k");
  const [weight, setWeight] = useState<WeightVersion>("recommended");
  const [stone, setStone] = useState<string | null>(a.stone_options.find((o) => o.recommended)?.stone_type ?? a.stone_options[0]?.stone_type ?? null);
  const [variations, setVariations] = useState(false);
  const kind = sizeKind(a.piece_type);
  const needsSize = (kind === "ring" && job.size.kind !== "ring") || (kind === "length" && job.size.kind !== "length");
  const [size, setSize] = useState<SizeValue>(defaultSize(a.piece_type));
  const { busy, error, run } = useAction(onJob);

  return (
    <section className="card">
      <h2>Make it yours</h2>
      <p className="lead">{a.summary || `We found a ${PIECE_LABEL[a.piece_type].toLowerCase()}.`}</p>

      {needsSize && (
        <div className="section">
          <span className="label">{kind === "ring" ? "Ring size" : "Length"}</span>
          <SizeInput piece={a.piece_type} value={size} onChange={setSize} />
        </div>
      )}

      <div className="section">
        <span className="label" id="karat-label">Gold</span>
        <div className="options" role="radiogroup" aria-labelledby="karat-label">
          {KARATS.map((k) => (
            <button key={k} type="button" role="radio" className="option" aria-checked={karat === k} onClick={() => setKarat(k)}>
              <div className="title">{KARAT_INFO[k].title}{k === "18k" && <span className="badge">Most popular</span>}</div>
              <div className="sub">{KARAT_INFO[k].sub}</div>
            </button>
          ))}
        </div>
      </div>

      <div className="section">
        <span className="label" id="weight-label">Weight</span>
        <div className="options" role="radiogroup" aria-labelledby="weight-label">
          {WEIGHT_VERSIONS.map((w) => {
            const g = a.weights[karat]?.[w];
            return (
              <button key={w} type="button" role="radio" className="option" aria-checked={weight === w} onClick={() => setWeight(w)} data-testid={`weight-${w}`}>
                <div className="title">{WEIGHT_INFO[w].title}</div>
                <div className="grams">{g ? `≈ ${g.g} g` : "—"}</div>
                <div className="sub">
                  {g?.lo && g?.hi ? `Likely ${g.lo}–${g.hi} g of ${karat} gold. ` : ""}
                  {WEIGHT_INFO[w].sub}
                </div>
              </button>
            );
          })}
        </div>
        <p className="hint">Gold is priced by weight, so a lighter piece costs less to make. The exact weight is on your spec sheet.</p>
      </div>

      {a.stone_options.length > 0 && (
        <div className="section">
          <span className="label" id="stone-label">Stones</span>
          <div className="options" role="radiogroup" aria-labelledby="stone-label">
            {a.stone_options.map((o) => (
              <button key={o.stone_type} type="button" role="radio" className="option" aria-checked={stone === o.stone_type} onClick={() => setStone(o.stone_type)}>
                <div className="title">
                  {o.name}
                  {o.recommended ? <span className="badge ok">Best match</span> : o.price_tier ? <span className="badge">{PRICE_TIER[o.price_tier] ?? o.price_tier}</span> : null}
                </div>
                {(o.pros?.length || o.cons?.length) ? (
                  <ul className="pros">
                    {o.pros?.slice(0, 2).map((p) => <li key={p}>{p}</li>)}
                    {o.cons?.slice(0, 1).map((p) => <li key={p}>{p}</li>)}
                  </ul>
                ) : null}
              </button>
            ))}
          </div>
          <p className="hint">The stone changes how the holders are built and how the factory casts the piece, so we design for it.</p>
        </div>
      )}

      <div className="section">
        <label className="toggle">
          <input type="checkbox" checked={variations} onChange={(e) => setVariations(e.target.checked)} />
          <span>
            <strong>Show me variations first</strong>
            <span className="hint" style={{ display: "block", marginTop: 2 }}>We&apos;ll draw a few new versions that keep the idea of your photo, and you pick one.</span>
          </span>
        </label>
      </div>

      {error && <div className="error" role="alert">{error}</div>}
      <div className="actions">
        <button className="btn btn-primary btn-block" disabled={busy}
          onClick={() => run(`/api/jobs/${job.id}/choices`, { karat, weight_version: weight, stone_type: stone, variations, size: needsSize ? size : undefined })}>
          {busy ? "Starting…" : variations ? "Show me variations" : "Design it"}
        </button>
      </div>
    </section>
  );
}

function PickVariation({ job, onJob }: Props) {
  const [pick, setPick] = useState<string | null>(job.variations?.[0]?.id ?? null);
  const { busy, error, run } = useAction(onJob);
  return (
    <section className="card">
      <h2>Pick a version</h2>
      <p className="lead">Each one keeps the idea of your photo. Or keep the original.</p>
      <div className="variation-grid" role="radiogroup" aria-label="Versions">
        <button type="button" role="radio" className="option" aria-checked={pick === null} onClick={() => setPick(null)}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={fileUrl(job, job.photo)} alt="Your original photo" />
          <div className="title">Keep my original</div>
          <div className="sub">Exactly like the photo</div>
        </button>
        {job.variations?.map((v) => (
          <button key={v.id} type="button" role="radio" className="option" aria-checked={pick === v.id} onClick={() => setPick(v.id)}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={fileUrl(job, v.image)} alt={v.title} />
            <div className="title">{v.title}</div>
            {v.description && <div className="sub">{v.description}</div>}
          </button>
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

function Review({ job, onJob }: Props) {
  const renders = job.build?.renders ?? [];
  const [i, setI] = useState(0);
  const [changing, setChanging] = useState(false);
  const [text, setText] = useState("");
  const { busy, error, run } = useAction(onJob);
  const karat = job.choices?.karat ?? "18k";
  const g = (job.build?.weights ?? job.analysis?.weights)?.[karat]?.[job.choices?.weight_version ?? "recommended"];
  return (
    <section className="card">
      <h2>Here&apos;s your design</h2>
      <p className="lead">These pictures are made from the exact 3D model the factory will cast. Look at every angle.</p>
      <div className="hero-render">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={fileUrl(job, renders[i])} alt={`Render ${i + 1} of ${renders.length}`} data-testid="main-render" />
      </div>
      <div className="thumbs" aria-label="Angles">
        {renders.map((r, k) => (
          <button key={r} aria-current={k === i} onClick={() => setI(k)} aria-label={`Angle ${k + 1}`}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={fileUrl(job, r)} alt="" loading="lazy" />
          </button>
        ))}
      </div>
      {g && <p className="hint">About {g.g} g of {karat} gold.</p>}

      {changing ? (
        <div className="section">
          <label className="label" htmlFor="changes">What should we change?</label>
          <textarea id="changes" value={text} onChange={(e) => setText(e.target.value)} placeholder="For example: make the band thinner, or use smaller stones on the sides." maxLength={1000} />
          <div className="actions">
            <button className="btn btn-primary" disabled={busy || text.trim().length < 3} onClick={() => run(`/api/jobs/${job.id}/review`, { action: "changes", text })}>
              Send changes
            </button>
            <button className="btn btn-ghost" onClick={() => setChanging(false)}>Cancel</button>
          </div>
        </div>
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

function Pay({ job, onJob }: Props) {
  const { busy, error, run } = useAction(onJob);
  const cancelled = typeof window !== "undefined" && new URLSearchParams(window.location.search).has("cancelled");
  async function pay() {
    const data = await run(`/api/jobs/${job.id}/checkout`);
    if (!data) return;
    if (data.url) window.location.href = data.url;
    else if (data.mock) await run(`/api/jobs/${job.id}/confirm`, { mock: true });
  }
  return (
    <section className="card">
      <h2>Get your factory files</h2>
      <p className="lead">One payment, everything a gold factory needs to make this piece.</p>
      <div className="row" style={{ justifyContent: "space-between" }}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={fileUrl(job, job.build!.renders[0])} alt="Your design" style={{ width: 120, borderRadius: 10, border: "1px solid var(--line)" }} />
        <div className="price" aria-label="Price">${(job.price_cents / 100).toFixed(0)}</div>
      </div>
      <ul className="pros" style={{ fontSize: 15 }}>
        {Object.values(FILE_INFO).map((f) => <li key={f.title}>{f.title}: {f.sub}</li>)}
      </ul>
      {cancelled && <div className="notice" style={{ marginTop: 12 }}>Payment was cancelled. You can try again whenever you&apos;re ready.</div>}
      {job.payments === "mock" && <div className="notice" style={{ marginTop: 12 }}>Test mode: no real payment is taken.</div>}
      {job.payments === "off" && <div className="notice" style={{ marginTop: 12 }}>Payments open soon. Your design is saved at this link.</div>}
      {error && <div className="error" role="alert">{error}</div>}
      <div className="actions">
        <button className="btn btn-gold btn-block" disabled={busy || job.payments === "off"} onClick={pay}>
          {busy ? "Opening checkout…" : `Pay $${(job.price_cents / 100).toFixed(0)} and download`}
        </button>
      </div>
      <p className="hint" style={{ textAlign: "center" }}>Secure card payment by Stripe.</p>
    </section>
  );
}

function Downloads({ job }: { job: PublicJob }) {
  const d = job.build?.deliverables ?? {};
  return (
    <section className="card">
      <h2>Your files are ready</h2>
      <p className="lead">Send these to any gold factory. Keep this page&apos;s link to download them again.</p>
      <div className="downloads">
        {(["stl", "3dm", "pdf"] as const).map((k) =>
          d[k] ? (
            <a key={k} className="download" href={fileUrl(job, d[k]!.name)} download data-testid={`download-${k}`}>
              <span>
                <strong>{FILE_INFO[k].title}</strong>
                <small>{FILE_INFO[k].sub}</small>
              </span>
              <span aria-hidden="true">↓</span>
            </a>
          ) : null,
        )}
      </div>
      <div className="actions">
        <Link className="btn btn-ghost" href="/">Design another piece</Link>
      </div>
      <ReportProblem job={job} />
    </section>
  );
}

/** A factory's casting problem on these files → a field report the engine learns from (issue #133). */
function ReportProblem({ job }: { job: PublicJob }) {
  const [category, setCategory] = useState("");
  const [karat, setKarat] = useState<Karat>(job.choices?.karat ?? "18k");
  const [part, setPart] = useState("");
  const [printer, setPrinter] = useState("");
  const [text, setText] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState((job.field_reports?.length ?? 0) > 0);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.set("category", category);
    form.set("karat", karat);
    if (part) form.set("part", part);
    if (printer) form.set("printer", printer);
    if (text) form.set("text", text);
    photos.slice(0, 4).forEach((p) => form.append("photos", p));
    try {
      const res = await fetch(`/api/jobs/${job.id}/report`, { method: "POST", body: form });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
      setSent(true);
      setCategory("");
      setText("");
      setPhotos([]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <details className="report" data-testid="report-problem">
      <summary>Report a casting problem</summary>
      {sent && (
        <div className="notice" role="status" data-testid="report-sent">
          Thank you. We re-check your file against the problem and use it to improve every future design.
        </div>
      )}
      <form onSubmit={submit}>
        <label className="label" htmlFor="report-category">What went wrong?</label>
        <select id="report-category" value={category} onChange={(e) => setCategory(e.target.value)} required>
          <option value="">Choose…</option>
          {Object.entries(REPORT_CATEGORIES).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-karat">Gold that was cast</label>
        <select id="report-karat" value={karat} onChange={(e) => setKarat(e.target.value as Karat)}>
          {KARATS.map((k) => (
            <option key={k} value={k}>{KARAT_INFO[k].title}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-part">Where on the piece? (optional)</label>
        <select id="report-part" value={part} onChange={(e) => setPart(e.target.value)}>
          <option value="">Not sure</option>
          {REPORT_PARTS.map((p) => (
            <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-printer">Printer and resin (optional)</label>
        <input id="report-printer" type="text" value={printer} onChange={(e) => setPrinter(e.target.value)} maxLength={120} placeholder="For example: Asiga Max, castable wax resin" />
        <label className="label" htmlFor="report-photos">Photos of the problem (up to 4)</label>
        <input id="report-photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => setPhotos(Array.from(e.target.files ?? []).slice(0, 4))} />
        <label className="label" htmlFor="report-text">Anything else? (optional)</label>
        <textarea id="report-text" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="What the factory saw, and where." />
        {error && <div className="error" role="alert">{error}</div>}
        <div className="actions">
          <button className="btn btn-gold" type="submit" disabled={busy || !category}>
            {busy ? "Sending…" : "Send report"}
          </button>
        </div>
      </form>
    </details>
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
          {job.choices && (<><dt>Gold</dt><dd>{KARAT_INFO[job.choices.karat].title}, {WEIGHT_INFO[job.choices.weight_version].title.toLowerCase()}</dd></>)}
          {job.choices?.stone_type && (<><dt>Stones</dt><dd>{job.analysis?.stone_options.find((o) => o.stone_type === job.choices?.stone_type)?.name ?? job.choices.stone_type}</dd></>)}
        </dl>
      </div>
    </section>
  );
}
