> **Superseded by [analysis/proof_plan/README.md](analysis/proof_plan/README.md), the plan of record (ledger #79). History only.**

# AI jewelry designer: photo → variations → photoreal renders → factory-ready STL + 3DM

**Target product.** Anyone can use it: a factory, a wholesaler, or a private buyer with a screenshot of a
ring they found online. The flow:

1. **Input:** the user uploads one jewelry photo and the main size (ring size, or bracelet or chain length),
   plus the metal.
2. **Understand:** the engine works out what the piece is, as a structured design spec.
3. **Variations (optional):** the user can ask for variations that keep the concept and change the
   pattern, engraving, stones or details. Concept images are shown first.
4. **Photoreal renders:** the chosen design is built in 3D and rendered photorealistically from several
   angles. The user approves what will actually be cast.
5. **Delivery:**
   - a watertight, castable **metal STL**
   - a **3DM** (Rhino) file: metal plus placed gem solids, on clean layers
   - a factory spec sheet: size, metal, estimated weight, the stones to buy

Any factory can print, sprue, cast and set from that package without asking questions. The user never
enters dimensions: the engine recommends the stones, gauges and every hidden dimension from designer
conventions. Price: **$20 per design** (variation and render packaging decided in Phase 5).

**Legal note:** copying or varying branded designs (e.g. Cartier) can touch design rights and trademarks.
This is handled in the terms of service (the user is responsible); it is not engineered around.

Written 2026-10-20, after analysing 40+ designer STLs (`analysis/*/notes.md`, merged in
`analysis/CONVENTIONS.md`).

---

## 1. Why this plan is different from the previous attempt

Codex spent about two months trying to make an LLM author exact B-Rep CAD of the whole design, feature by
feature, under very heavy evidence and acceptance machinery. After all that, none of its seven stages had
been accepted. The approach failed at the root:
- LLMs cannot reliably write 300+ interdependent CAD operations for organic jewelry.
- No amount of verification fixes a generator that can't generate.

**This plan changes three things:**

1. **Mesh-first, not B-Rep-first.** Factories need a printable STL, not STEP. Every designer file we
   received is a mesh, and many of them are dirty (overlapping shells, debris, open seams). The bar is
   "castable and faithful", not "exact parametric CAD".
2. **AI makes only what you can see.** Image-to-3D (Tripo, Hunyuan3D, Rodin, TRELLIS) produces the visible
   form. Deterministic code makes everything that must be exact or hidden:
   - the shank and finger size
   - stone seats, prongs and pavé beads
   - wall thickness, open backs, bails and jump rings
   - repair and checks
3. **Measure against held-out reality from day one.** Seven photo+STL pairs are sealed in
   `analysis/BLIND_HOLDOUT.md`. Every milestone is scored on them with numbers, not opinions.

---

## 2. Pipeline

```
photo + size + metal
  │
  ├─1 Understand (vision LLM, Claude): piece type, view, motifs, stones (shape/count/est. size),
  │     setting types, shank style, symmetry  →  DesignSpec JSON
  ├─2 Recommend: fill every hidden dimension from CONVENTIONS rules (shank W×T, prong Ø, seat geometry,
  │     plate 0.40, beads Ø0.60, min gauges) and snap stones to standard calibrated sizes
  ├─3 Visible form: image-to-3D, 2–4 candidates (multiple providers/seeds) → pick by re-render vs photo
  ├─4 Canonicalise: scale to real mm from the spec, orient (finger axis = Y), detect symmetry and mirror-
  │     average where the design is symmetric
  ├─5 Exact construction (deterministic, parametric):
  │     • ring: cut the AI shank, generate an exact shank at the ordered size (ID from the inscribed
  │       circle), blend into the rigid head at the shoulders
  │     • stones: place standard seat cutters (cone + through-hole) and generate prongs and beads per rules
  │     • findings: bails, jump-ring eyes, ear posts (sizes from conventions)
  │     • line bracelets: repeat links to reach the ordered length (never scale them)
  ├─6 Repair: union all shells (manifold3d), weld seams, drop debris, close gaps under 0.3 mm or open them
  │     to ≥ 0.3, thicken structural parts to the minimum, open-back heavy pieces, decimate to ≤ 500k
  ├─7 Check: watertight/manifold, thickness map, ID ±0.05 mm, weight per alloy, seat/prong sanity
  ├─8 Photoreal renders of the ACTUAL model (Blender Cycles: metal + gem materials, 6–8 angles, studio
  │     light) → the user approves or asks for changes (back to 2 or 5)
  └─9 Deliver: metal STL + 3DM (rhino3dm: metal layer, gem solids in their seats, findings layer)
        + factory spec sheet PDF (size, metal, weight per alloy, stone list with sizes)

Variation loop (before step 3, optional):
  DesignSpec → edit the concept-preserving fields (pattern, engraving, stone shape/count/colour, metal
  colour, proportions within limits) → concept images from an image-editing model, several per request
  → the user picks one → the edited spec plus the chosen image continue to step 3
```

The 3DM limit: the AI-made visible surfaces are mesh in the 3DM, not editable NURBS. The exact parts
(shank, seats, findings) can be NURBS, since they come from CadQuery solids.

**Tooling:**
- **CadQuery:** exact parametric parts (shank, seat cutters, prongs, bails), built as solids and exported
  to mesh.
- **manifold3d:** booleans and union between the AI mesh and the CadQuery parts.
- **trimesh:** measuring and checks.
- **Blender (headless):** photo-matched QA renders, previews, and voxel remeshing of AI output.

Everything runs on GitHub Actions.

What deliberately stays out (the factory does it): sprue trees and print supports. Optional later: we
already measured the designer sprue rules from file 122.

---

## 2b. Full-CAD construction (ledger #59, 2026-10-21)

The job no longer uses the Tripo mesh as the piece. Every element is built in CAD; Tripo and the photo are a reference only.
Contract, tracks and owners: [analysis/FULL_CAD.md](analysis/FULL_CAD.md). This supersedes the "AI form + engineered hidden
parts" split of section 2 for everything the customer receives.

## 3. Phases, each with an exit test

> **How the engine is trusted on ANY design (ledger #49):**
> - **Building blocks:** the engine is built from a finite set of building blocks, and coverage is measured per block
>   (`analysis/COVERAGE.md`).
> - **Free synthetic tests** with known answers exercise every step except Tripo.
> - **Tripo is paid once per design** (cache), plus a small stratified hard benchmark of about 40–50 designs.
> - **Every customer job self-verifies before delivery** (judge, castability, size, weight); on failure it escalates
>   through targeted strategies until it passes. It is never delivered broken and never shown to the customer as a
>   failure (ledger #50).
> - **The only allowed rejection is photo QUALITY** (photo gate: resolution, blur, occlusion, worn or partial views),
>   with a precise request for a better or extra photo.
> - **Launch gate:** zero failures on the stratified hard benchmark and on a fresh never-seen complex set. Launch is
>   decided by this gate, not the calendar.
> - **Hard real jobs become regression tests automatically.**
>
> **Difficulty bar (founder, ledger #48):** customer photos are complex designs from any brand. The training
> mermaid ring is the MINIMUM difficulty. Every exit test must include the complex benchmark (`bench-complex-v1`):
> figurative, freeform pavé, lattice/filigree, and brand-style pieces. Passing only simple solitaires does not
> pass a phase.

### Phase 0: quality ceiling of image-to-3D (≈1 week) **← do first, it is the riskiest assumption**
- **Tripo is the image-to-3D engine** (founder decision: it is sharper than the Replicate-hosted models they
  tried). Replicate is only a GPU-compute option, e.g. for renders.
- Run the 7 holdout photos through Tripo settings: v3.1 Ultra (`geometry_quality: detailed`), v3.0,
  `enable_image_autofix`, and multiview-to-model when extra views can be generated.
- Only after generating, reveal the targets: align (ICP) and score the visible head region with
  Chamfer distance, F-score@0.2 mm and a feature checklist.
- **Exit:** pick a provider, and get an honest map of which detail survives (≈0.5 mm+ forms) and which
  must be procedural (pavé, filigree at 0.3 mm, engraving).
- Runs on a cloud worker, not the laptop: it has 16 GB of RAM and analysis already hit OOM.
- **Status:**
  - Phase 0 (`analysis/PHASE0_RESULTS.md`): ring form is right at about 1 mm; fine detail is procedural.
  - Phase 0b (`analysis/PHASE0B_RESULTS.md`): input preprocessing (`engine/preprocess.py`) plus
    `enable_image_autofix` removed the floor sheets. Ring chamfer went 0.60 → 0.39 mm and the judge rates 4/4
    rings MATCH.
  - Default Tripo input: `pre-autofix`.

### Phase 1: deterministic core on known-good meshes (≈2 weeks)
Build steps 5–7 first, using **designer STLs as stand-ins for the AI mesh** so this work is independent of
AI quality:
- `repair`: union, weld, debris, gap and thin-wall handling. Test files: 03 panther, GLBR-0013, 50/51, Stark.
- `ring_shank`: regenerate the shank at any size around a fixed head.
  - Test: resize Ring021 and ADCAD-323 from their size to US 5–12.
  - Exit criteria: ID error ≤ 0.05 mm; the head is unchanged (Hausdorff ≤ 0.01 mm outside the blend
    zone).
- `seats`: seat cutter, prongs and pavé generator from the measured ratios.
  - Example ratios: cup OD = stone, hole 0.4–0.5 × stone, prong Ø ≈ 0.38 × stone, plate 0.40,
    beads Ø0.60 at 0.65 tall.
- `checks` + report.
- `export_3dm`: metal + gem solids + findings on layers via rhino3dm.
  - Exit: the file opens in Rhino with correct units (mm) and layers.
- Every module ships with one runnable self-check (like `tools/test_measure_stl.py`).
- **Exit:** all designer rings resize correctly, and every training STL comes out watertight and castable.

### Phase 2: understanding + recommendation (≈1–2 weeks)
- DesignSpec schema and a Claude vision prompt.
- A stone-size table (standard calibrated melee 0.8–3 mm, centre stones by carat).
- A rules engine reading `CONVENTIONS.md` values.
- **Exit:** on the training photos, the spec matches the designer STL facts:
  - piece type 100%
  - stone count within ±10% for counts ≤ 20
  - setting type ≥ 90%
- **Status (2026-10-20):** built (`engine/design_spec.py`, `understand.py`, `recommend.py`). The blind readings of
  the 29 training photos score piece type 100 %, stone count 80 % and setting type 78 %, so the **exit is not met**.
  The four reading mistakes are now rubric v2, which still needs a fresh blind round. Recommended shank W×T and
  prong Ø match the designer STLs (median 0.03 / 0.05 / 0.03 mm, in-sample). See
  `analysis/UNDERSTANDING_CALIBRATION.md`.

### Phase 3: end-to-end MVP on rings (≈2–3 weeks)
- Wire steps 1–7 for rings first: most of the data and most of the demand.
- Fusion of the AI head with procedural seats and prongs: detect seat locations on the AI mesh, cut, then
  add standard prongs.
- **Blind test** on H1, H2, H3 and H6, following the founder's procedure:
  - generate,
  - then reveal,
  - then compare.
- **Exit:**
  - castable 4/4
  - ID exact
  - weight within ±20% of the designer's
  - the automated design judge (`engine/judge.py`, calibrated on the 29 training pairs) rates 3/4 as "same design"

### Phase 3b: photoreal renders + approval (≈1–2 weeks, alongside Phase 3)
- Blender Cycles scene: studio HDRI; yellow, rose and white gold, platinum and silver materials;
  diamond and colour gem materials on the placed gem solids; 6–8 fixed camera angles plus a turntable.
- Runs headless on GitHub Actions (CPU first; GPU runner if render time exceeds about 3 min per design).
- **Exit:** the automated render judge scores 5/5 test designs at "catalogue quality", calibrated against the designers' own studio renders, and the renders match
  the cast geometry (they are made from the same mesh, by construction).
- **Status (2026-10-20):** `engine/render.py` works. 6 designer designs (4 rings, a bangle, a pendant; rose and
  yellow gold, silver, platinum) pass the render-quality gate on GitHub Actions at 22–139 s per 2048 px view (CPU). The
  judge's limits for white metals, plain pieces and cast layouts are in `analysis/RENDER_RESULTS.md`.
  Karat gold (14/18/21/22k) and `render_job` (job.py step 12, web contract names): **9/9 complex designs pass** in
  karat gold on GitHub Actions: mermaid, crouched panther, dragon, the panther bracelet centre, the EE bangle, a pendant,
  a drop earring, and two rings (release `renders-gold-v1`). That gate is metric-only.
  **Calibrated render judge (#63, `analysis/RENDER_JUDGE_CALIBRATION.md`):** `engine/render_judge.py` (pre-checks
  + a 1–5 vision rubric) rates 18/18 designer studio renders CATALOGUE and 0/36 degraded copies CATALOGUE. On 5
  complex gold designs it scores **2/5 at catalogue quality** (mermaid, dragon; the other 3 are ACCEPTABLE), so the
  exit is **not met**: flat light on smooth forms, dark mirror faces and tessellation in reflections are the fixes.

### Phase 3c: understanding-driven variations (≈2 weeks)
- DesignSpec fields are split into "concept" fields (locked) and "variable" fields: pattern, engraving,
  stone shape/count/colour, metal colour, proportions within limits.
- Concept images come from an image-editing model. Several providers are evaluated the same way as
  Phase 0.
- The chosen variation re-enters the pipeline at step 3.
- **Exit:** for 10 test designs (e.g. a love-style bangle, a solitaire, a tennis bracelet), the automated design judge
  agrees that ≥ 8/10 variation sets keep the concept and are castable after the 3D steps.
- **Status (2026-10-20, round 2, #121): exit met.**
  - 9/10 test designs keep the concept and are castable (round 1: 5/10); 11/13 with 3 complex/brand designs.
  - Only judge-passed concept images are ever shown. Grammar family locks, per-model prompts
    (`banana` / `chat_image_2` / `seedream_v5`) and build routes are in place.
  - Castability is measured per build route: the source geometry, or the variation's own new Tripo mesh for
    sculpted edits (scrollband: WARN).
  - Open: stone-shape edits on small stones are withheld every time.
  - 150 credits. See `analysis/VARIATIONS_RESULTS.md`.

### Phase 4: other categories (≈3 weeks)
- Pendants and earrings: bail and jump-ring eye conventions; H5 and H7 blind.
- Line bracelets: link repeat to length, hinge/tab clearance ≥ 0.3; H4 blind.
- Filigree and lattice as procedural texture, at the gauges designers ship (0.25–0.30; see CONVENTIONS §4).
- **Status:** findings, bracelets/bangles, pendant and earring attachment built and calibrated on the designer
  files; H4/H5/H7 part-level blind check run. Results: [`analysis/PHASE4_RESULTS.md`](analysis/PHASE4_RESULTS.md).
  Procedural filigree is still open (the H7 blind check shows why it is needed).

### Phase 5: product (≈2 weeks, can overlap with Phase 4)
- Web app for anyone, not just jewellers: upload a photo; pick size and metal in plain language; review
  variations; approve the renders; pay; download the STL, 3DM and spec sheet.
- Customer choices in the web app (ledger #41–43):
  - **weight:** recommended vs lightest possible, with gram estimates for each
  - **karat:** 18k, 21k or 22k (14k rarely)
  - **stone type:** from the options the engine proposes after reading the photo (CZ, diamond, lab diamond, moissanite, coloured…)
  Each choice changes the generated files: weight via lightening, karat via minimum dimensions and weight, stone type via holders/seats and cast-in-place.
- Stripe at $20 per design. Packaging of variations and renders to be decided: included vs add-on.
- Before launch (deferred by the founder until the engine works):
  - brand/iconic-design flag with a logged user acknowledgment (never a refusal)
  - Terms of Service, Privacy Policy, and IP and takedown policy, reviewed by a lawyer
- Hosting: the heavy jobs run on GitHub Actions now, on a worker later; the API and front-end
  on Vercel.
- Keys live only as GitHub/host secrets. Nothing stays on the laptop.
- **Status:** the app is in `web/` (flow, Stripe test mode, Vercel Blob, Playwright smoke tests in CI). It talks
  to the engine through `web/ENGINE_CONTRACT.md` (`job.yml` inputs and callbacks) and runs a mock engine until then.
  Deployment steps and secrets: `web/ENV.md`.
- **Exit:** a stranger completes a paid order and receives files that pass every castability check.

### Phase 6: castability without a test factory (founder decision 2026-10-20: no test factory is available)
Production readiness is proven three ways instead of by a test cast:
1. **Designer standard:** every output must meet the gauges, clearances and constructions measured from the
   designers' production-proven files (`analysis/CONVENTIONS.md`, `analysis/pairs/`).
2. **Castability analysis in software (`engine/castability.py`):**
   - thickness map against the designers' minimums
   - metal-flow heuristics: thick-to-thin transitions, isolated thick masses (porosity risk), every thin
     region reachable from a sprue point
   - print checks: minimum resin feature, trapped resin volumes, unsupported islands
   - sealed cavities and fused clearances
   **Calibration:** every check must PASS all designer training files, which are known to cast. A check that
   fails a proven file is wrong, not the file.
3. **Field feedback after launch:** customers' factories report casting problems through the app, and each
   report becomes a new rule and regression test.
   - Built in #133 (`analysis/FIELD_REPORTS.md`). The web form opens a `field-report` issue, and
     `engine/field_report.py` with `.github/workflows/field-report.yml` re-checks the delivered file.
   - Each report gives a rule candidate, guarded against the 47 proven designer files (one that fails any of
     them is rejected, never applied automatically), and a regression case in `regression-suite`.

---

## 4. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Image-to-3D can't resolve pavé/filigree at 0.3–0.6 mm | Make those procedural (Phase 0 tells us where the line is); AI does the large forms |
| One photo hides the back/side | Conventions supply hidden construction; symmetry assumptions; optional second photo |
| The output "looks similar" but is not the same design | Automated judges (features + vision rubric) calibrated on known pairs: a judge that cannot separate matching from mismatched training pairs is not trusted. No human reviewers (founder decision) |
| Thin walls fail in casting (no test factory) | Floors = the minimums the designers ship (filigree ≥ 0.25, pavé plate 0.40, shank ≥ 1.0); castability analysis calibrated on the proven designer files; field feedback after launch |
| The designer data is small and one-designer-heavy | Rules are ranges with confidence; widen them as factories send more files |
| Laptop RAM (16 GB) | All heavy mesh work runs on the cloud worker; the laptop runs only tests and small files |
| Repeating the old failure (process over output) | Each phase is accepted only by its numeric exit test on real files. No ledgers, no receipts |

## 5. Unit economics check
Per design: image-to-3D ≈ $0.3–1.5 (2–4 candidates), Claude vision ≈ $0.05–0.2, and a few GPU or CPU
minutes ≈ $0.1–0.5. That leaves ≈ $17+ margin on $20 before payment fees.

## 6. Nothing is reused from the Codex project
Founder decision, 2026-10-20: nothing Codex built is relied on. That covers its code, workflows, Tripo
outputs, knowledge extracts and conclusions.

The sources of truth are:
- the raw designer STLs and photos
- measurements made here and checked independently
- factory feedback

The founder's original handbooks are input documents, not Codex output. A handbook rule is used only after
it is checked against the real STLs.
