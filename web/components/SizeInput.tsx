"use client";

import { EU_SIZES, LENGTH_HINT, UK_SIZES, US_SIZES, ringInnerDiameter, sizeKind } from "@/lib/sizes";
import type { PieceType, RingSystem } from "@/lib/types";

export type SizeValue =
  | { kind: "ring"; system: RingSystem; value: string }
  | { kind: "length"; value: number; unit: "cm" | "in" }
  | { kind: "none" };

export function defaultSize(piece: PieceType): SizeValue {
  const k = sizeKind(piece);
  if (k === "ring") return { kind: "ring", system: "US", value: "7" };
  if (k === "length") return { kind: "length", value: LENGTH_HINT[piece]?.cm ?? 18, unit: "cm" };
  return { kind: "none" };
}

const RING_DEFAULT: Record<RingSystem, string> = { US: "7", EU: "54", UK: "N½" };
const fmtUs = (n: number) => (Number.isInteger(n) ? String(n) : String(n));

export function SizeInput({ piece, value, onChange }: { piece: PieceType; value: SizeValue; onChange: (v: SizeValue) => void }) {
  if (value.kind === "ring") {
    const opts = value.system === "US" ? US_SIZES.map(fmtUs) : value.system === "EU" ? EU_SIZES.map(String) : UK_SIZES;
    const d = ringInnerDiameter(value.system, value.value);
    return (
      <div>
        <div className="row">
          <div className="chips" role="radiogroup" aria-label="Size system">
            {(["US", "EU", "UK"] as RingSystem[]).map((s) => (
              <button key={s} type="button" role="radio" className="chip" aria-checked={value.system === s}
                onClick={() => onChange({ kind: "ring", system: s, value: RING_DEFAULT[s] })}>
                {s}
              </button>
            ))}
          </div>
          <select aria-label="Ring size" value={value.value} onChange={(e) => onChange({ ...value, value: e.target.value })}>
            {opts.map((o) => (
              <option key={o} value={o}>{o}</option>
            ))}
          </select>
        </div>
        <p className="hint">
          {d ? `Inside diameter ${d.toFixed(1)} mm. ` : ""}
          Not sure? Most women wear US 6–7 (EU 52–54), most men US 9–10 (EU 59–62).
        </p>
      </div>
    );
  }
  if (value.kind === "length") {
    const h = LENGTH_HINT[piece] ?? LENGTH_HINT.bracelet;
    return (
      <div>
        <div className="row">
          <input type="number" aria-label={h.label} inputMode="decimal" step="0.5" min={value.unit === "cm" ? h.min : Math.round(h.min / 2.54)}
            max={value.unit === "cm" ? h.max : Math.round(h.max / 2.54)} value={value.value}
            onChange={(e) => onChange({ ...value, value: Number(e.target.value) })} style={{ width: 120 }} />
          <div className="chips" role="radiogroup" aria-label="Unit">
            {(["cm", "in"] as const).map((u) => (
              <button key={u} type="button" role="radio" className="chip" aria-checked={value.unit === u}
                onClick={() => onChange({ kind: "length", unit: u, value: u === value.unit ? value.value : Math.round((u === "in" ? value.value / 2.54 : value.value * 2.54) * 2) / 2 })}>
                {u}
              </button>
            ))}
          </div>
        </div>
        <p className="hint">{h.label}. A common size is {h.cm} cm ({Math.round((h.cm / 2.54) * 2) / 2} in).</p>
      </div>
    );
  }
  return null;
}
