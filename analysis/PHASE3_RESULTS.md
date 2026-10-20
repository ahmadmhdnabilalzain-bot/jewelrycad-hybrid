# Phase 3 results: end-to-end ring jobs, blind test on H1, H2, H3, H6

**Verdict: exit NOT MET.**

| Exit criterion (PLAN.md Phase 3) | Result | |
|---|---|---|
| ID exact (±0.05 mm) | **4/4** | ✅ |
| Castable | **4/4** (all `warn`, reasons below) | ✅ |
| Weight within ±20 % of the designer's file | **2/4** (H1 +28 %, H6 +98 %) | ❌ |
| Automated design judge MATCH | **3/4** (H6 PARTIAL) | ✅ (needs ≥ 3) |

The pipeline runs end to end on all four rings, unattended, on Ubicloud. What fails is weight on the two
stone-heavy rings. The cause is construction, not shape: Tripo models the centre stone as solid metal, and the
recommended shank section is heavier than these designers' thin pavé shanks (see *Why*).

## What was run

`engine/job.py` → `run_job(photo, ring_size, karat, weight_version, stone_type) -> job_dir`, through
`.github/workflows/job.yml` (Ubicloud):
- the blind stage ran in [run 39406244895](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39406244895),
  one 8-core runner per ring;
- the score stage ran in [run 39408984380](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39408984380).

Outputs are on release **`phase3-jobs`**:
- `H*_job.zip`: metal STL + light STL, 3DM, spec sheet PDF, renders, manifest, `job_report.json`
- `phase3_scores.json` and `PHASE3_TABLE.md` (also copied to `analysis/phase3/`)

**Order** (blind, the same for all four): US 7 (ID 17.32), 18k, weight version *recommended*, stone type *cz*
(the first option the engine offered for every ring). The gold colour came from the photo reading: H1 yellow, H2/H3
rose, H6 white.

**Tripo credits spent: 0.** The probe ([run 39409700683](https://github.com/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/actions/runs/39409700683))
shows a balance of **1400 credits** (international region, about 35 generations). Each job reused the three paid Phase 0/0b GLBs as candidates (`phase0-tripo`,
`phase0b-tripo-pre`, `phase0b-tripo-pre-autofix`). The job picked one by the best silhouette match against the
photo: base for H1, pre-autofix for H2, H3 and H6. Regenerating would not have helped: the Phase 0b judge already
scored the preprocessed variants MATCH on all four rings.

### Blind protocol, in order

1. All four jobs ran from the photos only. The DesignSpec readings were the blind recordings (`readings.json`
   H1–H7).
2. The sheets were judged: delivered metal vs photo, shuffled (seed 20261022), scored from the images with the
   key unopened. The judgments, key and sheets were committed (`analysis/phase3/`) before step 3.
3. Only then did the `score` stage download `holdout_targets.zip`, for the first time in Phase 3.

The holdout is now revealed for Phase 3. **Nothing was tuned after the reveal.** Every fix proposed below has to be
validated on training pairs or a fresh benchmark, never on H1/H2/H3/H6.

## Per-design results

| id | design | ID ordered → delivered (designer) | castability | 18k g: ours at the designer's ID / designer (ratio) | vision | geometry | design verdict | chamfer mm | F@0.5 |
|---|---|---|---|---|---|---|---|---|---|
| H1 | halo, round bezel centre, pavé band | 17.32 → 17.321 (17.336) ✅ | warn ✅ | 14.91 / 11.66 (1.28) ❌ | match | match | **match** ✅ | 0.539 | 0.563 |
| H2 | rose wave band, eye cluster | 17.32 → 17.320 (17.298) ✅ | warn ✅ | 2.37 / 2.13 (1.11) ✅ | match | partial | **match** ✅ | 0.497 | 0.584 |
| H3 | rose open bow, pavé loops | 17.32 → 17.320 (17.297) ✅ | warn ✅ | 2.29 / 1.98 (1.16) ✅ | match | match | **match** ✅ | 0.191 | 0.943 |
| H6 | princess 4-claw solitaire, pavé shank | 17.32 → 17.318 (15.684) ✅ | warn ✅ | 8.25 / 4.18 (1.98) ❌ | match | different | **partial** ❌ | 0.481 | 0.693 |

How each column is measured:
- **ID:** `shank.measure_id` (max inscribed circle over the full width) on the delivered STL.
- **Weight:** union volume from `castability.analyse` for both files, × 15.5 g/cm³. The job is ordered at US 7,
  so our weight is corrected to the designer's ID by the band's own bottom section:
  ΔV = A × π × ΔID. This only matters for H6, ordered US 7 against a designer US 5.
- **Design verdict:** `judge.judge_design_match`. The vision rubric decides; geometry (delivered vs target)
  can only veto. H6's geometry score of 0.55 ("different") comes from openwork: the designer's head is open
  and ours is solid, so the veto caps it at PARTIAL even though the vision rubric gives MATCH (3.75).
- **Chamfer / F-score:** shape only, after scale-matched ICP (as in Phase 0). For comparison, Phase 0's raw Tripo
  rings scored 0.60 mm chamfer, and 0.39 mm after preprocessing.

Castability: all four come back `warn`, none `fail`:
- **print warn** on H1, H2 and H3: some AI tips and rims are under 0.20 mm, and 30–45 debris triangles are
  dropped.
- **flow warn** on all four: isolated thick masses under the heads, porosity risk.

## What each step did (from `job_report.json`)

| step | H1 | H2 | H3 | H6 |
|---|---|---|---|---|
| preprocess (BiRefNet) | ok | ok | ok | ok |
| understand → DesignSpec | ring.halo | ring.cluster | ring.fashion.motif | ring.solitaire.accented |
| image_to_3d (silhouette IoU of the chosen GLB) | base 0.84 | pre-autofix 0.65 | pre-autofix 0.71 | pre-autofix 0.78 |
| repair | 1 body + a floating bezel disc, attached (gap 0.67 → 0.15 overlap) | ok | ok | ok |
| shank (section fit; ID error) | 1324 → 1028 mm³; +0.002 | 263 → 153 mm³; 0.000 | 165 → 148 mm³; +0.001 | 625 → 557 mm³; 0.000 |
| seats | centre seat cut, stone fitted to 6.45 mm (8.13 and 7.39 failed the guard) | stones listed | stones listed | princess placed; setter cuts the seat |
| lighten (recommended / lightest, 18k) | 14.9 / 12.7 g | 2.4 / 2.4 g | 2.3 / 2.3 g | 8.6 / 8.5 g |
| castability | warn | warn | warn | warn |
| render | **stub** (point-splat views) | stub | stub | stub |
| export | STL, light STL, 3DM, PDF | same | same | same |
| job status | partial (render stub) | partial | partial | partial |

## Why the weight fails (for the follow-ups)

1. **The stone is solid metal.** Tripo models every stone as metal. H6's 7 mm princess is a solid block of about
   100 mm³ (≈ 1.5 g in 18k). It stayed in, because seats only cuts round stones (fancy shapes are left for the
   setter). H1's centre was cut, but only at 6.45 mm: the AI bezel opening is narrower than the recommended 8.13 mm
   stone.
   - **Fix:** remove the stone body for every centre stone, fancy cuts included. That needs a stone-body cutter
     per shape in `seats.py`, and it also gives the open gallery the designer's H6 has (the geometry veto).
2. **The recommended shank section is heavy for thin pavé shanks.** `recommend.shank_params` gives the
   solitaire/halo "classic" family: 2.96 × 1.76 at the bottom, 5.33 × 2.29 at the top. That holds even when the
   photo reading says the shank is thin (H6: `width_class: thin`). The section fit never thickens and never goes
   below the recommendation, so H6 kept a 4.7 mm² band section.
   - **Fix:** `recommend` should follow `shank.width_class` to the thin or pavé sections (CONVENTIONS §2:
     1.0–1.6 thick for thin pavé shanks). This belongs to PR #30's module.
3. **Lightening barely helps on AI meshes.** The recommended version saved 0–3 %; the lightest saved 0–17 %.
   - **Fix:** an open gallery under the head (point 1) is where designers save metal on solitaires and halos.
4. **The photo-only weight estimate (`weight.estimate`, PR #41) is not calibrated yet.** It returns 0.3 g for
   every ring, because its coefficients are placeholders. So the job cannot yet warn that a build is heavier than
   designers make that type.

None of these needs more Tripo spend (founder #49). Points 1 and 2 are deterministic construction, testable on the
29 training pairs.

## Stubs and gaps, clearly marked

- **Renders are a stub.** No Phase 3b Blender module is merged yet. `step_render` writes `judge.render_mesh`
  point-splat views and marks itself `stub` (status `partial`). Once `engine/render.py` with a `render_job(mesh,
  gems, out_dir, metal)` lands, the step switches over with no change to the job.
- **Pavé melee:** listed on the spec sheet and in the manifest, but their seats are the AI's beads. No procedural
  `seats.pave_field` yet.
- **Modules still in open PRs** (`pipeline.py` #39, `understand/recommend/design_spec` #30, `lighten/weight` #41,
  judge v2 #29): the workflow merges their branches into the runner's checkout (`scripts/overlay_modules.sh`).
  This is a no-op once they merge.

## How to run a job

- **Actions → `job` → Run workflow** (once this is on main), with these stages:
  - `probe`: Tripo balance, no credits
  - `job`: one photo, either a holdout id or a release asset `<tag>/<file>`, plus size, karat, weight version,
    stone type and an optional GLB to reuse
  - `blind`: the four rings
  - `score`: the reveal, allowed only after `blind` and the recorded judgments
- **From a branch:** commit `analysis/phase3/run.json`, e.g. `{"stage": "job", "photo": "H1", "rev": 5}`; bump
  `rev` to rerun.
- **Credits:** a new photo without a GLB runs one Tripo V3 generation (≈ 40 credits). It is refused when the probed
  balance is below that, or above the run's `budget`.
- **Offline self-check:** `uv run python engine/test_job.py` mocks Tripo, the photo reader, Blender and every
  unmerged module.
