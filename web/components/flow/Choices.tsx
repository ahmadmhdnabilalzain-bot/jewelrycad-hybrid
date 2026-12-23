import { useState } from "react";
import { COLOUR_LABEL, KARAT_INFO, PIECE_LABEL, PRICE_TIER, WEIGHT_INFO } from "@/lib/copy";
import { sizeKind, sizeWanted } from "@/lib/sizes";
import { GOLD_COLOURS, KARATS, PIECE_TYPES, WEIGHT_VERSIONS, type GoldColour, type Karat, type WeightVersion } from "@/lib/types";
import { Radio } from "../Radio";
import { SizeInput, emptySize, sizeMissing, type SizeValue } from "../SizeInput";
import { useAction, type StepProps } from "./useAction";

export function Choices(props: StepProps) {
  return props.job.analysis ? <Order {...props} /> : <WhatIsIt {...props} />;
}

/** The photo alone did not tell us what the piece is. We ask; we never guess. */
function WhatIsIt(props: StepProps) {
  return (
    <section className="card">
      <h2>What is it?</h2>
      <p className="lead">We can&apos;t tell from the photo what kind of piece this is. Tell us, and we&apos;ll read it again.</p>
      <PieceChoice {...props} />
    </section>
  );
}

function Order({ job, onJob }: StepProps) {
  const a = job.analysis!;
  const before = job.choices; // set when the photo was read a second time
  const [karat, setKarat] = useState<Karat>(before?.karat ?? "18k");
  const [colour, setColour] = useState<GoldColour | null>(before?.gold_colour ?? null);
  const [weight, setWeight] = useState<WeightVersion>(before?.weight_version ?? "recommended");
  const [stone, setStone] = useState<string | null>((a.stone_options.find((o) => o.stone_type === before?.stone_type) ?? a.stone_options.find((o) => o.recommended) ?? a.stone_options[0])?.stone_type ?? null);
  const [variations, setVariations] = useState(before?.variations ?? false);
  const [email, setEmail] = useState("");
  const kind = sizeKind(a.piece_type);
  const needsSize = sizeWanted(job, a.piece_type);
  const [size, setSize] = useState<SizeValue>(emptySize(a.piece_type));
  const [missing, setMissing] = useState<string | null>(null);
  const { busy, error, run } = useAction(onJob);

  const submit = () => {
    const m = needsSize ? sizeMissing(size) : null;
    setMissing(m);
    if (!m)
      run(`/api/jobs/${job.id}/choices`, {
        karat, gold_colour: colour, weight_version: weight, stone_type: stone, variations, email: email || undefined, size: needsSize ? size : undefined,
      });
  };

  return (
    <section className="card">
      <h2>Make it yours</h2>
      <p className="lead">{a.summary || `We found a ${PIECE_LABEL[a.piece_type].toLowerCase()}.`}</p>
      <WrongPiece job={job} onJob={onJob} />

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
            <Radio key={k} name="karat" checked={karat === k} onSelect={() => setKarat(k)}>
              <span className="title">{KARAT_INFO[k].title}{k === "18k" && <span className="badge">Most popular</span>}</span>
              <span className="sub">{KARAT_INFO[k].sub}</span>
            </Radio>
          ))}
        </div>
      </div>

      <div className="section">
        <span className="label" id="colour-label">Gold colour</span>
        <div className="chips" role="radiogroup" aria-labelledby="colour-label">
          <Radio name="colour" className="chip" checked={colour === null} onSelect={() => setColour(null)}>
            As in the photo{a.gold_colour ? ` (${COLOUR_LABEL[a.gold_colour].toLowerCase()})` : ""}
          </Radio>
          {GOLD_COLOURS.filter((c) => c !== a.gold_colour).map((c) => (
            <Radio key={c} name="colour" className="chip" checked={colour === c} onSelect={() => setColour(c)}>{COLOUR_LABEL[c]}</Radio>
          ))}
        </div>
      </div>

      <div className="section">
        <span className="label" id="weight-label">Weight</span>
        <div className="options" role="radiogroup" aria-labelledby="weight-label">
          {WEIGHT_VERSIONS.map((w) => {
            const g = a.weights[karat]?.[w];
            return (
              <Radio key={w} name="weight" checked={weight === w} onSelect={() => setWeight(w)} testId={`weight-${w}`}>
                <span className="title">{WEIGHT_INFO[w].title}</span>
                <span className="grams">{g ? `≈ ${g.g} g` : "—"}</span>
                <span className="sub">
                  {g?.lo && g?.hi ? `Likely ${g.lo}–${g.hi} g of ${karat} gold. ` : ""}
                  {WEIGHT_INFO[w].sub}
                </span>
              </Radio>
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
              <Radio key={o.stone_type} name="stone" checked={stone === o.stone_type} onSelect={() => setStone(o.stone_type)}>
                <span className="title">{o.name}{o.recommended && <span className="badge ok">Best match</span>}</span>
                {o.price_tier && <span className="sub">{PRICE_TIER[o.price_tier] ?? o.price_tier}</span>}
                {(o.pros?.length || o.cons?.length) ? (
                  <ul className="pros">
                    {o.pros?.slice(0, 2).map((p) => <li key={p} className="pro"><span className="sr-only">Good: </span>{p}</li>)}
                    {o.cons?.slice(0, 1).map((p) => <li key={p} className="con"><span className="sr-only">Keep in mind: </span>{p}</li>)}
                  </ul>
                ) : null}
              </Radio>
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

      {job.can_email && (
        <div className="section">
          <label className="label" htmlFor="email">Email (optional)</label>
          <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          <p className="hint">We&apos;ll send you the link to your design now, and tell you when it&apos;s ready. Nothing else.</p>
        </div>
      )}

      {(missing || error) && <div className="error" role="alert">{missing || error}</div>}
      <div className="actions">
        <button className="btn btn-primary btn-block" disabled={busy} onClick={submit}>
          {busy ? "Starting…" : variations ? "Show me variations" : "Design it"}
        </button>
      </div>
    </section>
  );
}

/** We read the photo wrong: say what it is, and we read it again. */
function WrongPiece(props: StepProps) {
  return (
    <details className="guide">
      <summary>That&apos;s not what it is</summary>
      <PieceChoice {...props} />
    </details>
  );
}

function PieceChoice({ job, onJob }: StepProps) {
  const [piece, setPiece] = useState("");
  const { busy, error, run } = useAction(onJob);
  return (
    <>
      <div className="row">
        <select aria-label="What is it?" value={piece} onChange={(e) => setPiece(e.target.value)}>
          <option value="">It&apos;s a…</option>
          {PIECE_TYPES.filter((p) => p !== "auto" && p !== job.analysis?.piece_type).map((p) => <option key={p} value={p}>{PIECE_LABEL[p]}</option>)}
        </select>
        <button type="button" className="btn btn-ghost" disabled={busy || !piece} onClick={() => run(`/api/jobs/${job.id}/piece`, { piece_type: piece })}>Look again</button>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </>
  );
}
