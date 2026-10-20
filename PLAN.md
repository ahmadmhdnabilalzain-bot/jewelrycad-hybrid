# Jewelry photo → castable STL: development plan

**Target:** a customer uploads one jewelry photo and gives the main size (ring size, or bracelet or chain
length). Within about 30 minutes we deliver a watertight, castable resin STL that a factory can print,
sprue and cast. It sells at **$20 per design**. The customer never enters dimensions: the engine picks
stones, gauges and every hidden dimension from designer conventions.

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
  └─7 Check + deliver: watertight/manifold, thickness map, ID ±0.05 mm, weight per alloy, seat/prong
        sanity, before/after renders  →  STL + 1-page PDF report (sizes, weights, stone list)
```

**Tooling:**
- **CadQuery:** exact parametric parts (shank, seat cutters, prongs, bails), built as solids and exported
  to mesh.
- **manifold3d:** booleans and union between the AI mesh and the CadQuery parts.
- **trimesh:** measuring and checks.
- **Blender (headless):** photo-matched QA renders, previews, and voxel remeshing of AI output.

Everything runs on Ubicloud.

What deliberately stays out (the factory does it): sprue trees and print supports. Optional later: we
already measured the designer sprue rules from file 122.

---

## 3. Phases, each with an exit test

### Phase 0: quality ceiling of image-to-3D (≈1 week) **← do first, it is the riskiest assumption**
- Run the 7 holdout photos through 3–4 image-to-3D providers (Tripo v3, Hunyuan3D-2.x, Rodin, TRELLIS);
  multi-view generation where offered.
- Only after generating, reveal the targets: align (ICP) and score the visible head region with
  Chamfer distance, F-score@0.2 mm and a feature checklist.
- **Exit:** pick a provider, and get an honest map of which detail survives (≈0.5 mm+ forms) and which
  must be procedural (pavé, filigree at 0.3 mm, engraving).
- Runs on a cloud worker, not the laptop: it has 16 GB of RAM and analysis already hit OOM.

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
  - a jeweller would accept 3/4 as "same design"

### Phase 4: other categories (≈3 weeks)
- Pendants and earrings: bail and jump-ring eye conventions; H5 and H7 blind.
- Line bracelets: link repeat to length, hinge/tab clearance ≥ 0.3; H4 blind.
- Filigree and lattice as procedural texture, with a gauge floor of 0.30.

### Phase 5: product (≈2 weeks, can overlap with Phase 4)
- Web upload: photo, category, size, metal; Stripe at $20; a job queue to a GPU worker; email the STL
  and report.
- Hosting: the heavy jobs run on Ubicloud (GitHub Actions now, a worker later); the API and front-end
  on Vercel.
- Keys live only as GitHub/host secrets. Nothing stays on the laptop.
- **Exit:** a stranger completes a paid order, and a real factory casts it.

### Phase 6: factory loop
- Get 3–5 friendly factories casting real orders. Log every defect and complaint, and feed them back as
  rules or tests.
- Grow the blind set with new photo+STL pairs from factories.
  - New designs go into the holdout before anyone looks at them.

---

## 4. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Image-to-3D can't resolve pavé/filigree at 0.3–0.6 mm | Make those procedural (Phase 0 tells us where the line is); AI does the large forms |
| One photo hides the back/side | Conventions supply hidden construction; symmetry assumptions; optional second photo |
| The output "looks similar" but a jeweller rejects it | Blind tests judged by a jeweller, not by metrics alone; at launch, offer a paid human touch-up tier |
| Thin walls fail in casting | Hard gauge floors from the data (filigree ≥ 0.30, structural ≥ 0.8, shank ≥ 1.0) plus factory feedback |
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
