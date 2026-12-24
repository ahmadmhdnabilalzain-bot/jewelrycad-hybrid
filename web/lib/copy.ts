// Plain-language labels: customers are anyone, so no jewelry jargon without an explanation.
import type { GoldColour, Karat, PieceType, WeightVersion } from "./types";

export const PIECE_LABEL: Record<PieceType, string> = {
  ring: "Ring",
  bracelet: "Bracelet",
  bangle: "Bangle",
  necklace: "Necklace / chain",
  pendant: "Pendant",
  earrings: "Earrings",
  anklet: "Anklet",
  auto: "Not sure",
};

export const KARAT_INFO: Record<Karat, { title: string; sub: string }> = {
  "18k": { title: "18k gold", sub: "75% gold. Strong and bright: the most popular choice." },
  "21k": { title: "21k gold", sub: "87.5% gold. Richer yellow, popular in the Gulf." },
  "22k": { title: "22k gold", sub: "91.6% gold. Deep yellow and softer, popular in India and the Gulf." },
  "14k": { title: "14k gold", sub: "58.5% gold. The hardest-wearing and lowest cost." },
};

export const COLOUR_LABEL: Record<GoldColour, string> = { yellow: "Yellow gold", white: "White gold", rose: "Rose gold" };

export const WEIGHT_INFO: Record<WeightVersion, { title: string; sub: string }> = {
  recommended: { title: "Recommended", sub: "Solid and comfortable, built the way professional designers do." },
  lightest: { title: "Lightest possible", sub: "Hollowed where it can't be seen, to save gold. Same look." },
};

export const PRICE_TIER: Record<string, string> = { $: "Lowest cost", $$: "Mid price", $$$: "Higher price", $$$$: "Highest price" };

export const FILE_INFO: Record<string, { title: string; sub: string }> = {
  stl: { title: "3D print file (STL)", sub: "The metal part, ready for the factory's resin printer" },
  "3dm": { title: "Rhino file (3DM)", sub: "For the factory's CAD designer: metal, stones and findings on layers" },
  pdf: { title: "Spec sheet (PDF)", sub: "Size, gold, weight and the stone list on one page" },
};

export const formatGrams = (g?: { g: number; lo?: number; hi?: number }) =>
  g ? (g.lo && g.hi ? `${g.lo}–${g.hi} g` : `≈ ${g.g} g`) : "—";

export const formatBytes = (n: number) => (n < 1e6 ? `${Math.max(1, Math.round(n / 1e3))} KB` : `${(n / 1e6).toFixed(n < 1e7 ? 1 : 0)} MB`);

/** Shown while the engine is still finishing a design internally (ledger #50): never a failure. */
export const FINALIZING_MESSAGE =
  "Your design is being finalized. We're still perfecting and checking it, and your pictures will be here soon. " +
  "You won't be charged until your verified files are ready.";

/** Factory casting-report categories and parts (lib/reports.ts; keep in sync with engine/field_report.py). */
export const REPORT_CATEGORIES = {
  porosity: "Porosity (holes or bubbles in the metal)",
  incomplete_fill: "Incomplete fill (the metal did not reach everywhere)",
  broken_prong: "Broken or bent prong",
  stone_loose: "Stone loose or fell out",
  size_wrong: "Wrong size",
  surface_defect: "Surface defect (rough, pitted, lines)",
  print_failed: "The resin print failed",
  other: "Other",
} as const;

export const REPORT_PARTS = ["prong", "bead", "shank", "band", "filigree", "openwork", "wall", "gallery", "head", "stone", "other"] as const;
