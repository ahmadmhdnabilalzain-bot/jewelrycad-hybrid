// Shared types for a design job. The engine contract (what engine.yml receives and sends back) is
// documented in web/ENGINE_CONTRACT.md; keep the two in sync.

export const PIECE_TYPES = ["ring", "bracelet", "bangle", "necklace", "pendant", "earrings", "auto"] as const;
export type PieceType = (typeof PIECE_TYPES)[number];

export const KARATS = ["18k", "21k", "22k", "14k"] as const;
export type Karat = (typeof KARATS)[number];

export const WEIGHT_VERSIONS = ["recommended", "lightest"] as const;
export type WeightVersion = (typeof WEIGHT_VERSIONS)[number];

export type RingSystem = "US" | "EU" | "UK";

/** The main size, as the customer typed it plus the engine-ready number. */
export type MainSize =
  | { kind: "ring"; system: RingSystem; value: string; inner_diameter_mm: number; us_size: number }
  | { kind: "length"; value: number; unit: "cm" | "in"; length_mm: number }
  | { kind: "none" };

/** grams for one version at one karat: best estimate and the likely range (engine/weight.py estimate()). */
export type Grams = { g: number; lo?: number; hi?: number };
export type WeightTable = Partial<Record<Karat, Partial<Record<WeightVersion, Grams>>>>;

/** One stone-type option, a subset of engine/stone_policy.py options_for(). */
export type StoneOption = {
  stone_type: string;
  name: string;
  recommended?: boolean;
  fits_as_photographed?: boolean;
  price_tier?: string;
  pros?: string[];
  cons?: string[];
  changes?: string[];
  cast_in_place?: "all" | "some" | "none";
};

export type Variation = { id: string; title: string; description?: string; image: string };

export type Choices = {
  karat: Karat;
  weight_version: WeightVersion;
  stone_type: string | null;
  variations: boolean;
  variation_id?: string | null;
};

export type JobStatus =
  | "analyzing" // engine reads the photo
  | "choose" // customer picks karat, weight, stones
  | "varying" // engine makes variation concept images
  | "pick_variation" // customer picks one
  | "building" // 3D, construction, repair, renders, files
  | "review" // customer approves the renders or asks for changes
  | "approved" // waiting for payment
  | "paid" // files unlocked
  | "finalizing" // the engine is still finishing and verifying the design internally (ledger #50): no files yet, not charged
  | "needs_attention" // the photo is too poor to use and the engine asks for a clearer one (ledger #50): never charged
  | "failed";

export type Stage = "analyze" | "variations" | "build";

export type Analysis = {
  piece_type: Exclude<PieceType, "auto">;
  summary: string;
  has_stones: boolean;
  stone_options: StoneOption[];
  weights: WeightTable;
  needs_size?: boolean;
};

export type BuildResult = {
  renders: string[]; // file names, 6–8 angles
  weights?: WeightTable; // exact grams from the mesh
  deliverables: { stl?: string; "3dm"?: string; pdf?: string };
  checks?: { castable?: boolean; notes?: string[] };
};

/** A factory casting report (lib/reports.ts); `issue` is the internal GitHub issue, never shown to the browser. */
export type FieldReport = {
  id: string;
  at: number;
  category: string;
  karat: Karat;
  printer?: string;
  part?: string;
  text?: string;
  photos: string[]; // job file names
  issue?: number | "mock";
};

export type StoredFile = { name: string; path: string; contentType: string; size?: number };

export type Job = {
  id: string;
  createdAt: number;
  updatedAt: number;
  status: JobStatus;
  piece_type: PieceType;
  size: MainSize;
  photo: string; // file name
  /** Increments on every dispatch; callbacks for an older attempt are ignored. */
  attempt: number;
  stage: Stage;
  progress: number; // 0..1 for the current stage
  step: string; // plain-language current step
  error?: string;
  /** needs_attention (photo request) only: the plain-language requests from the engine's photo check. */
  attention?: { reasons: string[]; attempts?: number };
  /** finalizing only: when the engine expects verified files (eta_at, ms) and since when it has been finalizing. */
  finalizing?: { eta_minutes?: number; eta_at?: number; attempts?: number; since: number };
  analysis?: Analysis;
  choices?: Choices;
  variations?: Variation[];
  build?: BuildResult;
  change_requests: { at: number; text: string }[];
  files: Record<string, StoredFile>;
  payment?: { mode: "stripe" | "mock"; session_id?: string; paid_at?: number; amount_cents: number };
  /** Casting problems the customer's factory reported on the delivered files (lib/reports.ts, issue #133). */
  field_reports?: FieldReport[];
  /** Mock engine bookkeeping (ENGINE_MODE=mock). */
  mock?: { stage: Stage; startedAt: number; attempt: number };
};

/** What the browser sees: no internal paths, deliverables only after payment. */
export type PublicJob = Omit<Job, "files" | "mock" | "build" | "payment" | "field_reports"> & {
  field_reports?: Omit<FieldReport, "issue" | "photos">[];
  build?: Omit<BuildResult, "deliverables"> & { deliverables?: BuildResult["deliverables"] };
  paid: boolean;
  price_cents: number;
  payments: "stripe" | "mock" | "off";
  stale: boolean;
};
