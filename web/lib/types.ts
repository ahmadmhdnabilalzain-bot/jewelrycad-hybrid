// Shared types for a design job. The engine contract (what engine.yml receives and sends back) is
// documented in web/ENGINE_CONTRACT.md; keep the two in sync.

export const PIECE_TYPES = ["ring", "bracelet", "bangle", "necklace", "pendant", "earrings", "anklet", "auto"] as const;
export type PieceType = (typeof PIECE_TYPES)[number];
/** Kinds only the jeweller agent makes: offered when ENGINE_AGENT_BUILD=on, the engine's own switch. */
export const AGENT_KINDS: PieceType[] = ["anklet"];

export const KARATS = ["18k", "21k", "22k", "14k"] as const;
export type Karat = (typeof KARATS)[number];

export const WEIGHT_VERSIONS = ["recommended", "lightest"] as const;
export type WeightVersion = (typeof WEIGHT_VERSIONS)[number];

export const GOLD_COLOURS = ["yellow", "white", "rose"] as const;
export type GoldColour = (typeof GOLD_COLOURS)[number];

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

/** The engine's own description of a design (engine/understand.py DesignSpec). The app only carries it. */
export type DesignSpec = Record<string, unknown>;

export type Variation = {
  id: string;
  title: string;
  description?: string;
  image: string;
  /** The edited design behind the picture; sent back with the build so it makes exactly this version. */
  spec?: DesignSpec;
};

export type Choices = {
  karat: Karat;
  /** null: as in the photo */
  gold_colour: GoldColour | null;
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
  /** The gold colour in the photo. */
  gold_colour?: GoldColour;
  stone_options: StoneOption[];
  weights: WeightTable;
  needs_size?: boolean;
  /** How the engine read the photo; sent back with later stages so every stage works from the same reading. */
  spec?: DesignSpec;
};

export type BuildResult = {
  renders: string[]; // file names, 6–8 angles
  renders_metal_only?: string[]; // the same angles without the stones
  previews?: Record<string, string>; // render name → its small version
  weights?: WeightTable; // exact grams from the mesh
  deliverables: { stl?: string; "3dm"?: string; pdf?: string };
  versions?: Partial<Record<WeightVersion, BuildResult["deliverables"]>>; // each weight's own production files
  factory_page?: string; // for the factory, sold with the files
  comparison?: string; // the photo beside the design
  lightest_reason?: string; // why there is no lighter version: engine words, for us only
  checks?: { castable?: boolean; renders_deliverable?: boolean; notes?: string[] };
};

/** What the engine did with one requested change. */
export type ChangeOutcome = { text: string; applied: boolean; note?: string };
export type ChangeRequest = { at: number; text: string; outcomes?: ChangeOutcome[] };

/** A factory casting report (lib/reports.ts). */
export type FieldReport = {
  id: string;
  at: number;
  category: string;
  karat: Karat;
  printer?: string;
  part?: string;
  text?: string;
  photos: string[]; // job file names
  /** What the engine's re-check found. Only the people who run the shop read it (GET /api/engine/reports/<id>). */
  result?: Record<string, unknown>;
};

export type StoredFile = { name: string; path: string; contentType: string; size: number; sha256?: string };

/** What the runs of one stage of a design leave for its next run. Only the engine ever gets it (lib/savedWork.ts). */
export type SavedWork = {
  /** The last run that left something, and its attempt. */
  run_id: string;
  attempt: number;
  /** The archive of its work folder and its log. */
  files: StoredFile[];
  /** The records of every paid request of this stage, path in the work folder → text: what was paid for and how much. */
  records?: Record<string, string>;
};

export type Payment = {
  mode: "stripe" | "mock";
  amount_cents: number;
  /** Every Checkout Session opened for this order, oldest first. At most the last one is still open. */
  sessions: string[];
  paid_at?: number;
  /** The session that was paid. */
  session_id?: string;
  /** Sessions paid on top of the first one: each needs a refund. */
  duplicates?: string[];
};

/** The stages of the agent's work, in order (ENGINE_CONTRACT.md §4). The names are the engine's, the words ours. */
export const WORK_STAGES = {
  reading: "Checking your photo",
  building: "Designing your piece",
  checks: "Checking the piece",
  pictures: "Drawing your pictures",
} as const;
export type WorkStage = keyof typeof WORK_STAGES;

export type Job = {
  /** The customer's link key (/design/<id>): whoever has it can open the order. Never logged or sent out. */
  id: string;
  /** The internal name (store.ts refOf): storage, logs, Stripe. */
  ref: string;
  /** Who started it, as a hash (limits.ts clientKey): the engine runs of this design count towards their daily share. */
  client: string;
  createdAt: number;
  updatedAt: number;
  status: JobStatus;
  piece_type: PieceType;
  size: MainSize;
  photo: string; // file name
  /** Increments on every dispatch; callbacks for an older attempt are ignored. */
  attempt: number;
  /** The engine run for this attempt: its opaque id, and when it was started and last heard from. */
  run?: { id: string; started_at: number; heard_at?: number };
  /** How often the customer asked to run a stage again. */
  retries: number;
  stage: Stage;
  progress: number; // 0..1 for the current stage
  step: string; // plain-language current step
  /** The furthest stage the agent has named for this build (WORK_STAGES) and when the work began. */
  work?: { stage: WorkStage; since: number };
  error?: string;
  /** needs_attention (photo request) only: the plain-language requests from the engine's photo check. */
  attention?: { reasons: string[]; attempts?: number };
  /** The engine could not make it: for the person who takes it over, never for the customer (founder rule 50). */
  escalation?: { reason: string };
  /** finalizing only: when the engine expects verified files (eta_at, ms) and since when it has been finalizing. */
  finalizing?: { eta_minutes?: number; eta_at?: number; attempts?: number; since: number };
  analysis?: Analysis;
  choices?: Choices;
  /** Where to write when the design is ready, if the customer asked for that. Never shown or logged. */
  email?: string;
  variations?: Variation[];
  build?: BuildResult;
  /** The design shown before a change round, kept while the new one is made. */
  previous_build?: BuildResult;
  change_requests: ChangeRequest[];
  /** The photo and what the customer may see or buy. */
  files: Record<string, StoredFile>;
  /** Apart from `files` on purpose: nothing that lists, shows or links a file of the order can reach it. */
  saved_work?: Partial<Record<Stage, SavedWork>>;
  payment?: Payment;
  /** Casting problems the customer's factory reported on the delivered files (lib/reports.ts, issue #133). */
  field_reports?: FieldReport[];
  /** Set while the built-in mock engine is playing this attempt (ENGINE_MODE=mock). */
  mock?: boolean;
};

/** What the browser sees: no internal names or paths, deliverables only after payment. */
export type PublicJob = Pick<
  Job,
  "id" | "createdAt" | "updatedAt" | "status" | "piece_type" | "size" | "photo" | "attempt" | "stage" | "progress" | "step" | "work" |
  "error" | "attention" | "finalizing" | "choices" | "change_requests"
> & {
  analysis?: Omit<Analysis, "spec">;
  variations?: Omit<Variation, "spec">[];
  field_reports?: Omit<FieldReport, "photos" | "result">[];
  build?: Omit<BuildResult, "deliverables" | "versions" | "factory_page" | "lightest_reason"> & {
    deliverables?: PublicFiles;
    versions?: Partial<Record<WeightVersion, PublicFiles>>;
    factory_page?: PublicFile;
    weights_offered?: WeightVersion[]; // which weights come with their own files
  };
  paid: boolean;
  /** The kinds this shop takes orders for. */
  kinds: PieceType[];
  /** What a customer quotes to support; opens nothing. */
  order_number: string;
  support_email?: string;
  /** The shop can send email, so asking for an address makes sense. */
  can_email: boolean;
  price_cents: number;
  payments: "stripe" | "mock" | "off";
  stale: boolean;
};

export type PublicFile = { name: string; size: number; sha256?: string };
export type PublicFiles = Partial<Record<"stl" | "3dm" | "pdf", PublicFile>>;
