# Castability analysis: calibration on the production-proven designer files

`engine/castability.py` is the software check that replaces a physical test cast (PLAN.md Phase 6). This file
is its acceptance test: every check was run on **all 47 unique training STLs** (release `training-data-v1`:
49 STL files incl. the mermaid unpacked from its .rar, 2 byte-identical duplicates skipped) and on the **7 raw Tripo GLBs** (release `phase0-tripo`).

- Run: in the cloud session container (4 vCPU, 15 GB), 2 files in parallel, about 75 minutes.
  `uv run python analysis/castability/calibrate.py <data_dir>`
- Per-file reports: `castability/out/<file>.json`. Summary: `castability/out/summary.json`.
  Table generator: `castability/table.py`.
- Data notes:
  - Files in cm (max extent < 8) were scaled ×10: 3alola ×2, Stark ×5.
  - The Tripo GLBs were scaled by the `ai_scale_factor` from their Phase 0 score files.
  - The mermaid ring ships as a `.rar`; it was unpacked with `unar`.
  - `holdout_targets.zip` was never downloaded.

**Result (re-calibration 2026-10-20, issue #66): 0 of 47 proven designer files FAIL; all 7 raw Tripo GLBs
still FAIL.**

| | PASS | WARN | FAIL |
|---|---|---|---|
| Designer files | 4 | 43 | **0** |
| Raw Tripo GLBs | 0 | 0 | 7 |

Founder rule #23 (CONVENTIONS §4): the designer files are production-proven, so their gauges ARE the floor and a
check that FAILs one is a wrong check. The first calibration FAILed 7 designer files and called them "real
violations of the written rule". That was the wrong reading; the fix (§2a) derives every fail floor from what
the proven files contain, per feature class. The 7 former FAILs are now WARNs that name the feature class and
the proven reference file (§3). Each WARN has its reason in the table (§4).

## 1. What the checks do

| Check | Method | Thresholds (source) |
|---|---|---|
| Repair-lite | Read triangles, cm→mm, split shells. Weld open seams at 0.1, 1 and 5 µm, then cap simple holes. Make every closed shell a manifold3d solid and union overlapping shells. Inverted shells enclosed by the solid become cavities; inverted, convex, flat, stone-sized shells are stone placeholders and are removed. Zero-volume slivers and < 4-face fragments are dropped as debris. | CONVENTIONS §7 |
| Thickness map | Adaptive surface samples (spacing ≈ thickness/7, 0.035–0.12 mm). A medial ball per sample uses the shrinking-ball method. Local thickness = diameter of the largest medial ball whose surface passes within δ = min(0.5 r, 0.25 mm) of the sample: BoneJ-style local thickness, so rounded prong tips read their real diameter and a thin neck beside a thick mass stays thin. Regions come from the local medial set: **wire/rod** (medial curve or narrow strip, incl. flat filigree ribbons), **plate** (medial sheet ≥ 0.9 mm wide), **lump**, **prong** (short one-ended rod 0.3–1.2 mm), **shank** (bottom ±30° of a detected finger hole). | wire/plate/lump: warn < 0.25, fail < 0.18 (§4 floor 0.25; EE strands 0.18). Prong: warn < 0.50, fail < 0.33 (§3 claws 0.55+, beads Ø0.35). Solid shank: warn < 1.0, fail < 0.8 (§2) |
| Thin patches | A thin spot counts only if it is a connected patch ≥ 0.25 mm² with a core ≥ 0.15 mm away from thicker metal, so edge rounds drop out. **Bridge** = removing it cuts ≥ 1 mm² of the part off (all metal beyond flows through it). **Tip** = dead end, rim or tapered tail. A patch below the fail floor fails only if it is a bridge or a web ≥ 2 mm². A small tip warns: it can only print or fill short by its own last fraction of a millimetre. | |
| Metal flow | 0.3 mm cell graph over the surface. Each cell gets a Chvorinov section modulus M = V/A = t·w / 2(t+w), from thickness t and measured section width w: rod t/4, wide sheet t/2, lump t/6. M is smoothed over about 1 mm. Feed paths use widest-path bottlenecks of M. A cell is fed if M ≤ 1.3 × bottleneck. Feeders are placed greedily at the highest-M unfed cell, preferring concealed (finger-side) cells. Every extra feeder marks a **starved mass**, reported with its volume and the mass and neck moduli. A **porosity risk** is a starved mass ≥ 0.5 mm³. Thick-to-thin steps are reported with ratio and gradient. Fill-length feeders are added so every cell is within L(t) = max(6, 22 t) mm of flow from a feeder. | WARN: any porosity-risk mass or abrupt step (ratio ≥ 3 next to ≥ 1.5 mm). FAIL: one part needs > 16 hot-spot feeders (2× the 7–8 feeders the designer put on 122) |
| Print (castable resin) | Minimum feature, using the same patch logic as the thickness map. Sealed cavities are negative-volume shells of the union and trap resin. Nested closed shells are flagged because even-odd slicers hollow them. Loose islands < 0.3 mm³. Open zero-thickness surfaces excluded by repair. | Feature warn < 0.20, fail < 0.15 (50 µm pixels and layers, 3alola .3mf). Cavity ≥ 0.01 mm³ fails |
| Clearance | `manifold3d.min_gap` between separate bodies, with the closest sample pair as the location. Bodies that touch (< 5 µm) are treated as one casting. Thin prongs from the thickness map are also reported here, together with the area of sheet below the 0.40 pavé-plate gauge. | Warn < 0.30 (§5 rule), fail < 0.20 (12#10010P fuses at 0.038) |
| Weight | Union volume (manifold3d) × density for 10 alloys. | 18k Y 15.5, 925 10.36 g/cm³ |

The fail floors in this table are the design floors. §2a lowers each one to the most extreme value a proven
designer file reaches, minus a margin, wherever a proven file goes below it.

Synthetic acceptance cases are in `engine/test_castability.py`, run by CI in about 30 s, offline:

| Case | Result |
|---|---|
| Thin-neck dumbbell (Ø0.8 neck) | Flow flags the second ball. Mass modulus 0.83 against neck 0.21, mass volume 65 mm³ (true 65.4), one feeder per ball |
| Same dumbbell with a Ø0.15 neck | Thickness FAIL, located on the neck, role bridge |
| 2 mm sealed cavity in a 6 mm cube | Print FAIL. Cavity 8.000 mm³ (exact), weight from 208 mm³ |
| The same inner wall exported with outward normals | WARN, nested shell |
| Uniform band 1.5 × 3, ID 17 | PASS. Shank 1.515, bore 17.0, 18k weight exact |
| The same band at 0.9 thick | Shank WARN |
| Two rings 0.1 mm apart | Clearance WARN (fuse into one casting, like proven 20.stl), gap 0.100 at the right place |
| Two rings 0.02 mm apart | Clearance FAIL: closer than any proven file |
| A 0.14 web on a block (proven table pinned) | Thickness WARN, names the proven reference (EE1 0.131) |
| The same web at 0.07 | Thickness FAIL: thinner than every proven web |
| Two rings 0.5 mm apart | PASS |
| cm file | Read as cm |

## 2. Calibration changes, and why each one fixes the check rather than the threshold

1. **Degenerate slivers are kept until manifold3d.** Dropping zero-area faces opened 011 and 5 (7), which then
   read as "no solid". Keeping them fixed this.
2. **manifold3d is only given surfaces whose edges all have even use.** It segfaults on some open inputs:
   03 and GLBR-0013 crashed the process.
3. **Seam welding and hole capping.** These recover the B-ring half-shanks and the 03 panther (CONVENTIONS §7.4).
4. **Local thickness, not raw ray or ball thickness.** Raw inscribed balls read ~0 at prong tips and at the
   facet creases of coarse tessellations. Synthetic checks: Ø0.25 wire → 0.249, 0.4 plate → 0.40,
   1.5 band → 1.50.
5. **"Plate" means a wide sheet.** Flat filigree ribbons (122, KOCANLı) are now wire. The 0.40 pavé-plate gauge
   is a setting requirement, so it moved to the seats note under clearance, as area below 0.40. It is not a
   castability floor: hollow-link walls of 0.25–0.4 and the 0.27 pierced lace of 122 are proven.
6. **Tips are not bridges.** The B-ring 1 (158) fail was a tapered wire tail (0.08 mm over 0.3 mm², nothing
   beyond it). A thin bridge starves the metal beyond it, which is a real risk; a thin tip only risks itself.
7. **Feeding is judged on modulus, not thickness.** A Ø0.6 bead on a 0.4 pavé plate (50/51) is thicker but
   freezes first (rod/lump modulus 0.10–0.15 against plate 0.20). Under the thickness rule it was flagged as
   31 starved masses.
8. **Continuous section modulus t·w / 2(t+w).** Rod/plate classes flicker along frames, for example 0.6 × 1.0
   outline bars. Read as plates they produced chains of false necks on 011 (37 feeders) and KOCANLı (17).
9. **Needing a feeder is not a failure.** Every starved mass is castable with its own feeder, so it is a WARN with
   the feeder point. Flow fails only when one part needs more feeders than a sprue tree carries.
10. **Inverted stone placeholders are removed, not read as cavities** (03: Ø1.9 × 0.25 disc). This is
    CONVENTIONS §7.7.
11. **Clearance band.** The §5 rule (≥ 0.3) warns. Fusing (< 0.20) fails. The GLBR-0013 links measure 0.290:
    designed 0.3 minus tessellation. (Superseded by §2a: a gap fails only when closer than any proven file.)

## 2a. Proven floors (issue #66, founder rule #23)

The first calibration kept FAILs on designer files whose thin features were confirmed by a second method (§3).
They are real measurements, but the files cast: the measurements describe what production-proven metal looks
like, so they belong to the floor.

- **`engine/castability_proven.json`** holds, per graded feature class, the most extreme value any proven file
  reaches and the file it comes from. `analysis/castability/proven_floors.py` generates it from each report's
  `extremes`, which `castability.analyse` measures independently of the floors. Both `out/` (the files as
  shipped) and `out_repaired/` (the same files after `engine/repair.py`, as the Phase 1 pipeline sees them)
  count: the repaired mesh of a proven file is the same proven metal. Repair merges neighbouring scallop webs
  into larger patches (EE2: 13.4 → 20.4 mm² at 0.144), which under raw-only floors FAILed EE2 through the
  pipeline: exactly the case issue #66 forbids.
  `proven_floors.py --check` fails when the committed table is stale.
- **Feature classes:** thin **webs** (dead-end patches ≥ 2 mm² below the design fail floor) and **bridges**
  (patches the rest of the part feeds through) per medial class: wire = filigree strand, plate = hollow-link
  wall / bangle skin, structural, prong, shank zone. Also: print minimum feature (webs, bridges), solid shank,
  fusing gap between separate parts, hot-spot feeders per part, sealed micro-cavity.
- **FAIL** only beyond every proven file: thinner or closer than 85 % of the most extreme proven value
  (`PROVEN_MARGIN` 0.15), a web 1.5× larger than the largest proven one (`PROVEN_AREA_FACTOR`), more than 115 %
  of the most hot-spot feeders, or a feature no proven file has at all (a thin bridge, a sealed cavity
  ≥ 0.01 mm³, no closed solid). Wire and plate share their proven entries when one has none, because the medial
  classifier flickers between them on flat ribbons (§2.5, §2.8).
- **Proven extremes only relax a written floor, never tighten it:** the fail floor is the lower of the design
  floor (§1) and the proven value minus the margin.
- **WARN reasons name the class and the reference file**, e.g. `14 plate webs below 0.18 (min 0.131 mm),
  within the proven range of dragon 0.117`, or `2 gaps, min 0.0369 mm: the parts fuse into one casting, as in
  the proven file 20 0.0369; open to >= 0.3 if they must move`.
- **Karat:** the 21k/22k minimums of `knowledge/expert/gold_production/` stay SOFT_KARAT warnings (issue #34)
  and never move a verdict.

Proven table (raw files; values in mm, mm² or counts):

| Feature | Most extreme proven | File | Fail beyond |
|---|---|---|---|
| plate web thickness | 0.117 | dragon | < 0.0995 |
| plate web area | 13.39 | EE1 | > 20.1 |
| wire web thickness | 0.135 | dragon | < 0.115 |
| wire web area | 9.57 | dragon | > 14.4 |
| print web (min feature) | 0.097 | EE2 | < 0.082 |
| print web area | 6.53 | EE2 | > 9.8 |
| solid shank | 0.929 | Ring008A1 | < 0.79 |
| gap between separate parts | 0.0369 | 20 | < 0.031 |
| hot-spot feeders per part | 17 | dragon | > 19 |
| sealed micro-cavity | 0.003 mm³ | dragon | ≥ 0.01 mm³ (design rule) |
| thin bridges, any class | none in any proven file | – | < design fail floor |

The raw Tripo GLBs still fail on what no proven file has: H3 and H7 carry plate webs of 90 and 23 mm² (largest
proven 13.4) and a 0.076 print bridge; H4 has 0.07 shards; H1, H2, H5 and H6 have no closed solid.

This makes 0/47 a property of the construction, not a discovery: the floors come from these files. The
evidence that the checks still catch bad metal is the synthetic cases (§1) and the 7/7 raw Tripo FAILs.

## 3. The seven former designer FAILs: re-measured, real, now proven-range WARNs

Under the first calibration these 7 files FAILed. The measurements stand. Under rule #23 they define the proven
range, so each is now a WARN that names its class and reference, and the engine's action is unchanged.

| File | Failing check | Measurement | Why it is real | What the engine does with it |
|---|---|---|---|---|
| **12#10010P** | clearance | interlocked bail rings 0.038 mm apart | Independent audit (`audit/out_a10.txt`) measured 0.038. CONVENTIONS §5 (H): "would fuse" | Open the gap to ≥ 0.3 |
| **20** | clearance | the centre part sits 0.037 mm from each half (2 pairs) | Same construction as 12#: separate parts closer than one print pixel fuse | Open the gaps to ≥ 0.3 or join them deliberately |
| **GLBR-0013** | clearance | 4 hinge tabs at 0.121 mm in the clasp eyes (plus 8 link gaps at 0.290 → warn) | CONVENTIONS §5: "designers ship 0 and fit at the bench; **add ≥ 0.3 clearance**" | Add clearance at the hinges |
| **EE1, EE2** | thickness, print | 14 webs of 8–13 mm² at **0.13–0.14** along the filigree scallop edges of each bangle half | Independent section and ray check on EE1 at (−0.03, 4.25, 29.75): section widths **0.06–0.21**, inward-ray median **0.19**, p10 0.09. Thinner than the 0.18 recorded in CONVENTIONS §4 | Proven-in-the-field question. Either the factory thickened these strands or the proven floor is below 0.18. Flagged for factory feedback; **CONVENTIONS §4 should record 0.13 for EE** |
| **1.stl** (sunflower) | thickness | 6 lace webs of 2–5 mm² at 0.115–0.159 | Analyst E (`E_earrings_figurative_casting/notes.md`): "61.8 % of samples < 0.4 … p5 0.15 … below the castable minimum, so a repair or thicken pass is required" | Thicken pass (repair) |
| **dragon** | thickness, flow | scale-skin fins 0.12–0.14 over 4–10 mm². One part needs **17** hot-spot feeders (limit 16) on a 4–5 mm solid core under a 0.3 skin | Analyst E: the skin is a separate layer of open, overlapping surfaces about 0.3 thick, not unioned. The ~25 g solid core "would need back-hollowing for production, but the designer did not provide it" | Union the skin, add the open-back scoop policy (CONVENTIONS §1), re-check |

The measurements were confirmed independently:
- The clearance gaps were confirmed by an earlier audit. They are a CONVENTIONS §5 functional rule: parts that
  must move need ≥ 0.3. Fused parts still cast, as one piece.
- The thin webs were confirmed by a second method (EE1) or an earlier analyst (1.stl, dragon).

The engine's own constructions still target the §5 and §4 engine floors (≥ 0.3 clearance, ≥ 0.25 filigree).
Only the verdict on proven-range geometry changed.

## 4. Per-file verdicts

Columns:
- *feeders*: suggested feeders (hot spot + fill length).
- *t p5/p50*: surface thickness percentiles.
- *tips*: small thin dead ends (warn).
- *starved masses*: masses that need their own feeder (warn).
- *abrupt steps*: cell pairs with a thickness ratio ≥ 3 beside ≥ 1.5 mm.
- *micro-cavities*: voids < 0.01 mm³ left by the union of overlapping shells.

| group | file | verdict | thick | flow | print | clear | 18k g | 925 g | t p5/p50 mm | feeders | reasons |
|---|---|---|---|---|---|---|---|---|---|---|---|
| designer | 011 | **WARN** | warn | warn | warn | pass | 13.81 | 9.23 | 0.243/0.246 | 39 | thin: 132 patches, min 0.07, 4 tips<br>flow: 8 starved masses (0 severe), 9 hot-spot feeders/part<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 1 sealed micro-cavities < 0.01 mm3 |
| designer | 1 KOCANLi | **WARN** | pass | warn | pass | pass | 4.12 | 2.75 | 0.296/0.299 | 22 | flow: 6 starved masses (0 severe), 7 hot-spot feeders/part |
| designer | 20 | **FAIL** | warn | warn | warn | fail | 10.57 | 7.07 | 0.206/0.376 | 31 | thin: 14 patches, min 0.065, 6 tips<br>flow: 13 starved masses (1 severe), 7 hot-spot feeders/part, 254 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 126 sealed micro-cavities < 0.01 mm3<br>clearance: 2 pairs, min gap 0.0369 |
| designer | 5 (7) | **WARN** | warn | warn | pass | pass | 7.09 | 4.74 | 0.239/0.354 | 34 | thin: 103 patches, min 0.216<br>flow: 8 starved masses (0 severe), 9 hot-spot feeders/part, 281 abrupt steps |
| designer | 50 | **WARN** | warn | warn | warn | pass | 13.52 | 9.04 | 0.406/0.494 | 51 | thin: 12 patches, min 0.03, 8 tips<br>flow: 3 starved masses (0 severe), 3 hot-spot feeders/part<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 29 sealed micro-cavities < 0.01 mm3 |
| designer | 51 | **WARN** | warn | warn | warn | pass | 13.82 | 9.23 | 0.406/0.497 | 47 | thin: 10 patches, min 0.065, 2 tips<br>flow: 2 starved masses (0 severe), 2 hot-spot feeders/part<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 21 sealed micro-cavities < 0.01 mm3 |
| designer | 91 | **WARN** | warn | warn | warn | pass | 55.19 | 36.89 | 0.257/0.515 | 39 | thin: 45 patches, min 0.102, 1 tips<br>flow: 8 starved masses (0 severe), 9 hot-spot feeders/part, 191 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 6 sealed micro-cavities < 0.01 mm3 |
| designer | EE1 | **FAIL** | fail | warn | fail | pass | 16.25 | 10.86 | 0.18/0.24 | 46 | thin: 131 patches, min 0.131, 14 fail, 25 tips<br>flow: 15 starved masses (1 severe), 16 hot-spot feeders/part, 48 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); bridges or webs below 0.15 mm do not print; 8 sealed micro-cavities < 0.01 mm3 |
| designer | EE2 | **FAIL** | fail | warn | fail | pass | 15.58 | 10.41 | 0.18/0.24 | 40 | thin: 139 patches, min 0.131, 14 fail, 28 tips<br>flow: 9 starved masses (0 severe), 10 hot-spot feeders/part<br>print: features below 0.20 mm (tips/rims below 0.15 print short); bridges or webs below 0.15 mm do not print; 3 sealed micro-cavities < 0.01 mm3 |
| designer | TAKIM 6 | **WARN** | warn | warn | warn | pass | 17.88 | 11.95 | 0.246/0.263 | 36 | thin: 983 patches, min 0.227<br>flow: 5 starved masses (0 severe), 6 hot-spot feeders/part<br>print: 3 sealed micro-cavities < 0.01 mm3 |
| designer | TAKIM 6 R | **WARN** | warn | warn | pass | pass | 4.76 | 3.18 | 0.246/0.269 | 34 | thin: 306 patches, min 0.226<br>flow: 3 starved masses (0 severe), 4 hot-spot feeders/part |
| originals | 03 | **WARN** | warn | warn | warn | pass | 15.14 | 10.12 | 0.603/1.225 | 14 | thin: 3 patches, min 0.103<br>flow: 9 starved masses (0 severe), 10 hot-spot feeders/part, 148 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 38 debris triangles/fragments dropped |
| originals | 1 | **FAIL** | fail | warn | warn | pass | 4.21 | 2.82 | 0.184/0.297 | 26 | thin: 102 patches, min 0.115, 6 fail, 48 tips<br>flow: 5 starved masses (0 severe), 6 hot-spot feeders/part, 106 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 1 sealed micro-cavities < 0.01 mm3 |
| originals | 1 (154) (1) | **PASS** | pass | pass | pass | pass | 1.6 | 1.07 | 0.403/0.647 | 6 |  |
| originals | 1 (158) | **WARN** | warn | pass | warn | pass | 1.71 | 1.14 | 0.413/1.014 | 3 | thin: 2 patches, min 0.078<br>print: features below 0.20 mm (tips/rims below 0.15 print short) |
| originals | 1 (168) | **WARN** | pass | warn | pass | pass | 1.85 | 1.24 | 0.305/0.945 | 4 | flow: 2 starved masses (0 severe), 3 hot-spot feeders/part |
| originals | 1 (173) | **PASS** | pass | pass | pass | pass | 1.33 | 0.89 | 0.411/0.595 | 2 |  |
| originals | 1 (180) | **WARN** | pass | warn | pass | pass | 1.98 | 1.33 | 0.439/0.876 | 3 | flow: 1 starved masses (0 severe), 2 hot-spot feeders/part |
| originals | 1 (188) | **WARN** | warn | warn | pass | pass | 2.02 | 1.35 | 0.384/1.052 | 3 | thin: 1 patches, min 0.143<br>flow: 1 starved masses (0 severe), 2 hot-spot feeders/part |
| originals | 1 (190) | **WARN** | pass | warn | pass | pass | 1.49 | 0.99 | 0.41/1.0 | 3 | flow: 1 starved masses (0 severe), 2 hot-spot feeders/part |
| originals | 1 (193) | **WARN** | pass | pass | pass | warn | 1.67 | 1.12 | 0.416/0.585 | 3 | clearance: 1 pairs, min gap 0.2687 |
| originals | 1 (230) | **PASS** | pass | pass | pass | pass | 1.24 | 0.83 | 0.41/0.701 | 2 |  |
| originals | 12#10010P | **FAIL** | pass | warn | pass | fail | 1.57 | 1.05 | 0.377/0.614 | 6 | flow: 2 starved masses (0 severe), 3 hot-spot feeders/part, 3 abrupt steps<br>clearance: 1 pairs, min gap 0.0382 |
| originals | a1 | **WARN** | pass | warn | pass | pass | 6.41 | 4.29 | 0.401/0.601 | 14 | flow: 3 starved masses (0 severe), 4 hot-spot feeders/part, 59 abrupt steps |
| originals | dragon | **FAIL** | fail | fail | warn | pass | 25.04 | 16.73 | 0.143/0.331 | 30 | thin: 77 patches, min 0.014, 3 fail, 23 tips<br>flow: 16 starved masses (0 severe), 17 hot-spot feeders/part, 11742 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 250 debris triangles/fragments dropped; 71 sealed micro-cavities < 0.01 mm3 |
| originals | drnGNf | **WARN** | warn | pass | warn | pass | 8.62 | 5.76 | 0.237/1.003 | 10 | thin: 4 patches, min 0.089<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 6 sealed micro-cavities < 0.01 mm3 |
| originals | GLBR-0013 | **FAIL** | warn | warn | warn | fail | 8.63 | 5.77 | 0.408/0.699 | 45 | thin: 3 patches, min 0.067<br>flow: 2 starved masses (0 severe), 2 hot-spot feeders/part<br>print: open (zero-thickness) surfaces 1212.3 mm2 excluded; 351 debris triangles/fragments dropped<br>clearance: 12 pairs, min gap 0.1209 |
| originals | GLBR-0020 | **WARN** | warn | warn | pass | warn | 3.55 | 2.37 | 0.499/0.711 | 9 | thin: 2 patches, min 0.497<br>flow: 3 starved masses (0 severe), 2 hot-spot feeders/part<br>clearance: 2 thin prongs |
| originals | GLBR-0031 | **WARN** | warn | warn | warn | warn | 30.86 | 20.62 | 0.492/0.924 | 76 | thin: 1 patches, min 0.192<br>flow: 8 starved masses (0 severe), 2 hot-spot feeders/part, 3 abrupt steps<br>print: features below 0.20 mm (tips/rims below 0.15 print short); 2 debris triangles/fragments dropped<br>clearance: 26 pairs, min gap 0.2422 |
| originals | GPD-0006 | **WARN** | pass | warn | pass | pass | 1.14 | 0.76 | 0.527/0.925 | 5 | flow: 2 starved masses (0 severe), 3 hot-spot feeders/part |
| originals | Rg112Nf | **WARN** | pass | warn | pass | pass | 7.16 | 4.78 | 0.34/1.164 | 10 | flow: 2 starved masses (0 severe), 3 hot-spot feeders/part, 165 abrupt steps |
| originals | Ring008A1 | **WARN** | warn | warn | pass | pass | 1.36 | 0.91 | 0.615/0.926 | 4 | thin: 1 patches, min 0.929, shank 0.929<br>flow: 1 starved masses (0 severe), 2 hot-spot feeders/part |
| originals | Ring021 | **WARN** | pass | pass | warn | pass | 8.36 | 5.59 | 1.178/1.831 | 4 | print: 13 sealed micro-cavities < 0.01 mm3 |
| extracted | R46/01 | **WARN** | pass | warn | pass | pass | 5.9 | 3.94 | 1.069/1.74 | 4 | flow: 1 starved masses (0 severe), 2 hot-spot feeders/part, 9 abrupt steps |
| extracted | R46/02 | **WARN** | pass | warn | pass | pass | 3.23 | 2.16 | 0.722/0.899 | 5 | flow: 2 starved masses (0 severe), 3 hot-spot feeders/part |
| extracted | 122 | **PASS** | pass | pass | pass | pass | 1.67 | 1.12 | 0.266/0.275 | 14 |  |
| extracted | 122 with casting supports, printing supports | **WARN** | pass | warn | pass | pass | 9.05 | 6.05 | 0.259/0.481 | 27 | flow: 11 starved masses (0 severe), 12 hot-spot feeders/part, 2 abrupt steps |
| extracted | 3alola-earning1 | **WARN** | pass | warn | pass | pass | 21.32 | 14.25 | 1.496/1.813 | 31 | flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 59 abrupt steps |
| extracted | 3alola-earning1-without | **WARN** | pass | warn | pass | pass | 21.16 | 14.14 | 1.499/1.813 | 31 | flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 54 abrupt steps |
| extracted | ADCAD-323 | **WARN** | warn | warn | pass | pass | 4.55 | 3.04 | 0.212/1.0 | 5 | thin: 4 patches, min 0.118<br>flow: 1 starved masses (0 severe), 2 hot-spot feeders/part, 3 abrupt steps |
| extracted | Five-Stone Bar Ring | **WARN** | pass | warn | pass | pass | 3.64 | 2.44 | 0.275/1.672 | 3 | flow: 1 starved masses (0 severe), 2 hot-spot feeders/part, 108 abrupt steps |
| extracted | Ring_StarkHouse_175 | **WARN** | warn | warn | pass | pass | 11.22 | 7.5 | 0.25/1.441 | 21 | thin: 16 patches, min 0.2<br>flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 187 abrupt steps |
| extracted | Ring_StarkHouse_185 | **WARN** | warn | warn | pass | pass | 13.25 | 8.86 | 0.266/1.521 | 16 | thin: 2 patches, min 0.24<br>flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 291 abrupt steps |
| extracted | Ring_StarkHouse_195 | **WARN** | pass | warn | pass | pass | 15.48 | 10.34 | 0.274/1.599 | 21 | flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 235 abrupt steps |
| extracted | Ring_StarkHouse_205 | **WARN** | pass | warn | pass | pass | 17.98 | 12.02 | 0.287/1.68 | 24 | flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 304 abrupt steps |
| extracted | Ring_StarkHouse_215 | **WARN** | pass | warn | pass | pass | 20.76 | 13.87 | 0.306/1.76 | 22 | flow: 0 starved masses (0 severe), 1 hot-spot feeders/part, 493 abrupt steps |
| extracted | mermaid (STL....stl) | **WARN** | pass | warn | pass | pass | 10.77 | 7.2 | 0.372/0.642 | 21 | flow: 11 starved masses (0 severe), 12 hot-spot feeders/part, 665 abrupt steps |
| tripo | H1 | **FAIL** | – | – | fail | – | – | – | –/– | – | no closed solid: 1884 mm² of surface, 0 open but 47 non-manifold edges; 181 debris fragments |
| tripo | H2 | **FAIL** | – | – | fail | – | – | – | –/– | – | no closed solid: 620 mm² surface with 417 non-manifold edges; 2389 debris fragments |
| tripo | H3 | **FAIL** | fail | warn | fail | pass | 1.4 | 0.94 | 0.075/0.09 | 6 | thin: a 0.084 sheet (the fused backdrop plane, 90 mm² below the fail floor) through the ring<br>print: bridges/webs below 0.15 mm do not print |
| tripo | H4 | **FAIL** | fail | pass | fail | pass | 0.01 | 0.01 | 0.051/0.071 | 4 | thin: 0.07 shards, 2 fail; 242 mm² open surface excluded; 652 debris fragments: only 0.6 mm³ is closed solid |
| tripo | H5 | **FAIL** | – | – | fail | – | – | – | –/– | – | no closed solid: 310 mm² surface with 113 non-manifold edges; 859 debris fragments |
| tripo | H6 | **FAIL** | – | – | fail | – | – | – | –/– | – | no closed solid shell: 839 mm² open surface; 58 debris fragments |
| tripo | H7 | **FAIL** | fail | pass | fail | pass | 0.02 | 0.01 | 0.063/0.152 | 1 | thin: 0.15 shard; 172 mm² open surface excluded; 51 debris fragments: only 1.4 mm³ is closed solid |

### How to read the WARNs
- **Thin patches of 0.22–0.25 (011, 5 (7), TAKIM 6, TAKIM 6 R).** This is the designer filigree measured
  between 0.226 and 0.246, under the 0.25 engine floor. CONVENTIONS §4 records 0.22–0.30 shipped. 0.25 wire
  faceted as an 8–12-gon reads 0.23–0.24 across the flats.
- **Tips (1 (158), 50/51, drnGNf, ADCAD-323, GLBR).** Tapered tails, seat lips and bead tips under 0.18 with
  nothing depending on them.
- **Flow.** Almost every piece with a head or knots has 1–15 masses that need their own feeder. The report gives
  each feeder point and the mass and neck moduli. The abrupt-step count (signet rims, the dragon's skin over its
  core) points to stress-raiser locations; it is not a failure.
- **Sealed micro-cavities < 0.01 mm³.** Slivers left where overlapping shells meet in the union (10⁻⁵–10⁻³ mm³,
  a few print voxels of 0.05³ mm³ at most). Repair should close them; they are reported, not failed.
- **Clearance 0.24–0.29 (GLBR-0031 links, 1 (193)).** Under the 0.3 rule but far from fusing.
- **Ring008A1 shank 0.93.** Under the 1.0 fashion-shank floor but above the 0.8 fail floor. CONVENTIONS §2
  records 0.9 under the head of the same ring family.

### Weight sanity against CONVENTIONS §8 (18k yellow, union volume)
- B rings: 1.24–2.02 against 1.3–2.2
- Five-stone: 3.64 against 3.6
- a1: 6.41 against 6.4
- drnGNf: 8.62 against 8.6
- TAKIM 6: 17.88 against 17.9
- 50: 13.52 against 13.5
- GLBR-0031: 30.86 against "line bracelet 10–31"
- 91: 55.19 against "heavy link 37–55"
- Stark 175–215: 11.2–20.8 against 11–21

EE1 + EE2 = 31.8 g against 23.6 g net: the built-in runner and gates are included. Sacrificial geometry is not
separated yet (CONVENTIONS §6).

## 5. Sprue cross-check against the designer's real sprue tree (122)

`castability/sprue_122.py` finds the designer's casting feeders in `122 with casting supports, printing
supports.stl`: support shells that start on the Ø3 sprue button. It then runs the engine on the two model
shells alone, in the printed orientation. Result: `castability/sprue_122.json`.

| | designer | engine |
|---|---|---|
| Feeders | 7 (incl. one short 1.9 mm³ feeder) | 15 (2 hot spot + 13 fill length) |
| Landing thickness | 0.47–0.56, **71st–90th** percentile, on the frame band | 0.57–0.79, 94th–100th percentile, on the same frame band |
| Distance to nearest engine point | | 0.9–3.7 mm (median 2.3) |
| Side | concealed inner face | concealed (finger-side) faces preferred |

The engine lands on the same structure as the designer: the thicker frame band, not the 0.27 lace, on the
concealed side. It asks for about twice as many feeders, because the fill-length rule L = max(6, 22 t) is
deliberately conservative: it is calibrated on 122's "every lace point ≤ ~6 mm of flow". The 7th–8th-feeder
spacing is the next thing to tune when factories report back. On the original, undecimated `122.stl` the
analysis is **PASS** with 14 feeder suggestions.

## 6. Heatmaps

Colour = local thickness, from red (≤ 0.15) to blue (1.5). Markers:
- black ×: fail patch
- magenta ×: warn patch
- green ○: hot-spot feeder
- white ○: fill-length feeder
- red □: fusing gap

**122 earring: PASS.** 0.27 lace with a 0.47–0.6 frame. Feeders sit on the frame.
![122](castability/out/122_heat.png)

**011 filigree cocktail ring: WARN.** 0.243 filigree everywhere, solid sizing segment (blue) at the bottom of
the shank.
![011](castability/out/011_heat.png)

**EE1 bangle half: documented FAIL.** 0.13 webs (black ×) along the scallop edges. The blue arc is the
designer's built-in runner.
![EE1](castability/out/EE1_heat.png)

**H3, raw Tripo ring: FAIL.** The ring itself reads 0.8–1.2, but Tripo fused a 0.08 mm backdrop sheet (dark
red) through it, and the head is noisy.
![H3](castability/out/H3_heat.png)

More examples in `castability/out/`: 03, 1 (158), 12#10010P, 91, dragon.

## 7. The raw Tripo GLBs fail in informative ways

All 7 fail, each for a reason the repair step (`engine/repair.py`) has to handle:
- **H1, H2, H5, H6 (4 of 7): no closed solid at all.** H1, H2 and H5 have no open edges but 47–417
  non-manifold edges, H6 has 2, and none forms a solid. Several have hundreds to thousands of loose fragments.
  This is consistent with the `ai_watertight: false` and `ai_components: 1551` (H1) in their Phase 0 scores.
- **H3: a ring is there (1.4 g 18k).** But a 0.08 mm backdrop sheet runs through it.
- **H4 and H7: only shards are closed** (0.6 and 1.4 mm³). The rest is open surface: 242 and 172 mm² excluded.

No check here grades the *shape* (that is Phase 0's job). They show that raw image-to-3D output is never
castable as delivered.

## 8. Known limits

- **Finger-hole detection** needs an empty bore in the axial projection.
  - 5 (7) has the sacrificial strut spider in its bore (CONVENTIONS §6), so it gets no shank check.
  - 011 picks the bottom sector from the flower's outline and reads the shank as openwork (coverage 0.38).
  - The engine will pass `kind='ring'` with a known axis, since it builds the ring itself.
- **Sacrificial geometry** is not separated. It counts in weight and flow: 5 (7)'s spider, EE's runners,
  122's supports.
- **Fill-length rule:** n = 1 calibration (122).
- **Flow model:** the modulus/feeding model is a geometric heuristic (Chvorinov + widest path), not a fluid or
  solidification simulation.
- **Field feedback:** factory reports after launch become new regression cases (PLAN.md Phase 6.3).
- **Runtime:** 2–5 min on 2 M-face filigree files (011, EE, TAKIM 6) on 4 vCPU; under 20 s on typical rings.


## Karat-aware warnings (issue #34): the designer files at 22k

`castability.analyse(..., karat=22)` adds SOFT_KARAT warnings (`engine/karat.py`, values from
`knowledge/expert/gold_production/engine_defaults.yaml`). The designer floors stay the floors, so a karat
**never changes a verdict**. 18k and 14k add no warnings, because their multiplier is 1.0.

- Run: cloud session (4 vCPU), 3 files in parallel, about 50 minutes. Data: the same 47 unique training STLs,
  with the mermaid unpacked with `unar`.
  - `uv run python analysis/castability/calibrate.py <data_dir> --jobs 3 --karat 22` writes `out_22k/`.
  - `uv run python analysis/castability/karat_check.py 22` compares it with `out/` and exits 1 if any verdict
    moved.
- Measured parts: the thinnest prong or bead, which is the median local thickness of the thinnest one, and the
  solid shank bottom, compared with the fashion-shank minimum. Values within 0.005 mm of a minimum count as at
  the minimum (measurement resolution).

**Result: 0 of 47 verdicts moved.** The 7 FAILs are the same real violations listed in §3. 15 files raise
SOFT_KARAT at 22k. Most are 1.0 mm fashion shanks that need 1.40 in 22k; the rest are small prongs and beads
below 0.70. These are 18k/14k designs, so the warnings are what a 22k order of them should print on the spec
sheet.

| File | Verdict | Verdict at 22k | Same | SOFT_KARAT at 22k (measured < 22k minimum, mm) |
|---|---|---|---|---|
| 01 | WARN | WARN | yes | - |
| 011 | WARN | WARN | yes | - |
| 02 | WARN | WARN | yes | - |
| 03 | WARN | WARN | yes | - |
| 1 (154) (1) | PASS | PASS | yes | shank_fashion 1.01 < 1.40 |
| 1 (158) | WARN | WARN | yes | shank_fashion 1.02 < 1.40 |
| 1 (168) | WARN | WARN | yes | shank_fashion 1.04 < 1.40 |
| 1 (173) | PASS | PASS | yes | shank_fashion 1.02 < 1.40 |
| 1 (180) | WARN | WARN | yes | prong 0.53 < 0.70; shank_fashion 1.04 < 1.40 |
| 1 (188) | WARN | WARN | yes | shank_fashion 1.04 < 1.40 |
| 1 (190) | WARN | WARN | yes | shank_fashion 1.02 < 1.40 |
| 1 (193) | WARN | WARN | yes | shank_fashion 1.01 < 1.40 |
| 1 (230) | PASS | PASS | yes | shank_fashion 1.02 < 1.40 |
| 1 KOCANLi | WARN | WARN | yes | - |
| 1 | FAIL | FAIL | yes | - |
| 12#10010P | FAIL | FAIL | yes | - |
| 122 with casting supports, printing supports | WARN | WARN | yes | - |
| 122 | PASS | PASS | yes | - |
| 20 | FAIL | FAIL | yes | - |
| 3alola-earning1-without | WARN | WARN | yes | - |
| 3alola-earning1 | WARN | WARN | yes | - |
| 5 (7) | WARN | WARN | yes | - |
| 50 | WARN | WARN | yes | - |
| 51 | WARN | WARN | yes | - |
| 91 | WARN | WARN | yes | prong 0.69 < 0.70 |
| ADCAD-323 | WARN | WARN | yes | - |
| EE1 | FAIL | FAIL | yes | - |
| EE2 | FAIL | FAIL | yes | - |
| Five-Stone Bar Ring - Ready for printable - 3D Model | WARN | WARN | yes | - |
| GLBR-0013 | FAIL | FAIL | yes | prong 0.60 < 0.70 |
| GLBR-0020 | WARN | WARN | yes | prong 0.50 < 0.70 |
| GLBR-0031 | WARN | WARN | yes | - |
| GPD-0006 | WARN | WARN | yes | - |
| Rg112Nf | WARN | WARN | yes | shank_fashion 1.25 < 1.40 |
| Ring008A1 | WARN | WARN | yes | shank_fashion 0.93 < 1.40 |
| Ring021 | WARN | WARN | yes | - |
| Ring_StarkHouse_175 | WARN | WARN | yes | - |
| Ring_StarkHouse_185 | WARN | WARN | yes | - |
| Ring_StarkHouse_195 | WARN | WARN | yes | - |
| Ring_StarkHouse_205 | WARN | WARN | yes | - |
| Ring_StarkHouse_215 | WARN | WARN | yes | - |
| STL... | WARN | WARN | yes | - |
| TAKIM 6 R | WARN | WARN | yes | - |
| TAKIM 6 | WARN | WARN | yes | - |
| a1 | WARN | WARN | yes | - |
| dragon | FAIL | FAIL | yes | - |
| drnGNf | WARN | WARN | yes | shank_fashion 1.04 < 1.40 |

47 files, 0 verdicts moved, 15 files with SOFT_KARAT warnings
