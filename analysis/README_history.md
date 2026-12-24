> **History: the README until 2026-12-23. It describes the older mesh pipeline; the current page is [README.md](../README.md).**
> Its relative links are written from the repository root.

# JewelryCAD Hybrid: an AI jewelry designer

> **▶ Start with [HANDOVER.md](HANDOVER.md)**: the state now, the founder's rules, what is next. The whole conversation: [handover/CHAT.md](handover/CHAT.md).

**One photo of any jewelry + the main size → design variations → photoreal renders → after approval, a
factory-ready metal STL + 3DM file and a spec sheet.** For anyone: factories, wholesalers, or a private buyer
with a screenshot of a ring they liked. The user never enters dimensions: the engine recommends the stones and
every hidden dimension, based on how professional designers actually build. Price target: $20 per design.

GitHub is the single source of truth for this project: code, data, analysis, decisions and results all
live here. Nothing important exists only on someone's laptop.

## Start here

| You want… | Read |
|---|---|
| **Every founder instruction (read first)** | [`FOUNDER_INSTRUCTIONS.md`](FOUNDER_INSTRUCTIONS.md) |
| The full plan, phases and exit tests | [`PLAN.md`](PLAN.md) |
| How designers build castable jewelry (the engine's rules, with numbers) | [`analysis/CONVENTIONS.md`](analysis/CONVENTIONS.md) |
| Proof those rules were independently re-measured | [`analysis/audit/AUDIT.md`](analysis/audit/AUDIT.md) |
| How a designer got from a specific photo to a specific STL (the engine's playbook) | [`analysis/pairs/`](analysis/pairs/) (`GROUP_*.md` first) |
| Phase 0: how good Tripo really is (scored blind) | [`analysis/PHASE0_RESULTS.md`](analysis/PHASE0_RESULTS.md) |
| Phase 3: the end-to-end ring job and its blind test | [`analysis/PHASE3_RESULTS.md`](analysis/PHASE3_RESULTS.md) |
| Phase 4: pendants, earrings, bracelets, bangles (calibration + H4/H5/H7 blind) | [`analysis/PHASE4_RESULTS.md`](analysis/PHASE4_RESULTS.md) |
| The sealed blind-test set and its protocol | [`analysis/BLIND_HOLDOUT.md`](analysis/BLIND_HOLDOUT.md) |
| **The complex-design benchmark (the standard regression set) and the ranked engine gaps** | [`analysis/COMPLEX_BENCHMARK.md`](analysis/COMPLEX_BENCHMARK.md) |
| Gold for factories worldwide: 22k/21k/18k/14k alloys, per-karat minimums, hallmarks, printers, file requirements | [`knowledge/expert/gold_production/`](knowledge/expert/gold_production/) |
| Phase 3c: concept-preserving variations (plan, concept images, pass rate, image grids) | [`analysis/VARIATIONS_RESULTS.md`](analysis/VARIATIONS_RESULTS.md), code `engine/variations.py` |
| Self-verification: every job checks itself, retries, then escalates internally (never a customer failure); the regression suite | [`analysis/SELF_VERIFICATION.md`](analysis/SELF_VERIFICATION.md), [`analysis/REGRESSION_SUITE.md`](analysis/REGRESSION_SUITE.md) |
| **What the engine can and cannot build, per building block** (ledger #49) | [`analysis/COVERAGE.md`](analysis/COVERAGE.md), blocks in [`knowledge/coverage/building_blocks.yaml`](knowledge/coverage/building_blocks.yaml) |
| Free synthetic tests: hundreds of known-answer pieces, per-block accuracy | [`analysis/SYNTH_RESULTS.md`](analysis/SYNTH_RESULTS.md), code `engine/synth.py` |
| The fixed hard benchmark and its one-time Tripo budget; the Tripo cache | [`analysis/BENCHMARK_POLICY.md`](analysis/BENCHMARK_POLICY.md), `engine/tripo_cache.py` (release `tripo-cache`) |
| The web app (Phase 5): run, deploy, secrets, engine contract | [`web/README.md`](web/README.md), [`web/ENV.md`](web/ENV.md), [`web/ENGINE_CONTRACT.md`](web/ENGINE_CONTRACT.md) |
| **The LAUNCH GATE** (ledger #50, #54): zero failures on the stratified hard benchmark + a fresh set, and part C: at least as good as the designer at high-jewelry house level (blind A/B); current numbers | [`analysis/LAUNCH_GATE.md`](analysis/LAUNCH_GATE.md), [`analysis/launch_gate/RESULTS.md`](analysis/launch_gate/RESULTS.md), [`analysis/launch_gate/PART_C.md`](analysis/launch_gate/PART_C.md), workflow `launch-gate` |
| Raw per-group measurements | `analysis/A1_…` to `analysis/E_…` / `notes.md` |

## How the engine works (target design)

1. **Understand** the photo into a structured design spec: piece type, motifs, stones, settings, shank style.
2. **Recommend** every hidden dimension and stone size from `CONVENTIONS.md`.
3. **Optional variations** that keep the concept (pattern, engraving, stones), shown as concept images first.
4. **Visible form** from **Tripo** image-to-3D (the chosen engine).
5. **Exact construction** in code:
   - CadQuery: the shank at the ordered size, stone seats, prongs, bails
   - manifold3d: booleans with the AI mesh
6. **Repair and checks:**
   - watertight, wall thickness at the designers' minimums
   - ring size ±0.05 mm, clearances, weight
7. **Photoreal renders** of the actual model (Blender Cycles), then user approval.
8. **Deliver** STL + 3DM + spec sheet.

## Status (2026-10-26, 10:10 UTC)

- ✅ **Designer files analysed.** 50 training STLs were analysed by 6 analysts, then independently re-measured
  (13 claims confirmed, 9 range-corrected, 3 wrong, all fixed).
- ✅ **Photo→STL decoding.** 29 of 29 training pairs decoded (`analysis/pairs/`).
- ✅ **Phase 0: Tripo quality ceiling on the 7 sealed blind photos.** Rings: form right at ~1 mm, fine detail not
  (`analysis/PHASE0_RESULTS.md`).
- ✅ **Phase 0b: clean Tripo input.** Preprocessing + `enable_image_autofix` removed the floor sheets: ring
  chamfer 0.60 → 0.39 mm, judge 4/4 rings MATCH (`analysis/PHASE0B_RESULTS.md`).
- 🔄 **Phase 3: end-to-end ring job** (`engine/job.py`, Actions → `job`): photo + size + karat + weight version +
  stone type → STL, 3DM, spec sheet, renders, `job_report.json`. Blind test on H1/H2/H3/H6: ID exact 4/4, castable
  4/4, design MATCH 3/4. Weight within ±20 % is now **3/4** (was 2/4) after #127: a stone-body seat for every centre
  cut and an open gallery under the head (#81's done-criteria met). The PLAN exit asks for 4/4, so it is **not met** yet. Step 12 calls `render.render_job` (Blender Cycles, karat gold) where Blender is
  installed (#83: 9/9 complex designs pass the render gate).
- ✅ **Phase 1: deterministic core.** Modules and the integration are merged (#39, #112). Exit test
  (`analysis/PHASE1_EXIT.md`, 46 unique designer files, run 39477942940): **46/46 pass**, 0 crashes, 0 castability
  FAILs, every output watertight, every ring resize within 0.012 mm (108 resizes over 27 rings). The last fixes were
  the StarkHouse false split and an OOM in the touching test (#163).
  - ✅ Repair adds no defects to proven files (#109, #105): closed surfaces with touching edges are accepted without
    a voxel remesh, and decimation is genus-guarded (keeps shells, genus and volume). The refreshed castability
    reports for 011, EE1, dragon and 91 are merged (#130).
  - ✅ Castability proven floors (#80, #66): **0 of 47** designer files FAIL as shipped (4 PASS, 43 WARN, each WARN
    naming its feature class and the proven reference file). All 7 raw Tripo GLBs still FAIL. The feeder count is the
    median over 9 grid offsets, so it no longer depends on the pose.
  - ✅ Resize keeps the ring one solid (#107, #88): `shank.solid_bodies`, and `resize_exact` raises `DetachedError` if
    the body count grows. Sculpted synth cases build **54/54** (was 53/54).
  - ✅ `engine/repair.py`: all 7 raw Tripo meshes → watertight (`analysis/REPAIR_RESULTS.md`).
  - ✅ `engine/shank.py`: Ring021, ADCAD-323 and rg154 resized to US 5/7/9/12; ID error ≤ +0.010 mm
    (target ±0.05), head unchanged (`analysis/SHANK_RESULTS.md`).
  - ✅ Open and non-circular shanks (#70, `analysis/OPEN_SHANKS.md`): `shank.resize_shank` sizes bypass, coil,
    between-the-finger, toi-et-moi, split, double band and open cuffs with every head and terminal rigid and the
    gap kept. 62/62 resizes (B190/B193, R46, CB01/02/03/09/21, 7 synthetic families; US 5/7/9/12, cuffs by wrist)
    within ±0.005 mm, 0 Tripo credits. Part 2 (#176): wide rigid figures no longer float (CB01 at US 12: gap
    1.837 → 0.003 mm; CB03 ≤ 0.31 mm at US 5–12, ID exact ≤ 0.0033 mm), a true two-bore resize (both bores within
    0.0003 mm) and a 0.9 mm sizing liner for body-as-shank figures (CB05 tiger, new style `shank.figure`).
    A figure is never scaled above the order (#192): this fixes CB09's castability FAIL at US 5.
  - ✅ `engine/seats.py` + stone-policy parameters: cups, cones, holes and prongs within 0.01–0.06 mm of the
    designer (`analysis/SEATS_RESULTS.md`).
  - ✅ `engine/castability.py`: 0 of 47 proven designer files fail because of a wrong check; 7/7 raw Tripo
    GLBs fail (`analysis/CASTABILITY_CALIBRATION.md`).
  - ✅ `engine/export.py`: metal STL + Rhino 3DM (mm, layers) + spec sheet (`analysis/EXPORT_FORMAT.md`).
    Karat-aware weights, spec sheet and file naming from `engine_defaults.yaml` (#52); optional per-printer
    profile, pixel check and STEP/IGES on request (`engine/printers.py`, #60).
  - ✅ `engine/karat.py` + castability `SOFT_KARAT` (#58): karat-aware minimums for soft 21k/22k; at 22k on the 47
    designer files 0 verdicts moved, 15 files flagged SOFT_KARAT.
  - ✅ `engine/pipeline.py` + crash-isolated `phase1` exit runner (#39); exact resize from the measured ID (#92) and
    the 03.stl segfault guard (#93) came with it.
  - ✅ Builders for blocks that only synth composed (#110, #90): `seats.py` channel, bar (fivestone), tension (refused
    in 21k/22k and below Mohs 9) and signet-table heads; `make_shank(section=...)` D, knife-edge, euro and
    comfort-fit profiles with the ID kept exact. Synth now calls these builders.
  - ✅ `engine/units.py` (#102): mm vs cm from the mean wall 2V/A, so a mm stud under 8 mm is no longer read as cm
    (`analysis/UNITS.md`).
  - ✅ Pavé face budget (#101): melee tessellation + decimation keep pavé fields under 500 k faces (a 160-stone field
    went from 3.6 M to 226 k triangles).
  - ✅ Bangle and cuff openings measured (#106, #86): `shank.measure_id` takes an ID window (ring 10–30 mm, bangle
    40–85 mm) and `measure_inner` fits the inner ellipse, so oval bangles and cuffs are size-checked across the gap
    (EE oval 60.3 × 50.8 within 0.15 mm; a round 58 mm bangle exact).
  - ✅ `seats.halo_head` (#100): the centre in its own raised prong head over a beaded halo plate, nothing shared
    (built the way rg168 is). Gems ≤ 6 % buried (was 17–24 % with `cluster_head`); on the 19 synth `head.halo` cases
    build went from 0/19 to 19/19 after the fusing-gap fix. Synth now builds `head.halo` with it (#170): 19/19 halo cases pass every stage, worst gem 4.8 % in metal; #84 is done.
- ✅ **Phase 4: non-ring categories** (#51, `analysis/PHASE4_RESULTS.md`): `engine/findings.py`, `bracelet.py`,
  `pendant.py`, `earring.py` (bails, jump rings, posts, hooks, hinges, box clasps, line bracelets, station bars,
  bangles, pairs). Blind H4/H5/H7 on cast parts: shape score 0.65–0.85 (small H5 butterflies 0.97), H5 has exactly
  the designer's 3 cast parts; H7's lattice came out 0.06–0.25 mm. Since #73 it is enforced to the designer gauges (below).
- ✅ **Lattice, filigree and repeated segments castable at the designers' gauges** (#73,
  `analysis/LATTICE_CASTABLE.md`): `engine/lattice.py` gauge enforcement on the AI's own skeleton (infill 0.28, outline
  0.62), a thin-spot pad on castability's thickness field, body bridging and neck widening. On all 6 lattice/filigree/
  repeated-segment pieces (H7, CB02, CB03, CB09, CB11, CB18): castable (PASS/WARN), thickness PASS, the judge verdict
  unchanged, and the surface moves by a mean of 0.04–0.05 mm. H7 has 0 mm² under 0.18 (was 79.8); CB02 flow FAIL → WARN
  (22 → 16 feeders). On the designers' own filigree, thinned to 0.12, the infill comes back at their 0.287 peak.
  Items 3–4 (#187): openwork dome regeneration on a fitted, photo-sized envelope takes CB11 from **PARTIAL (2.70) to
  MATCH (3.20)**, castability WARN with nothing under 0.18 mm, plus stacked petal layers (`engine/petals.py`).
  CB09 lotus rebuilt on the AI mesh (#190, #207): flower fit in its own plane, pavé per blade, a six-claw centre
  ringed by bezels. Judge **PARTIAL (2.70) → MATCH (3.30)**, silhouette IoU 0.779 → 0.805 in the bore frame, 76 stones
  / 67 seat pits, castability WARN (flow only) with thickness pass, one body, 18k 10.12 g. Left: graduated pavé, a
  larger centre, pavé on the leaves.
- ✅ **Multi-part, articulated and paired pieces** (#68, #118, `engine/parts.py`, `analysis/MULTIPART.md`): copies found
  and split (one generation per pair), the AI mesh segmented at its necks, `DesignSpec.parts`, engineered links,
  drops and hinged cluster links on real findings (every joint ≥ 0.3), the parts laid out flat, pairs mirrored. All 5
  multi-part bench pieces: separate castings, castability WARN (never FAIL), 0 fusing pairs. Judge: CB18 and CB16
  MATCH (CB16 was DIFFERENT; its face is set from the reading: bezel eyes, onyx nose cell, `parts.face_features`);
  CB17 (was DIFFERENT; head turned to the front, face set, a mirrored facing pair) and CB10/CB23 PARTIAL. #68's
  acceptance is met (merged in #118); the residuals are in the sculpt, not the part system (`MULTIPART.md` §5).
- ✅ **Self-verification** (ledger #49, #59): `engine/verify.py` gate (7 checks, re-measured, "could not verify" =
  fail), `engine/retry.py` ladder, regression suite (`engine/regression.py`).
- 🔄 **No customer-facing failure + LAUNCH GATE** (ledger #50, #57, merged in #120): `needs_attention` became an internal
  escalation (Tripo multiview, region rebuilds, alternative recipes, split into parts: `engine/escalate.py`); the
  customer sees "your design is being finalized" plus an ETA and pays only for verified files. Launch gate
  (`analysis/LAUNCH_GATE.md`, workflow `launch-gate`). First run (`analysis/launch_gate/RESULTS.md`): **FAIL**.
  Part A has 0 of 49 passing: 17 ran and escalated, and 32 have no cached mesh yet. Part B is not assembled. The
  biggest blockers were the missing meshes, then weight (fails on all 10 rings that build, #81), then non-ring jobs
  (#90). **Run 5** (#180, #177, final rows in #212): 21 meshes were generated (760
  credits, release `gate-meshes`), so 38 of 49 designs are runnable. Part A: **11 pass, 27 escalated, 11 not
  runnable** (run 3: 0 passes); the verdict is still FAIL. The CB04/CB08 MemoryError is fixed (#212): a missed bore
  now fails fast in `job.step_canonicalise` (scale guard 0.25–4×) instead of scaling the ring to 20 m.
  Weight now fails only CB03. Blockers, largest first: non-ring pieces cannot be built (12 designs, #208; fixed by #216: all 12 now reach a typed outcome), no photo
  or reading (11, #181), the delivered ring is not watertight (5) and the bore finder misses sculpted rings (3, #209),
  then CB01/CB11/CB13 form, CB02 castability and H6 princess seat.
  **Part C** (ledger #54, #198, #196, `analysis/launch_gate/PART_C.md`): blind engine-vs-designer A/B at
  high-jewelry house level, with `engine/finish_metrics.py` (calibrated: 40/40 designer files at the house bar) and
  `engine/ab_judge.py`. First run on 11 ring pairs: **FAIL**, the designer file is preferred for the factory on 11/11.
  Engine not worse on surface 0/11 and render 0/11; the biggest gaps are rippled surfaces (#197) and missing stones
  (#194).
- ✅ **Generalisation without Tripo spend** (ledger #49, merged in #61):
  - 36 building blocks (`knowledge/coverage/building_blocks.yaml`).
  - 320 free synthetic cases covering all 140 block pairs (`engine/synth.py`). Results:
    build 286/320, recommend 293/293, repair 320/320, castability 319/320 with 0 planted defects missed,
    judge 259/320 (`analysis/SYNTH_RESULTS.md`, `analysis/COVERAGE.md`).
  - Tripo cache: 15 paid outputs backfilled (`engine/tripo_cache.py`, release `tripo-cache`).
  - Fixed 49-design benchmark: 1,800 credits once (`analysis/BENCHMARK_POLICY.md`).
  - Gaps found, each a follow-up issue: halo #84, bangle sizing #86, judge #87, resize on thin shanks #88,
    builders #90, pavé counting #91.
- ✅ **Complex-design benchmark** (ledger #48, `analysis/COMPLEX_BENCHMARK.md`): 20 photos at mermaid level or
  harder, 12 generated (480 credits). Form: judge 6 MATCH / 4 PARTIAL / 2 DIFFERENT; castability 1 PASS / 8 WARN /
  3 FAIL; 0 of 9 stone pieces have seats. 9 ranked engine gaps → issues #67–#78.
- ✅ **Mirror symmetry** (#165, #129, `analysis/SYMMETRY.md`): `engine/symmetry.py` finds the AI mesh's mirror plane
  (for rings, through the finger axis) and, when the photo reading says the design is symmetric, mirror-averages it
  (job step 7b). A no-harm guard keeps the average only if volume moves ≤ 6 % and ≤ 1 % of the surface is lost.
- ✅ **Sculpted figures lightened like a designer** (#123, #77, `analysis/SCULPT_LIGHTENING.md`): `engine/sculpt.py`
  open-back scoop, vented reverse hollowing and a solid sizing segment, each version gated by castability. Lightest
  versions remove 25–62 % where it is safe (CB05 tiger 39.7 %, CB16 pendant 61.7 %, dragon 41.7 %); every recommended
  version is flow WARN, never FAIL.
- ✅ **Fine detail below 0.5 mm** (#76, `analysis/FINE_DETAIL.md`): `engine/surface_detail.py` rebuilds lettering,
  intaglio and relief engraving on the face from the photo + the AI's soft relief (monoline lettering, stroke ≥ 0.25,
  webs ≥ cut depth, ≥ 0.9 under the cut). CB13 now reads SECRET / DOORS (details 2 → 3, judge match), CB14 and CB08
  details 3, castability unchanged (WARN = WARN). Rg112 calibration: precision 0.99 / recall 0.91, depth 0.50 = designer.
  40 of 80 credits (CB14, cached). Part 2 (#182): one cap height per reading and an OCR round trip that checks the cut
  letters are the right ones. CB08's monogram was measured: its walls already read as a step, so it is kept as
  generated. Part 3 (#211, #221, FINE_DETAIL §8–§11): a cleaned lettering fit (`letter_mask` drops frame bars and
  motif strokes, splits hairlines, rejoins broken words by the word's length, then a centre-line score sizes the
  word). Stark: P 0.869 / R 0.796 (Dice 0.831 / 0.779), WINTER / FELL read back. CB13: SECRET 1.16 / DOORS 1.10 inside
  their ribbons (Dice ran SECRET into the crowns), worst glyph IoU 0.809 (Dice 0.675), castability unchanged. #76 done.
- ✅ **Phase 3b renders** (#79, `analysis/RENDER_RESULTS.md`): `engine/render.py` + `render/scene.py`, Blender
  Cycles on GitHub Actions, rendered from the same mesh that goes into the STL and scored by the render-quality gate.
  6/11 designer designs pass at catalogue quality, 48/83 views; release `renders-examples-v1`.
  Calibrated render judge (#63, `engine/render_judge.py`, `analysis/RENDER_JUDGE_CALIBRATION.md`): 18/18 designer
  renders CATALOGUE, 0/36 degraded copies CATALOGUE. **The Phase 3b exit is met** (#166, #162): **5/5** complex gold
  designs (mermaid, panther, dragon signet, key pendant, drop earring; 18k/21k/22k) at CATALOGUE, after yellow-gold
  colour, depth, hue and sharpening fixes. The render judge is now in `render_job`'s per-view gate: a REJECTed view
  is never offered.
- ✅ **Complex construction** (ledger #48, #95, `analysis/COMPLEX_CONSTRUCTION.md`): `engine/surface_pave.py` (pavé
  on any sculpted region; on the melted a1 dome, 60 stones against the designer's 55–60, hole 0.45, skin 0.6),
  `engine/lattice.py` (openwork, lattice and filigree at the CONVENTIONS gauges; TAKIM 6 R strips 0.31 against the
  designer's 0.29) and the Tripo multiview route (single image stays the default). Finding the region automatically on
  the AI mesh is still open (#67, #73).
- ✅ **Judges:** `engine/judge.py` rubric v2 + third blind round (#29, `analysis/JUDGE_RUBRIC_V2.md`): 83/87
  binary, 1/58 false MATCH (a laid-flat bracelet); 75/76 on non-laid-flat sheets. An independent blind replication
  (round 3b, #97) agrees with inter-judge κ 0.90.
  - **Rubric v3 on complex pieces** (#78, #96, #87, `analysis/JUDGE_COMPLEX.md`). Two blind rounds of 138 sheets:
    **0/90 false MATCH**, including 32 complex same-family pairs from bench-complex-v1; matched 27/29; κ 0.90.
  - New in v3: legibility and brand-signature gates, a two-deviation rule, laid-flat part close-ups, and a seat
    check that must agree before a laid-flat MATCH.
  - Without vision, every feature signal must agree, and setting types, techniques and stone count are vetoes.
    Synth judge 259 → 320/320.
  - Open bores now classify tension, bypass and cuff shanks; bangles no longer read as rings.
  - Laid-flat pieces (#174, #96): part types also need the same top-view shape, and long parts get a tilted end
    detail. Blind rounds: **3/3** laid-flat matched pairs MATCH, 0 laid-flat negatives MATCH; training matched pairs
    29/29.
  - Pavé seat floor check (#188, #78 done, `analysis/JUDGE_COMPLEX.md` §8): `judge.pave_seat_layout` measures seat
    pits on rings and sculpted pieces; fewer than ⅓ of the read pavé stones measured caps a MATCH at PARTIAL. Synth
    53/53 MATCH, 5/6 designer pavé readings MATCH (pavedome PARTIAL), 0/59 known-good models vetoed; uncut Tripo pavé
    meshes 0/8 MATCH, so it catches missing seats.
- ✅ **Stones, inlays and hidden sides** (#69, #75; PR #116, `analysis/INLAYS_HIDDEN_SIDES.md`):
  - `engine/inlays.py`: eye and cabochon bezels, shaped prong seats, and champlevé cells 0.5 deep with walls
    ≥ 0.45. They come from the photo + DesignSpec; the inlay material goes on the 3DM `Inlays` layer.
  - `engine/hidden_sides.py`: a coverage map, a convention shank for hidden or missing shanks, bilateral mirror
    completion, and multiview fusion. Everything inferred is marked so.
  - `engine/photo_map.py`: the photo-matched pose, with roll searched to ±90°.
  - Bench: holders are correct on 5 of 8 stone/inlay pieces (CB13 groove: one closed cell fitted to the table edge);
    off-angle photos 4/5 MATCH (CB08 shank inferred);
    castability never regresses. 180 credits.
  - Residuals (#193, PR #219, `analysis/INLAY_RESIDUALS.md`, 0 Tripo credits): CB03 now gets both sapphire eye
    bezels and the nose seat (not facet glints); CB21 gets its far eye inferred from the head's own mirror plane;
    the CB17 pair is split into its two earrings (photo IoU 0.41 → 0.80 / 0.76), with both eyes and the onyx and
    lacquer cells on each copy. Castability WARN → WARN on all three.
- ✅ **House-level finish on Tripo-kept regions** (#197, ledger #52/#54, PR #206, `analysis/FINISH_RESULTS.md`):
  `engine/finish.py` (mirror polish, re-cut edges, even beads, guarded symmetry). On CB05, the mermaid, the panther
  and the dragon: surface noise 1.5–1.9 → 0.33–0.48 µm (designer p90 0.35), edges crisper (CB05 0.182 → 0.139 mm),
  castability and design unchanged (judge MATCH 0.97–0.98 vs input). 3 of 4 now grade house level; the dragon does
  not (Tripo fused its two rings, so symmetry was refused).
- ✅ **Photo-quality gate** (ledger #50, #65, `analysis/PHOTO_GATE.md`): `engine/photo_gate.py`, the only allowed
  decline. Resolution, sharpness, exposure, single piece and framing; no check looks at design complexity, and every
  fail asks for a better photo in plain language.
- ✅ **Stone types** (ledger #43): `engine/stone_policy.py`, cast-in-place vs set after casting
  (`analysis/STONE_TYPES.md`).
- ✅ **Expert knowledge:** sizing/findings, metals/casting, gems/settings, bench setting, CAD workflow, design
  vocabulary, gold production for factories worldwide, stone types (`knowledge/expert/`).
- ✅ **Phase 3c variations: exit met** (`engine/variations.py`, #47, #121).
  - 9/10 test designs keep the concept and are castable (round 1: 5/10); 11/13 with 3 complex/brand designs.
  - A vision judge filters every concept image before it is shown.
  - Grammar family locks, a model choice per edit, and build routes (colour edits reuse the source's 3D).
  - Details: `analysis/VARIATIONS_RESULTS.md`.
- ✅ **Weight versions** (`engine/lighten.py`, `engine/weight.py`, #41): "recommended" and "lightest possible" per
  karat (18/21/22/14k), every version gated by castability. On 40 designer files × 4 karats there are 0
  castability regressions. Solid builds save 12–18 % in 18k, and the dragon 41 %. The photo estimate is ±36 %
  (median, rings); exact grams come from the mesh (`analysis/WEIGHT_VARIANTS.md`). The full-res 2.38 M-face
  sunflower (#186, #185) no longer reads a false castability FAIL ("no closed solid" after the 10 µm weld): 18k
  4.21 g, 21k 4.64 g, 22k 4.84 g, 14k 3.55 g, WARN at every version, 0 regressions.
- ✅ **Phase 2 understanding + recommendation** merged (#30; `engine/design_spec.py`, `understand.py`, `recommend.py`):
  - Two independent blind readers of the 29 training photos: piece type 100 %/100 %, stone count 80 %/84 %,
    setting type 78 %/70 % (target ≥ 90 %).
  - Rubric v4 (#111, #98: the setting family is decided by what holds the girdle; a seat measured on the AI mesh
    replaces the photo stone size), scored blind on 24 fresh pieces: piece type **24/24**, setting type **23/23**
    (target met), stone count within ±10 % **13/16** (81 %), so the exit was not met on counts.
  - Rubric v5 (#98, PR #172: a short single row keeps the eye count), scored blind on 24 more fresh pieces: piece
    type **24/24**, stone count **18/18**, setting type **23/23**. **The Phase 2 exit is met** on synthetic pieces
    (caveats in `UNDERSTANDING_CALIBRATION.md` §11.4/§12.4).
  - Large pavé fields (#178, #173): the overshoot came from the reading (melee read 25–45 % small), not the pitch
    model. Rubric v6 counts the grid (rows × stones per row). Blind round v6 on 16 fresh pavé pieces: **15/15** large
    fields within ±20 % (12 exact; 10/15 under the v5 rule), setting and piece type 16/16 (§13).
  - Every recommended dimension names its rule and source (`analysis/UNDERSTANDING_CALIBRATION.md`).
- 🔄 **In progress:** recognize-and-rebuild + stones in every render (draft PR #199, #194, ledger #52–#54, top
  priority), freeform pavé flow on CB21/CB16 (#326, #67; feeder attribution #344).
  Merged since the last status:
  - **CB21's flow hot spots attributed** (#344, #67, `analysis/COMPLEX_SEATS.md` §7): `complex_seats.hot_spot_owners`
    sorts each hot-spot feeder into the form, a pavé field or off-field. CB21 (cached mesh, 0 credits): 33 feeders
    (limit 21.85) = 4 the form's own cuff ends, 12 the head core, 17 lone plate nodes on the two arms; the seats
    add 26. At least 12 must go: next a solid feed path along each arm's midline, then the head core.
  - **The section fit never thins a band below its floor** (#342, #138, gate designs scrollband and H2):
    `shank.layered_heights` / `layer_runs` / `fit_kt_floor` keep the metal up to castability's warn floors (1.0 mm
    wall, 0.3 mm relief) and fit only what stands above them. Scrollband (cached mesh, 0 credits): solid shank
    0.874 → 1.431 mm, 8.32 g 18k (designer 7.92).
  - **Renders at Matrix Gold / Rhino quality: the render library** (#302, #296, track R, ledger #58/#60,
    `analysis/RENDER_LIBRARY.md`): gold F0 from the measured CIELAB of 14–22k yellow, 18k rose and white gold;
    per-channel gem IOR from n_D + Abbe for 14 stone types; a painted light-tent studio with a real sweep and
    contact shadow; `agx_gold` keeps 18k chroma (saturation 0.34 → 0.55). Studio `matrix` is now the default.
    Proof run: all 6 designs pass in both options, no empty seat (mermaid 101/101 stones). The Matrix bar is
    **not calibrated** yet (0 of 9 reference pages gave a usable render), so its look bounds are advisories; #340.
  - **The job's render step reads both render options** (#347, #346, ledger #53): since #302 every
    Blender-rendered job crashed in `step_render` (`KeyError: 'metal'`). The step now passes only when both the
    with-stones and metal-only sets are catalogue; `verify` judges all of them (matrix renders by `render_job`'s own
    per-view bar), and the contract publishes the metal-only set as `renders_metal_only`. Pavedome's render step
    runs (2 × 2 options × 8 views, every matrix look metric passes); it still escalates on preview size and 3 seat
    misreads, #348 (draft #349).
  - **Off-centre open backs by a side wall** (#336, #67, ledger #43, `analysis/COMPLEX_SEATS.md` §7): CB21
    field 1 open seats 29 → 41, skin median 1.55 → 0.88 mm, no measured seat problems on either field; the
    castability guard re-runs after the plate rounds. CB21 still FAILs flow at 33 feeders (limit 21.85).
  - **An unsure reading is re-read before any Tripo spend** (#341, #337, ledger #50,
    `analysis/UNDERSTANDING_CALIBRATION.md` §14–§15): the DesignSpec carries per-field confidence; below
    `READ_CONFIDENCE_MIN` 0.6 (8 of the 11 calibration readings below it were wrong) the job re-reads with the
    customer's extra views, then a multiview reading, else escalates with reason `reading`, 0 credits.
    Coloured stones the photo misses are now found as plates on the mesh and seated (`engine/baked_stones.py`:
    synthetic band 3/3 seated, `check_stone_seats` pass). W2 is not fixed: its cluster is one melted dome (#343).
  - **A failed reading escalates before any Tripo spend** (#335, #285, ledger #50): when `understand` leaves no
    DesignSpec (an invalid reading or a missing reader), the job ends `escalated` before `image_to_3d`, with only
    `input/` and `job_report.json` in the folder; `retry._reading_failed` stops the ladder (0 Tripo calls, no
    charge). Low-confidence readings and Tripo-baked stones moved to #337.
  - **Detail graded per region** (#338, #280, ledger #57, `analysis/DETAIL_RESULTS.md` §8):
    `detail_metrics.measure(regions=…)` grades the Tripo-kept sculpt apart from its CAD, so dense beads can't hide a
    coarse sculpt. CB17's paved head, repaired from the GLB at the deliverable budget: chord p95 5.84 → 1.64 µm,
    detail edge 0.137 → 0.067 mm, printer and designer floor **fail → pass**. The boolean seams round the seats
    still fail (14.6 µm, 40°); that is the finish step, #312.
  - **Whole-ring rebuilds skip fitting the Tripo band** (#331, #282, `analysis/JOB_SPEED.md`): when a region
    (bypass, bar ring, pavé dome) rebuilds the whole ring, `job.ring_geometry` records the shank step as n/a
    (`escalate.replaces_ring`); if the region then rebuilds nothing, it re-runs from a fitted band. N4 gate run
    676.0 → 463.6 s (−31 %); fivestone and pavedome output identical. Channel bands keep their fitted band.
  - **A flow FAIL closes no pavé back** (#330, #67, `analysis/COMPLEX_SEATS.md` §7): closing backs near hot spots
    never lowered the feeders (CB21 33 → 32, 30 → 34; CB16 40 → 41) but pushed the melee skin median out of the
    designers' 0.55–0.95 (1.72, 1.69, 1.35). The castability guard now closes backs only near located FAILs (thin
    webs and walls, fusing gaps); `_scoop_guard` answers flow. CB21: field 1 skin 1.69 → 1.55, still out of range
    from its blind seats on thick metal; flow still fails. Next: thin the metal under field 1's blind seats.
  - **CB16's pavé field kept through the pre-hollow** (#326, #67, `analysis/COMPLEX_SEATS.md`): `open_back`'s
    boolean re-triangulates the visible surface, so `_remap_fields` lost the field label (0 melee placed). A new
    face now takes the label of the old triangle it lies on (`_faces_on`): field 661 of 663 mm², 164 melee set.
    CB16 still fails flow (41 hot-spot feeders, limit 21.85; `core_scoop` finds no concealed line of sight), so it
    now escalates instead of passing with no pavé. Next: locate the 42 hot spots (hollow rails, rods or fused drops).
  - **CB21 core scoop** (#324, #67, `analysis/COMPLEX_SEATS.md` §7): `complex_seats.core_scoop` opens a local back
    within 6 mm of the hot spots the seats added, kept by `_scoop_guard` only if it adds no FAIL. CB21 hot-spot
    feeders 32 → 27 (limit 21.85), so CB21 still fails flow; removing more metal does not help. Next: solid feed paths
    between the seat rows, or per-field hot-spot attribution.
  - **CB21's flow failure after pavé diagnosed** (#322, #67, `analysis/COMPLEX_SEATS.md` §7): the cause is the
    head's thick core (2–5.5 mm) ringed by a perforated pavé plate, not the open backs (closing all 223 removes 7 of
    26 new feeders). Feed rails were tried (35 → 29 feeders) and withdrawn. Next: a local core scoop (#324, above).
  - **Mermaid delivers on the launch gate** (#270, #135, #142): its recorded judgment (MATCH 3.70) and a pavé-seat
    region rebuild (60 stones laid, ID 17.322, 14.55 g, castability WARN); H6 delivered at attempt 1 (head.prong).
  - **FULL-CAD track D: sculpt** (#299, #291): `engine/cad/sculpt.py`, crease-aware Catmull-Clark, clean volume and
    cage fit, relief from the plan's zones (imbricated scales, strands); CI self-checks also run `engine/cad/test_*.py`.
  - **Seat detector made safe and calibrated** (#316, #113): set stones are sized from a clean crown, never the
    saturated bump width (fivestone, rg154 no longer pulled up); a pavé field sizes only a pavé-like group (≥ 10 stones).
  - **Blind photo sparkle no longer erases visible pavé** (#319, #67): `SPARKLE_BLIND = 0.10`, calibrated on the 8
    bench-complex pieces and mermaid; mermaid's 150 read stones now reach `complex_seats.build`.
  - **Inlay texture crash fixed** (#317, #141): `job.step_texture` unpacks inlay cells as `(name, solid, info)`, so
    enamel/onyx designs (CB13) no longer crash the texture step.
  - **Production detail** (#305, #280, ledger #57): `engine/detail_metrics.py` (faces/mm², chord error, detail edge,
    resolvable feature) calibrated on the designer STLs. Deliverables are never decimated: the light STL is gone, and
    export refuses above 5 M faces / 250 MB instead of decimating. The face budgets in repair, symmetry, seats and
    parts rose to 3 M (above 011.stl's 2.28 M). The CAD tessellation standard is chord ≤ 5 µm and ≤ 5°: the designer
    pavé dome's chord p95 went from 3.09 to 1.00 µm and its detail edge from 0.056 to 0.026 mm. Launch gate part C
    gained the axis `detail` (`analysis/DETAIL_RESULTS.md`).
  - **FULL-CAD track B: heads and settings library** (#309, #289, `engine/cad/heads.py`): a 27-variant catalogue
    with pavé bands and eternity on the band's radial normals (`analysis/CAD_HEADS.md`).
  - **CB13's lettering rebuilt from the photo in the customer job** (#284, #135, `engine/fine_detail.py`): the new
    job step `fine_detail` rebuilds the reading's lettering and intaglio layers. The rebuild is kept only when it is
    one closed body, every word reads back, the bore holds and castability is no worse. SECRET / DOORS read back
    glyph by glyph, the judge gives **MATCH 3.6**, and CB13 delivers on attempt 1 with every check green.
  - **Bar rings rebuilt as clean CAD** (#276, #241, `engine/bar_ring.py`): new escalation region `bar_ring` builds a
    bar ring on the main path: the band by `make_shank` at the exact ID with the reading's profile (D, with optional
    shallow-dome sides and inside dome) and `seats.bar_head` from the designer recipe. The stone row steps down the
    calibrated melee sizes until the bar fits the Tripo bar (fivestone: 5 × 1.6 mm, bar 11.4 mm; designer 1.5, 10.7),
    the bar ends drop into the band on shoulders, and a bar longer than 0.95 × the finger is refused. Fivestone is
    judged **MATCH** with 5 seated gems in one solid (partial gate run 17).
  - **Halo stones seated round the cut centre** (#303, #144, `analysis/SHANK_THIN.md`): `job._halo_seats` seats a
    read halo row (round melee, 6 or more) on a ring round the centre, kept only when the piece stays one closed
    solid and no thinner. rg168 now **delivers** at attempt 1 (MATCH 3.55, 14 seat pits for 10 read; it escalated
    before), and ring008 (MATCH 3.80) and rg173 (MATCH 3.70) deliver too, castability WARN.
  - **Textures and crisp engraving on the clean surface** (#233, #141, #143, `analysis/TEXTURE_RESULTS.md`): new
    job step `texture` (after `inlays`, before `lighten`): hammered, florentine, rigato, bark, diamond-cut, scale and
    fur textures, V-grooves, enamel channels and scrolls, kept only when castability is no worse, never within
    0.8 mm of a stone or inlay, never on the bore, and never decimated. CB07 delivered on attempt 1 with its rigato
    rails; CB13 and CB14 keep their signet detail.
  - **FULL-CAD tracks F + H: reference fitting and design intent** (#300, #293, #295, `analysis/DESIGN_INTENT.md`):
    `engine/cad/fit.py` measures the Tripo sketch (band every 5°, head, wires, stones incl. melted ones);
    `engine/cad/intent.py` decides each element's template and proportions from the photo, the sketch or 23 measured
    designer rings, recording why. Blind round 1 on H1/H2/H3/H6: the intent beats the raw sketch on **8/24** axes,
    ties 3 and is worse on 13 (head height and band width rules); round 2 applies those lessons.
  - **Full-CAD construction recorded** (#287, ledger #59–#61): Tripo is a reference only; every piece is built in
    CAD from exact curves and surfaces. `analysis/FULL_CAD.md` holds the contract and tracks A–H + R (#288–#296), and
    the Tripo settings A/B (up to 400 credits) is #298.
  - **FULL-CAD track E: the ornaments library as exact CAD** (#307, #292, `analysis/ORNAMENTS.md`):
    `engine/cad/ornaments.py` builds wire, rope, twisted, wheat, milgrain, granulation, C/S scrolls, filigree panels,
    leaves/petals/flowers, lattice panels and V-groove engraving as OCC solids at the designers' gauges. **25/25**
    catalogue variants are one valid solid with a watertight tessellation (`analysis/ornaments/catalogue.jpg`).
  - **CB11 lattice dome rebuilt in the customer job** (#237, #146, `analysis/LATTICE_CASTABLE.md`): escalation region
    `envelope` rebuilds an openwork dome the AI got wrong from the reading's net (`DesignSpec.net`), swept against
    the photo mask, with hidden rails over the finger. CB11 delivered: **MATCH 3.20**, ring ID 17.294 (target
    17.320), castability WARN, one watertight body, 18k 5.67 g.
  - **FULL-CAD track C: the shank and band library as exact CAD** (#306, #290): `engine/cad/shanks.py` builds plain,
    open, split, bypass, crossover, spiral, multirow and cuff shanks (flat, D, knife, euro and comfort profiles, taper,
    shoulders, pavé shanks with real seats) as OCC solids. Every style is one valid watertight body with the ID within
    **0.003 mm** at US 5/7/12; `shank.FAMILIES` gauges are floors. Still open on #290: fitting through track F, the
    track A types and the proof sheets.
  - **Seat detector + freeform seats on the complex benchmark** (#124, #113, #67, `analysis/COMPLEX_SEATS.md`):
    `engine/seat_detect.py` finds the melted stones on the AI mesh and `engine/complex_seats.py` cuts freeform pavé
    per field; both run in the job (`detect_and_seat`). Correct seats on **3/8** stone pieces (CB01, CB03, CB05), so
    #67's exit is **not met**; under ledger #59 (full CAD) seats on Tripo surfaces are no longer the delivery path.
  - **Ledger #58 recorded** (#286): renders at least as good as Matrix Gold / Rhino.
  - **Pavé dome finish: a1's low beads on small melee** (#267, #260, `analysis/PAVE_DOME.md`):
    `seats.pave_bead_height(d)` = girdle top + 0.39 × d (0.42 at 0.8 melee, as a1's beads stand 0.31 over the crown;
    flat pavé unchanged); the crown field runs over the side walls and the lattice slides to the phase that seats the
    most stones (124 → 154 crown stones at US 7). Pavedome delivered at attempt 3, MATCH 3.00, 6.93 g, castability WARN
    (flow only), 8/8 catalogue. Left: the side walls still read as clustered pavé.
  - **Pavé dome side walls as their own field** (#332, #311, `analysis/PAVE_DOME.md`, `analysis/pave_dome_walls/`):
    `pave_dome` runs the lattice up each wall in columns from the liner to the crown instead of clipping the crown's
    lattice, so the mid-wall zig-zag cluster is gone. a1's ID with 0.8 melee: wall stones 116 → 136, wall area more
    than 0.5 mm from a stone 0.058 → 0.043 (US 7: 0.076 → 0.057). The pavedome gate design delivers on the new walls;
    `retry.plan_rerender` now re-renders a metric over its ceiling darker, not brighter.
  - **Split and resized shanks at gauge on the gate designs** (#265, #139, #138): `shank.arm_gauge` and
    `profile_symmetry` check each arm that reaches the bore; `detect_sectors` keeps a head over an open gallery rigid,
    so H2's raised pavé cluster is no longer thinned as band. `engine/test_shank.py` covers split, double and
    crossover shanks at US 5 and 12: each arm's gauge, the split, one body and symmetry.
  - **`surface_pave` no longer crashes on a skipped seed region** (#268, #135): the mermaid's escalation rung hit
    `KeyError 'cover'`; the mermaid's Tripo-form judgment is now recorded, so `design_match` can pass.
  - **Figure envelope on closed shanks, with a photo guard** (#297, #275): when the photo shows the finger hole, the
    figure keeps the rise the photo shows (`job.photo_figure_rise`); on closed shanks the bore is solved together with
    the head lift (`shank.rigid_lift`). CB05 tiger: **53 → 29.8 g** recommended (accepted 3.2–31.4).
  - **A job whose reading failed is never delivered** (#304, #285): the verify gate fails `job` for a failed or
    skipped understand/recommend step, any stub step or a "module not merged" skip (W2 demo had delivered raw Tripo
    metal as "partial"). Honest n/a skips still deliver.
  - **Hollowed cuff CB22 delivered: highlight priority, measured the judge's way** (#262, #261, #251):
    `render.develop_png` steps the exposure down while the judged clip (on white, at 1024 px) is over 0.040, never
    under the luma floor, so CB22's four views land in both bands. `lighten` squares the open-back mouth, so H5's
    recommended version drops 70.27 → 41.29 g and CB22 weighs 52.93 g. `analysis/NON_RING_JOBS.md` run 5: CB22
    delivered, the other 11 unchanged; gold render gate 9/9.
  - **Cost guard** (#278, ledger #56): CI skips draft PRs and cancels superseded runs per PR; regression runs daily,
    not on every merge; the launch gate runs one design job at a time.
  - **Figurative heads on an invented bore are scaled to the designer envelope** (#274, #135,
    `analysis/FIGURE_ENVELOPE.md`): when the photo hides the finger hole, Tripo invents it, and CB04's lions stood
    1.46 × ID above the finger (designer files 0.25–0.72). `job.step_canonicalise` scales a `head.figurative` ring
    uniformly, which keeps the photo match, and the head-rigid shank resize restores the exact bore. CB04 delivers on
    attempt 1: weight **47.98 → 19.98 g** (accepted 3.4–22.4), every check green.
  - **CB01 panther: the job cuts the photo's eyes and nose and paves where the photo shows pavé** (#242, #136):
    `job.step_inlays` sets the 2 emerald marquise eyes and the onyx nose as bezels on the head's mirror plane.
    `engine/pave_extent.py` maps the photo's sparkle onto the mesh, so the 140 stones cover the crown, cheeks, muzzle
    and jaw, and the shank and terminal stay plain. Castability WARN, 12.37 g in 18k. `CB01+surface_pave` is recorded
    at 3.10, still partial: eyelid rims and the soft head modelling are left (see #136).
  - **Ledger #57 recorded** (#281): production-detail STL, with no decimation of deliverables and printer-resolution
    accuracy. The engine work is #280.
  - **Split, bypass and open rings keep their arm gauge above US 6.5** (#273, #271): `job.step_shank` fits the
    section from the mesh's own bore (`shank.nominal_scale_id`), not from the order, so the band is thinned and the
    shoulders are no longer compressed as band; `resize_shank` keeps the rigid head. New `engine/test_fit_section.py`:
    a synthetic split shank at US 5/9/12 keeps the recommended gauge (main had kt 1.0 at US 9).
  - **All workflows run on GitHub's own runners** (ledger #68): `ubuntu-latest`, 4 vCPU / 16 GB while the repo is
    public, 6 h per job, 20 jobs at once. Heavy steps run under a 13 GB memory cap, so a runaway step fails its attempt
    and not the runner.
  - **Bypass / toi-et-moi rings with jaw heads rebuilt as clean CAD** (#258, #245): escalation region `bypass`
    builds the ring from primitives at the exact ID (court wire at the karat floor, jaw heads with a girdle
    groove, a light hole, the culet 0.45 over the bore), instead of Tripo's melted jaws and broken shank. N4's
    rebuilt form is judged MATCH (4/4/4/4/3/3/4/4).
  - **CB09 lotus residuals** (#226, #223): graded pavé per blade (`surface_pave(size_at=...)`, two staggered
    stones 1.0–1.4 mm across the petal), the centre from the photo ratios and pavé on both leaves: 122 stones,
    castability WARN (flow only), judged MATCH.
  - **Pavé dome passes design_match** (#259, #247): melee sized to the read count (200 read → 0.8 mm, 202 stones),
    a1's S-wave, leaning tile ends and karat pavé rules. Gate attempt on pavedome: design_match PARTIAL → **MATCH**
    (95 seat pits; a1 itself 69), castability WARN, 18k 7.06 g (a1 at US 7: 7.01–7.06), ID and watertight pass.
  - **Factory casting reports → rule candidates** (#257, #133, Phase 6.3): `engine/field_report.py` re-checks a
    factory's report on the delivered file and proposes the floor that would have caught it; a candidate that
    would FAIL any of the 47 production-proven designer files is rejected, and no floor changes by itself.
    Each report also becomes a regression case. Web: "Report a casting problem" on a paid order.
  - **Ring delivery blockers** (#213, #209): the finger hole is found on nominal-size sculpted rings (CB09), AI
    geometry is cleared from the bore (CB05), pinched edges are sealed so the delivered STL is watertight, and a
    ring with no hole gets the convention signet shank (CB08). Gate: H2, CB07, CB14 and CB08 pass; the rest only
    fail form or weight checks. CI `self-checks` limit 45 → 75 → 110 min (#352: the suite had reached 75).
  - **Non-ring weight** (#253, #251): the open back's mouth is squared so the recommended scoop survives
    castability. H5 70.3 → **41.3 g** and CB22 70.6 → **52.9 g**, both weight pass. Left: CB22's hollowed cuff
    render bands (#261).
  - **channel_band on the main path** (#256, #254): centre-less channel eternities are rebuilt on attempt 1.
    N1 MATCH 4.00 and N3 MATCH 3.75 with no escalation, castability WARN, ID error −0.001 mm.
  Merged last hour:
  - **CB02 Serpenti whole-figure pavé** (#234, #136) and the **pavé tile dome builder** (#236, #231: pavedome
    10.60 → 7.18 g PASS, castability FAIL → WARN; design_match MATCH since #259).
  Backlog (unclaimed): W2's melted cluster (#343), pavé dome side-wall
  residuals (#311, after #332 merged), CB09 lotus residuals 2 (#279), launch-gate designs without a cached Tripo mesh (#239), plus the
  launch-gate block issues (#137, #140, #144–#161, #200–#205, #264).
- ✅ **Updates:** a digest is posted on the pinned "📣 Updates" issue from every coordinator event, at most every
  15 min (#94).
- 🔄 **Phase 5 web app** (`web/`): the full customer flow runs end to end on a mock engine with Playwright
  smoke tests in CI; it switches to the real engine (`engine.yml`, #222) once the keys in `web/ENV.md` are pasted.

## Where everything is

| What | Where |
|---|---|
| Code: Phase 0 Tripo client, scorer, measuring tool, self-checks | `tools/` |
| Workflows (GitHub's own `ubuntu-latest` runners only, ledger #68) | started by hand only (ledger #63). `ci`: every test, the required check `self-checks`; `launch-gate`: the launch decision; `engine`: customer jobs (web contract); `regression`: the hard jobs of the regression suite; `field-report`: one casting report; `tripo`: the only one that spends Tripo credits outside customer jobs; `render`: catalogue renders; `judge`: the independent photo-vs-CAD judge. About 30 older experiment workflows (phase0, bench, synth, job, …) were removed on 2026-12-22: result pages in `analysis/` that name them are records, their code is in the git history |
| Complex benchmark: 20 photos at mermaid level or harder + manifest, Tripo GLBs, evaluation | release **`bench-complex-v1`** (internal evaluation only; do not redistribute the photos) |
| Training data: designer STLs + photo/STL originals | release **`training-data-v1`** |
| Blind holdout: 7 photos + sealed targets | release **`blind-holdout-v1`**. H1–H7 are spent: no longer blind (`analysis/BLIND_HOLDOUT.md`) |
| Phase 0 outputs: Tripo GLBs, task logs, scores, overlays | release **`phase0-tripo`** |
| Photoreal renders (Blender Cycles via the `bpy` wheel): code, results, examples; karat-gold gate on complex designs (9/9) | `engine/render.py`, `render/`, `analysis/RENDER_RESULTS.md`, `analysis/render/gold_gate.py`, workflow `render.yml`, releases **`renders-examples-v1`**, **`renders-gold-v1`** |
| Every paid Tripo output, content-addressed (sha256 of photo + model + settings): never paid twice | release **`tripo-cache`** (`engine/tripo_cache.py`) |
| Secrets | GitHub repo secrets: `TRIPO_API_KEY` |

Locally: `uv sync`, then
`uv run python tools/<script>.py`. Python 3.13 is pinned, because manifold3d has no wheel for 3.15.

## Founder decisions (log)

| Date | Decision |
|---|---|
| 2026-10-20 | **Hybrid approach:** AI image-to-3D for the visible design; engineered construction for hidden parts; an exact parametric shank; automatic repair and checks |
| 2026-10-20 | **Nothing from the earlier Codex project is reused** (it ran about 2 months without a working result): no code, workflows, outputs or conclusions |
| 2026-10-20 | **Tripo** is the image-to-3D engine (sharper than the Replicate-hosted models tried earlier). Replicate is only a GPU-compute option |
| 2026-10-20 | **Users are anyone.** Outputs are a **metal STL + 3DM**, plus **variations** and **photoreal renders with approval** before production files |
| 2026-10-20 | **The training STLs are valid, production-proven designer work.** Their minimum gauges are the engine's floors, not stricter numbers of our own |
| 2026-10-20 | **Branded designs:** the engine never refuses. A flag plus a logged user acknowledgment, and legal docs; deferred until the engine works |
| 2026-10-20 | **GitHub is the source of truth;** CI runs on GitHub Actions; nothing stays on the laptop |
| 2026-10-20 | **AI models:** Claude through the Anthropic API reads the photo; Tripo makes the 3D and (via its image-to-image models) the variation concept images. No OpenRouter for now (only later, for model fallback). All geometry is deterministic code. Keys are GitHub secrets |
| 2026-10-20 | **Expert knowledge to the level of a 20-year designer:** researched per domain (gems and settings, sizing and findings, metals and casting, design vocabulary, CAD workflow) into `knowledge/expert/`. Every rule has numbers and a cited source, and is checked against the designers' STLs, which win conflicts |
| 2026-10-20 | **Work runs as parallel cloud agents** (one branch and PR each). Live progress: the pinned **📊 Live project status** issue |
| 2026-10-20 | **No test factory.** Production readiness = the designer standard + software castability analysis (calibrated so every proven designer file passes) + field feedback after launch (PLAN Phase 6) |
| 2026-10-20 | **No human judges.** Same-design, render-quality and castability verdicts come from automated judges, calibrated on the training pairs where the answer is known |
| 2026-10-20 | **AI during development runs on Claude sessions (founder's Max plan), not the API.** Their judgments and readings are recorded as data and replayed by the engine (`RecordedVisionProvider`). The Anthropic API (`AnthropicVisionProvider`) is switched on only at launch (Phase 5) |
| 2026-10-20 | **Tripo input is preprocessed** (`engine/preprocess.py`: floor/background cut, crop, square, transparent) and sent with `enable_image_autofix`. The floor sheets disappeared; mean ring chamfer 0.60 → 0.39 mm; judge 4/4 rings MATCH (`analysis/PHASE0B_RESULTS.md`) |

## Ground rules for contributors

- **Blind protocol:** `analysis/BLIND_HOLDOUT.md`. Nothing measured from a sealed designer file enters this repo, and
  `blind-holdout-v1/holdout_targets.zip` is opened only by the launch gate's `c_score` job.
- **Agents: keep your PR as a draft while working; mark it ready (`gh pr ready`) only when its done-criteria are met.** A person merges it when `self-checks` is green; nothing merges by itself.
- Every module ships with one runnable self-check (`tools/test_*.py`); the workflow `ci` finds and runs all of them (`tools/ci_shards.py`).
- Accept work only by measured numbers on real files, not by reports or receipts.
