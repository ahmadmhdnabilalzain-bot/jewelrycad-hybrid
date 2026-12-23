// Ring and length sizes in plain terms. Formulas from knowledge/expert/sizing_findings/ring_sizes.csv:
// US: inner diameter = 11.63 + 0.8128 × size (RS001/RS002)
// EU/ISO: size = inner circumference in mm (RS018)
// UK/AU: circumference = 37.5 + 1.25 × i, A = 0 … Z = 25, half letters +0.5 (RS015)
import type { Job, MainSize, PieceType, RingSystem } from "./types";

const US0 = 11.63;
const US_STEP = 0.8128;
const round2 = (x: number) => Math.round(x * 100) / 100;

export const US_SIZES = Array.from({ length: 41 }, (_, i) => 3 + i * 0.25); // 3 … 13
export const EU_SIZES = Array.from({ length: 36 }, (_, i) => 41 + i); // 41 … 76 (ISO ring stick)
export const UK_SIZES = (() => {
  const out: string[] = [];
  for (let c = "D".charCodeAt(0); c <= "Z".charCodeAt(0); c++) {
    const L = String.fromCharCode(c);
    out.push(L);
    if (L !== "Z") out.push(`${L}½`);
  }
  return out;
})();

export function ringInnerDiameter(system: RingSystem, value: string): number | null {
  const v = value.trim().toUpperCase().replace("1/2", "½");
  if (system === "US") {
    const n = Number(v);
    if (!Number.isFinite(n) || n < 0 || n > 16) return null;
    return round2(US0 + US_STEP * n);
  }
  if (system === "EU") {
    const n = Number(v);
    if (!Number.isFinite(n) || n < 38 || n > 80) return null;
    return round2(n / Math.PI);
  }
  const m = /^([A-Z])(½)?$/.exec(v);
  if (!m) return null;
  const i = m[1].charCodeAt(0) - 65 + (m[2] ? 0.5 : 0);
  return round2((37.5 + 1.25 * i) / Math.PI);
}

export const usFromDiameter = (d: number) => Math.round(((d - US0) / US_STEP) * 4) / 4;

/** Which size a piece needs: a ring size, a length, or nothing. */
export function sizeKind(piece: PieceType): "ring" | "length" | "none" | "unknown" {
  if (piece === "ring") return "ring";
  if (piece === "bracelet" || piece === "bangle" || piece === "necklace" || piece === "anklet") return "length";
  if (piece === "auto") return "unknown";
  return "none";
}

export const LENGTH_HINT: Record<string, { cm: number; label: string; min: number; max: number }> = {
  bracelet: { cm: 18, label: "Bracelet length", min: 12, max: 26 },
  bangle: { cm: 20, label: "Around the hand (widest part)", min: 15, max: 26 },
  necklace: { cm: 45, label: "Chain length", min: 30, max: 90 },
  anklet: { cm: 24, label: "Anklet length", min: 20, max: 30 },
};

/** Whether we still need the size of what the photo shows. A size given for another piece does not count: a bracelet's
 * length is not what goes over the hand for a bangle. */
export function sizeWanted(job: Pick<Job, "piece_type" | "size">, piece: PieceType): boolean {
  const kind = sizeKind(piece);
  return kind !== "none" && (job.size.kind !== kind || job.piece_type !== piece);
}

export function parseSize(piece: PieceType, input: unknown): MainSize | { error: string } {
  const kind = sizeKind(piece);
  if (kind === "none" || kind === "unknown") {
    if (!input || typeof input !== "object") return { kind: "none" };
  }
  if (!input || typeof input !== "object") return { error: "Please enter the size." };
  const s = input as Record<string, unknown>;
  if (s.kind === "none") {
    return kind === "ring" || kind === "length" ? { error: "Please enter the size." } : { kind: "none" };
  }
  if (s.kind === "ring") {
    const system = s.system as RingSystem;
    if (!["US", "EU", "UK"].includes(system)) return { error: "Choose US, EU or UK ring size." };
    const value = String(s.value ?? "");
    const d = ringInnerDiameter(system, value);
    if (d === null) return { error: "That ring size doesn't look right. Pick one from the list." };
    return { kind: "ring", system, value, inner_diameter_mm: d, us_size: usFromDiameter(d) };
  }
  if (s.kind === "length") {
    const unit = s.unit === "in" ? "in" : "cm";
    const value = Number(s.value);
    const mm = unit === "in" ? value * 25.4 : value * 10;
    const limits = LENGTH_HINT[piece] ?? { min: 10, max: 100 }; // "auto": which piece it is comes later
    if (!Number.isFinite(mm) || mm < limits.min * 10 || mm > limits.max * 10) return { error: "That length doesn't look right." };
    return { kind: "length", value, unit, length_mm: Math.round(mm * 10) / 10 };
  }
  return { error: "Please enter the size." };
}

export function sizeLabel(s: MainSize): string {
  if (s.kind === "ring") return `Ring size ${s.system} ${s.value} (${s.inner_diameter_mm.toFixed(1)} mm inside)`;
  if (s.kind === "length") return `${s.value} ${s.unit} long`;
  return "No size needed";
}
