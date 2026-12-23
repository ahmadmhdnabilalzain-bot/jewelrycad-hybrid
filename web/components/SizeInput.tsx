"use client";

import { useState } from "react";
import { EU_SIZES, LENGTH_HINT, UK_SIZES, US_SIZES, ringInnerDiameter, sizeKind } from "@/lib/sizes";
import type { PieceType, RingSystem } from "@/lib/types";
import { Radio } from "./Radio";

export type SizeValue =
  | { kind: "ring"; system: RingSystem; value: string }
  | { kind: "length"; value: number | null; unit: "cm" | "in" }
  | { kind: "none" };

/** Nothing is chosen for the customer: a ring in a size nobody picked is a ring nobody can wear. */
export function emptySize(piece: PieceType): SizeValue {
  const k = sizeKind(piece);
  if (k === "ring") return { kind: "ring", system: "US", value: "" };
  if (k === "length") return { kind: "length", value: null, unit: "cm" };
  return { kind: "none" };
}

export const sizeMissing = (s: SizeValue): string | null =>
  s.kind === "ring" && !s.value ? "Please choose the ring size." : s.kind === "length" && !s.value ? "Please enter the length." : null;

const RING_SIZES: Record<RingSystem, string[]> = { US: US_SIZES.map(String), EU: EU_SIZES.map(String), UK: UK_SIZES };

const nearestSize = (system: RingSystem, mm: number) => {
  const off = (s: string) => Math.abs(ringInnerDiameter(system, s)! - mm);
  return RING_SIZES[system].reduce((best, s) => (off(s) < off(best) ? s : best));
};

export function SizeInput({ piece, value, onChange }: { piece: PieceType; value: SizeValue; onChange: (v: SizeValue) => void }) {
  if (value.kind === "ring") return <RingSize value={value} onChange={onChange} />;
  if (value.kind === "none") return null;
  const h = LENGTH_HINT[piece] ?? LENGTH_HINT.bracelet;
  const convert = (to: "cm" | "in") =>
    value.value === null || to === value.unit ? value.value : Math.round((to === "in" ? value.value / 2.54 : value.value * 2.54) * 2) / 2;
  return (
    <div>
      <div className="row">
        <input type="number" aria-label={h.label} inputMode="decimal" step="0.5" min={value.unit === "cm" ? h.min : Math.round(h.min / 2.54)}
          max={value.unit === "cm" ? h.max : Math.round(h.max / 2.54)} value={value.value ?? ""}
          onChange={(e) => onChange({ ...value, value: e.target.value ? Number(e.target.value) : null })} style={{ width: 120 }} />
        <div className="chips" role="radiogroup" aria-label="Unit">
          {(["cm", "in"] as const).map((u) => (
            <Radio key={u} name="unit" className="chip" checked={value.unit === u} onSelect={() => onChange({ kind: "length", unit: u, value: convert(u) })}>{u}</Radio>
          ))}
        </div>
      </div>
      <p className="hint">{h.label}. A common size is {h.cm} cm ({Math.round((h.cm / 2.54) * 2) / 2} in).</p>
    </div>
  );
}

function RingSize({ value, onChange }: { value: Extract<SizeValue, { kind: "ring" }>; onChange: (v: SizeValue) => void }) {
  const [measured, setMeasured] = useState("");
  const d = value.value ? ringInnerDiameter(value.system, value.value) : null;
  const mm = Number(measured);
  const measuredSize = mm >= 13 && mm <= 24 ? nearestSize(value.system, mm) : null;
  return (
    <div>
      <div className="row">
        <div className="chips" role="radiogroup" aria-label="Size system">
          {(["US", "EU", "UK"] as RingSystem[]).map((s) => (
            <Radio key={s} name="size-system" className="chip" checked={value.system === s}
              onSelect={() => onChange({ kind: "ring", system: s, value: d ? nearestSize(s, d) : "" })}>{s}</Radio>
          ))}
        </div>
        <select aria-label="Ring size" value={value.value} onChange={(e) => onChange({ ...value, value: e.target.value })}>
          <option value="">Choose…</option>
          {RING_SIZES[value.system].map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
      </div>
      {d && <p className="hint">Inside diameter {d.toFixed(1)} mm.</p>}
      <details className="guide">
        <summary>I don&apos;t know the size</summary>
        <p className="hint">Take a ring that fits, lay it on a ruler, and measure straight across the inside, from edge to edge.</p>
        <div className="row">
          <input type="number" aria-label="Inside width in millimetres" inputMode="decimal" step="0.1" min="13" max="24" value={measured}
            onChange={(e) => setMeasured(e.target.value)} placeholder="17.3" style={{ width: 120 }} />
          <span>mm</span>
          <button type="button" className="btn btn-ghost" disabled={!measuredSize} onClick={() => onChange({ ...value, value: measuredSize! })}>
            {measuredSize ? `Use ${value.system} ${measuredSize}` : "Find my size"}
          </button>
        </div>
      </details>
    </div>
  );
}
