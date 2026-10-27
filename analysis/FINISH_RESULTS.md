# House-level finish on the Tripo-kept regions (#197, ledger #52/#54)

**Answer.** `engine/finish.py` gives the Tripo-kept regions a bench master's finish. Each step is guarded:
- mirror polish;
- re-cut edges;
- even beads;
- exact symmetry, applied only when the design is symmetric.

It was tested on the cached CB05 tiger, the mermaid, the panther and the dragon (0 Tripo credits; Ubicloud runs 39544471515 and 39549144706, which reproduce each other exactly):
- **Surface noise** falls 3.5–5× on all four: 1.5–1.9 µm → 0.33–0.48 µm. That is inside the designer range (house bound 0.6; designer p90 0.35, max 0.95).
- **Edge radius:** crisper on the three pieces with soft edges: CB05 0.182 → 0.139 mm, mermaid 0.128 → 0.108, panther 0.155 → 0.111. The dragon was already at 0.101 and stays there. All are under the designer p90 of 0.165.
- **Castability is no worse** on all four: verdict and every check unchanged, thinnest wall within 0.01 mm. The volume is restored to 0.001 %.
- **The design is unchanged:** geometry judge MATCH 0.97–0.98 (finished vs input), photo silhouette IoU within 0.003.
- **Vision rubric verdict unchanged on all four:** the mermaid stays MATCH. CB05, the panther and the dragon were already PARTIAL before the finish, because of Tripo form errors (a frontal-rosette head, melted paws, two rings fused into one). A finish does not rebuild form.
- **House level:** CB05, the mermaid and the panther now grade house level. The dragon does not: its photo reads `mirror`, but Tripo fused the photo's two rings into one asymmetric body. Mirroring a half would erase 5 % of the surface, so `symmetry.harm` refused it, and its symmetry error stays 0.24 mm against the 0.11 bound.

The metrics are calibrated on the 49 designer STLs:
- **Designer files:** 46/49 are house level. The three misses are KOCANLı's filigree and `1.stl` (one file shipped twice), which are rough at the 0.12 mm scale.
- **Raw Tripo GLBs:** 12/15 fail. CB16 and CB17 are smooth at that scale; CB18 has no plain metal to measure.
- So the metric is a strong, but not perfect, separator.

| What | Where |
|---|---|
| Module | `engine/finish.py`: `finish.apply(mesh, spec) -> (mesh, report)` |
| Metrics | `engine/finish_surface.py`: `score`, `grade`, `HOUSE`, calibrated against the whole designer set. The launch gate's own `engine/finish_metrics.py` (#196, part C: engine vs the designer file of the same design) is reported by `apply` too (`report["gate_metrics"]`) |
| Self-check | `engine/test_finish.py`: synthetic known-answer shapes, plain asserts, about 2 min |
| Calibration and verification | `analysis/finish/calibrate.py`, `prep.py`, `verify.py`, `report.py`; workflow `finish` (Ubicloud `ubicloud-standard-8`) |
| Raw results | `analysis/finish/calibration.jsonl`, `analysis/finish/verify/*.json`, renders in `analysis/finish/img/` |
| Inputs | Designer STLs from release `training-data-v1`. Cached Tripo meshes (0 credits) from `bench-complex-v1` (CB05 and 11 more bench GLBs) and `complex-multiview` (the single-image mermaid, panther and dragon). The blind holdout was never touched |

## 1. What a house master does, and what `apply` does

The building blocks (#194) rebuild the standard parts as clean CAD. What stays Tripo-sculpted (figures, mermaids, panthers, dragons, organic forms) carries Tripo's skin:
- a wobble of 3–8 µm RMS at 0.1–0.3 mm;
- terraces: small steps 0.3–0.5 mm apart, most visible on plain bands;
- soft blob edges with a turn radius of 0.12–0.16 mm, against the designer's 0.05–0.08;
- lopsided figures;
- uneven beads.

`apply` finishes that metal the way a bench master does, in this order:

| Step | What it does | Limits |
|---|---|---|
| 1. Mirror polish (`polish`) | Builds a rolling-guidance normal field at 0.3 mm. Small, low-contrast structure (the wobble and the terraces) is removed. An intended edge, a large turn that persists at that scale, comes back sharp. Then a short bilateral pass over each face's own neighbours, then the vertex update (the vertices follow the normals) | each vertex moves ≤ 0.08 mm |
| 2. Crisp detail (`sharpen`, `unsharp`) | Soft edges: a face whose neighbourhood is two flanks joined by a soft transition takes its flank's normal (2-means of the normals). Then a normal-domain unsharp mask on feature regions (a turn > 30° within 0.2 mm) concentrates each turn where it is steepest. Uniform curvature (a cheek, a round body) has neither two flanks nor a curvature peak, so it is not faceted | ≤ 0.12 mm; features ≥ 0.25 mm kept and re-cut |
| 3. Even repeated elements (`regularise`) | Finds beads, milgrain and domed scales: bumps on a robust local base, one size family, in rows or fields. They are rebuilt to one diameter and height (spherical caps, measured against a base fitted around them) and, along each row, to an even pitch between the row's ends | ≤ 0.30 mm |
| 4. Volume | A uniform normal offset restores the input volume, so every section keeps its gauge (CONVENTIONS §4 floors) | |
| 5. Exact symmetry (`exact_mirror`) | Runs when the photo reads `mirror` and the mesh agrees (`symmetry.should_symmetrize`). The better-finished half is mirrored onto the other (`symmetry.mirror_half`, exact). It is kept only if `symmetry.harm` says nothing was erased | |
| 6. Guards | (a) No fold-overs: the vertex update is area-weighted, so slivers have no vote, and any vertex whose face flips is reverted. (b) The inward move is limited by each vertex's local wall (a 6-D KD query for the opposite skin): walls under 0.6 mm lose ≤ 5 % per skin. (c) The result must be watertight, with the volume within 1 % and castability no worse (verdict, every check, thinnest wall p1 not more than 0.02 mm thinner). If not, the ladder drops the last step and tries again; the input comes back only if even the polish fails | |

`spec.protect` (or `protect=`) takes a face mask or the rebuilt CAD parts as a mesh. Those faces are left untouched, so the step can run after #194's rebuild.

## 2. The metrics (`engine/finish_surface.py`)

All four are measured on area-uniform surface samples with their facet normals. A coarse designer STL and a 2 M-face Tripo mesh are therefore measured the same way.

| Metric | Definition | Why |
|---|---|---|
| `noise_um` | RMS residual of a local quadric fit within 0.12 mm, median over **plain metal**: neighbours' normals within 30° over 0.3 mm, and a curvature radius ≥ 0.24 mm. Also reported at 0.3 mm (`noise_coarse_um`) for the longer-wave terracing | The quadric absorbs the intended curvature; what remains is the surface wobble. At 0.12 mm a CAD export's facet chords barely register |
| `edge_radius_mm` | On **feature** points (normal turn > 30° within ~0.17 mm), the local turn radius 1 / max(angle / distance), from normals denoised over 0.05 mm; median | A crisp CAD edge turns within ~0.08 mm; a Tripo blob edge over 0.12–0.16 mm |
| `symmetry_rms_mm` | `symmetry.find_plane` on the left/right plane (rings: through the finger axis), RMS of the truncated mirror distance on the head | Graded only for a design read as `mirror` |
| `cv_size`, `cv_spacing` | Bumps standing out of a robust base, one size family, linked into rows or fields (rim gap < 1 diameter). Coefficient of variation of the size, and of the spacing to the nearest neighbour (and the second nearest when it is a true neighbour), re-measured on samples 2.5× finer | `n/a` without ≥ 8 elements in rows or fields: scattered spots are not a row |

## 3. Calibration: designer STLs (house level) vs raw Tripo GLBs (must fail)

| Metric | House bound | Designer min / median / p90 / max | Raw Tripo min / median / p90 / max |
|---|---|---|---|
| `noise_um` | ≤ 0.6 | 0 / 0.093 / 0.35 / 0.946 (n=49) | 0.168 / 1.53 / 1.82 / 1.9 (n=14) |
| `edge_radius_mm` | ≤ 0.25 | 0.053 / 0.0912 / 0.165 / 0.25 (n=49) | 0.101 / 0.142 / 0.164 / 0.181 (n=15) |
| `cv_size` | ≤ 0.21 | 0.0322 / 0.107 / 0.203 / 0.205 (n=21) | 0.122 / 0.155 / 0.172 / 0.172 (n=4) |
| `cv_spacing` | ≤ 0.26 | 0.118 / 0.197 / 0.236 / 0.251 (n=9) | 0.12 / 0.15 / 0.174 / 0.18 (n=2) |
| `symmetry_rms_mm` (symmetric designs) | ≤ 0.11 | 0.0042 / 0.0455 / 0.0741 / 0.0901 (n=16) | 0.0541 / 0.139 / 0.207 / 0.224 (n=2) |

### Per file

| Kind | File | noise µm | edge radius mm | beads/scales n | cv size | cv spacing | House level |
|---|---|---|---|---|---|---|---|
| designer | 14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-fr | 0.345 | 0.2115 | 12 | 0.0366 | None | yes |
| designer | 3alola-earning1__3alola-earning1-without.stl | 0.011 | 0.0556 | 0 | None | None | yes |
| designer | 3alola-earning1__3alola-earning1.stl | 0.011 | 0.0589 | 0 | None | None | yes |
| designer | R46__01.stl | 0.113 | 0.0576 | 0 | None | None | yes |
| designer | R46__02.stl | 0.077 | 0.0678 | 0 | None | None | yes |
| designer | designer__011.stl | 0.174 | 0.099 | 0 | None | None | yes |
| designer | designer__1_KOCANLi.stl | 0.946 | 0.1279 | 0 | None | None | no (noise_um) |
| designer | designer__20.stl | 0.214 | 0.0942 | 562 | 0.0918 | 0.1176 | yes |
| designer | designer__50.stl | 0.102 | 0.0927 | 880 | 0.1074 | 0.1317 | yes |
| designer | designer__51.stl | 0.094 | 0.0932 | 984 | 0.1035 | 0.1283 | yes |
| designer | designer__5_(7).stl | 0.112 | 0.0926 | 71 | 0.2017 | 0.2512 | yes |
| designer | designer__91.stl | 0.055 | 0.2206 | 15 | 0.1325 | None | yes |
| designer | designer__EE1.stl | 0.266 | 0.0812 | 43 | 0.203 | None | yes |
| designer | designer__EE2.stl | 0.317 | 0.0807 | 6 | None | None | yes |
| designer | designer__TAKIM_6.stl | 0.0 | 0.1047 | 6 | None | None | yes |
| designer | designer__TAKIM_6_R.stl | 0.042 | 0.0843 | 0 | None | None | yes |
| designer | dog-necklet__Ring_StarkHouse_175.stl | 0.097 | 0.0639 | 20 | 0.0863 | 0.1977 | yes |
| designer | dog-necklet__Ring_StarkHouse_185.stl | 0.093 | 0.0655 | 18 | 0.0829 | 0.2318 | yes |
| designer | dog-necklet__Ring_StarkHouse_195.stl | 0.088 | 0.0652 | 13 | 0.0798 | None | yes |
| designer | dog-necklet__Ring_StarkHouse_205.stl | 0.084 | 0.0651 | 13 | 0.1057 | None | yes |
| designer | dog-necklet__Ring_StarkHouse_215.stl | 0.08 | 0.065 | 15 | 0.1011 | 0.1974 | yes |
| designer | emerald-cut-diamond-eternity-band-ring__ADCAD-323.stl | 0.0 | 0.0912 | 0 | None | None | yes |
| designer | jcr-1009-goddess-of-the-sea-sterling-mermaid-ring__STL....st | 0.28 | 0.1098 | 246 | 0.1355 | 0.2245 | yes |
| designer | originals__03.stl | 0.256 | 0.08 | 5 | None | None | yes |
| designer | originals__1.stl | 0.743 | 0.0724 | 35 | 0.1844 | None | no (noise_um) |
| designer | originals__12#10010P.stl | 0.077 | 0.0776 | 4 | None | None | yes |
| designer | originals__1_(154).stl | 0.057 | 0.1471 | 0 | None | None | yes |
| designer | originals__1_(154)_(1).stl | 0.057 | 0.1471 | 0 | None | None | yes |
| designer | originals__1_(158).stl | 0.065 | 0.1059 | 11 | 0.2049 | None | yes |
| designer | originals__1_(168).stl | 0.057 | 0.1081 | 7 | None | None | yes |
| designer | originals__1_(173).stl | 0.096 | 0.2037 | 7 | None | None | yes |
| designer | originals__1_(180).stl | 0.059 | 0.053 | 0 | None | None | yes |
| designer | originals__1_(188).stl | 0.1 | 0.1076 | 4 | None | None | yes |
| designer | originals__1_(190).stl | 0.111 | 0.2435 | 0 | None | None | yes |
| designer | originals__1_(193).stl | 0.089 | 0.1095 | 0 | None | None | yes |
| designer | originals__1_(230).stl | 0.077 | 0.25 | 3 | None | None | yes |
| designer | originals__GLBR-0013.stl | 0.0 | 0.0745 | 3 | None | None | yes |
| designer | originals__GLBR-0020.stl | 0.001 | 0.0956 | 3 | None | None | yes |
| designer | originals__GLBR-0031.stl | 0.0 | 0.095 | 9 | 0.1826 | None | yes |
| designer | originals__GPD-0006.stl | 0.005 | 0.0621 | 0 | None | None | yes |
| designer | originals__Rg112Nf.stl | 0.252 | 0.0734 | 0 | None | None | yes |
| designer | originals__Ring008A1.stl | 0.335 | 0.0774 | 4 | None | None | yes |
| designer | originals__Ring021.stl | 0.258 | 0.0776 | 9 | 0.1414 | None | yes |
| designer | originals__a1.stl | 0.087 | 0.0939 | 343 | 0.0944 | 0.1815 | yes |
| designer | originals__dragon.stl | 0.061 | 0.0587 | 0 | None | None | yes |
| designer | originals__drnGNf.stl | 0.139 | 0.0728 | 12 | 0.0322 | None | yes |
| designer | rings-high-quality-jewelry-jewelry-ring-light-weight-3d-prin | 0.743 | 0.0724 | 35 | 0.1844 | None | no (noise_um) |
| designer | turkish-earring-exclusive-for-the-first-time__122.stl | 0.582 | 0.0987 | 0 | None | None | yes |
| designer | turkish-earring-exclusive-for-the-first-time__122_with_casti | 0.369 | 0.1556 | 8 | 0.2049 | None | yes |
| tripo | CB01 | 1.16 | 0.1436 | 0 | None | None | no (noise_um) |
| tripo | CB02 | 1.3 | 0.1492 | 0 | None | None | no (noise_um) |
| tripo | CB03 | 1.659 | 0.1694 | 51 | 0.1398 | 0.1805 | no (noise_um) |
| tripo | CB05 | 1.467 | 0.1806 | 0 | None | None | no (noise_um) |
| tripo | CB08 | 1.244 | 0.142 | 6 | None | None | no (noise_um) |
| tripo | CB09 | 0.935 | 0.1477 | 64 | 0.1725 | 0.1197 | no (noise_um) |
| tripo | CB11 | 1.673 | 0.1111 | 3 | None | None | no (noise_um) |
| tripo | CB13 | 1.896 | 0.1347 | 0 | None | None | no (noise_um) |
| tripo | CB16 | 0.168 | 0.13 | 5 | None | None | yes |
| tripo | CB17 | 0.192 | 0.1324 | 6 | None | None | yes |
| tripo | CB18 | None | 0.1402 | 0 | None | None | yes |
| tripo | CB21 | 1.652 | 0.1568 | 0 | None | None | no (noise_um) |
| tripo | dragon-single | 1.878 | 0.1007 | 0 | None | None | no (noise_um) |
| tripo | mermaid-single | 1.607 | 0.1281 | 8 | 0.1703 | None | no (noise_um) |
| tripo | panther-single | 1.592 | 0.1537 | 10 | 0.1216 | None | no (noise_um) |

**Designer files at house level: 46/49. Raw Tripo GLBs failing: 12/15.**


How the bounds were chosen (`finish_surface.HOUSE`):
- **`noise_um` ≤ 0.6.** Designer median 0.09, p90 0.35. Raw Tripo median 1.53. The fit radius moved from 0.3 to 0.12 mm after run 1: at 0.3 mm, coarse designer exports (10° facets on a 1 mm radius sag 3.8 µm) read up to 3.9 µm, and 19/49 designer files failed. Plain metal is decided at 0.3 mm and must be gently curved, so a 0.25 mm filigree wire never counts as plain.
- **`edge_radius_mm` ≤ 0.25, `cv_size` ≤ 0.21, `cv_spacing` ≤ 0.26:** the designer maxima, so every designer file is inside. These metrics alone do not separate raw Tripo from designers: some designer pieces are softly polished (1 (190) 0.24, 1 (230) 0.25), and designers grade their pavé and beads on purpose (cv up to 0.20). They catch a finish that leaves Tripo's soft edges, or one that makes beads more uneven.
- **`cv_spacing`** is measured along rows only (milgrain, bead rows, scale rows). A pavé field's shared beads are not a lattice, and the first version, which used the two nearest neighbours, failed 12 designer pavé files.
- **`symmetry_rms_mm` ≤ 0.11:** the maximum over the 16 designer rings that are symmetric by design (mirror match 1.0, score ≥ 0.95; `analysis/symmetry/calibration.json`). It is graded only when the photo reads `mirror`.


## 4. Verification: CB05 tiger, mermaid, panther, dragon (cached meshes, 0 Tripo credits)

| Piece | noise µm before → after | edge radius mm | cv size | cv spacing | symmetry rms mm | House level | Castability before → after | Thinnest wall p1 | Volume | Geometry (finished vs input) | Photo silhouette IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CB05 | 1.476 → 0.405 | 0.1819 → 0.139 | None → None | None → None | 1.1473 → 1.1541 | yes | warn → warn | 0.715 → 0.72 | 0.0 | match (0.9833) | 0.791 → 0.7886 |
| dragon | 1.878 → 0.364 | 0.1007 → 0.1016 | None → None | None → None | 0.2351 → 0.2403 (graded) | no | warn → warn | 0.165 → 0.158 | -1e-05 | match (0.9763) | 0.9061 → 0.9058 |
| mermaid | 1.607 → 0.478 | 0.1281 → 0.1082 | 0.1703 → None | None → None | 0.6636 → 0.6369 | yes | warn → warn | 0.358 → 0.37 | -0.0 | match (0.9713) | 0.5371 → 0.5361 |
| panther | 1.578 → 0.329 | 0.1547 → 0.1112 | 0.1277 → 0.0387 | None → None | 0.5661 → 0.5765 | yes | warn → warn | 0.393 → 0.412 | 0.0 | match (0.9821) | 0.5797 → 0.5794 |

The vision rubric (v3, `engine/judge.py`) is scored on these renders against the photo sent to Tripo, and recorded in `analysis/finish/judgments.json` (ledger #35):

| Piece | Vision rubric before | after | Weighted before → after |
|---|---|---|---|
| CB05 | PARTIAL | PARTIAL | 2.70 → 2.70 |
| mermaid | MATCH | MATCH | 3.00 → 3.00 |
| panther | PARTIAL | PARTIAL | 2.90 → 2.90 |
| dragon | PARTIAL | PARTIAL | 2.40 → 2.40 |

The launch gate's own finish metrics (`engine/finish_metrics.py`, #196 part C), reported by `apply` (`report["gate_metrics"]`, run 39549144706):

| Piece | surface noise µm (bar 20) | normal jitter ° (bar 4.5) | edge crispness (↑) | bead size cv | gate house bar before → after |
|---|---|---|---|---|---|
| CB05 | 5.2 → 1.82 | 2.2 → 1.21 | 0.302 → 0.399 | None → None | pass → pass |
| dragon | 5.79 → 4.4 | 5.46 → 2.39 | 0.306 → 0.387 | None → None | fail (normal_jitter_deg) → pass |
| mermaid | 5.76 → 3.32 | 4.27 → 2.29 | 0.335 → 0.377 | 0.197 → 0.161 | pass → pass |
| panther | 4.42 → 1.38 | 2.99 → 1.15 | 0.482 → 0.373 | 0.244 → 0.041 | pass → pass |

The dragon fails the gate's house bar before the finish (normal jitter 5.46° > 4.5) and passes after. The other three pass it before and after; the gate's bar is deliberately loose, because part C compares against the designer file of the same design. The panther's gate `edge_crispness` drops 0.48 → 0.37 while `edge_radius_mm` here improves 0.155 → 0.111. The two definitions differ: the gate's counts the share of each edge band that turns within 0.05 mm, while ours measures the turn radius on denoised normals, so the gate also counted Tripo's normal jitter as crisp turns.

Inputs and settings:
- **Inputs:** the same steps the job runs before this one (`analysis/finish/prep.py`): `job.load_glb`, `job.step_repair` with floor sheets on, then the ring frame at US 7. The ring frame comes from `pipeline.canonicalise`, or from `sculpt.figure_frame`'s bore when a tail crosses it (CB05). The dragon has no bore and keeps the nominal 22 mm.
- **Spec:** symmetry from the recorded photo readings: CB05, mermaid and panther `none`, dragon `mirror`.
- **Steps kept:** polish and crisp detail on all four, with nothing dropped by the ladder. No piece has a bead, milgrain or scale row that Tripo kept as separate bumps:
  - CB05's milgrain whiskers are melted into ridges;
  - the panther's 11 bumps in a row are under the 12 a scale row needs;
  - the mermaid's pavé dimples are a field, not rows.
  
  So `regularise` did not fire on these meshes. Its known-answer test is in `test_finish.py` (12 uneven beads: size cv 0.125 → 0.068, pitch cv 0.089 → 0.014).
- **Exact symmetry:** tried on the dragon only and refused by `symmetry.harm` (lost surface 5.1 %, bodies 4 → 7). In the self-check, a lopsided symmetric ring goes from 0.041 to 0.0008 mm rms.
- **Time:** 11–16 min per piece on `ubicloud-standard-8`, the two castability analyses included. Meshes are subdivided to ≤ 0.06 mm edges first, so CB05 and the panther come out at 2 M faces.

### Renders (Blender Cycles, `engine/render.py` final preset; before | after; looked at)


Each image is the same view of the same mesh, before (left) and after (right). The `_zoom` images are the 2× centre crop.

- **CB05 tiger.** The body, stripes and head reflect as clean polished metal; before, reflections broke up on the wobble. The stripe grooves, eyes, ears and crown are kept. At full view the change is subtle; at 2× it is clear.

  ![CB05 hero](finish/img/CB05_hero.jpg)
  ![CB05 hero 2x](finish/img/CB05_hero_zoom.jpg)
- **Mermaid.**
  - Torso, arms and the shank's band reflect continuously.
  - The scale outlines on the tail, the hair, the coral prongs and the seat rings on the shank are kept.
  - The melted dimple texture inside each tail scale is smoothed. That dimple texture is Tripo's melted pavé, which #194 rebuilds as seats.
  - Some speckle remains on the tail.

  ![mermaid three-quarter 2x](finish/img/mermaid_three_quarter_left_zoom.jpg)
  ![mermaid hero 2x](finish/img/mermaid_hero_zoom.jpg)
- **Panther.** Smoother body and band, slightly crisper edges along the back and the paws. Faint horizontal lines remain inside the band. The melted face and paws are form, not finish.

  ![panther hero 2x](finish/img/panther_hero_zoom.jpg)
- **Dragon.** Tripo's concentric terracing on the inner wing is gone, and the scales stay. Dark flecks remain where the terraces are deeper than the gauge-safe move (wing and lower limb).

  ![dragon hero 2x](finish/img/dragon_hero_zoom.jpg)
  ![dragon three-quarter](finish/img/dragon_three_quarter_left.jpg)

The render judge (`render_quality`) rates CB05, the mermaid and the panther catalogue on all 4 views, before and after. The dragon is 3/4 after the finish in both runs; before it, 2/4 in run 4 and 3/4 in run 5 (Cycles noise moves views near the floor). In run 1, before the fold-over fix, the polished dragon was 0/4. The cause is the `sharpness` floor (0.1287), which counts Tripo's surface noise as sharpness: the raw dragon scores 0.129, and the run 1 polish 0.119–0.121. That needs the render owners' attention (#194).


## 5. Hook for #194 (`engine/job.py` is theirs)

One line, after the region rebuild (`regions`) and before `lighten`, so the lightening scoop and the seats are cut into finished metal:

```python
mesh = keep('finish', steps.run('finish', lambda m: module('finish').apply(m, spec, protect=cad_parts), mesh, required=False, module_name='finish') or mesh)
```

`cad_parts` is the mesh (or list of meshes) of the parts #194 rebuilt as CAD; pass `None` when nothing was rebuilt. `apply` returns its input unchanged whenever a guard says no, and reports `verdict` pass/warn, so a failure never stops a job.

## 6. Limits and what is next

- **The finish cannot rebuild form.** The three PARTIAL verdicts (CB05's head, the panther's face and paws, the dragon's fused rings) need the region rebuild (#194) or multiview and part splits (#68). The finish only makes sure what stays Tripo looks hand-finished.
- **Deep terraces.** Where Tripo's steps exceed the safe move, a ghost of them remains: the move is capped at 0.08 mm, and a wall under 0.6 mm loses at most 5 % per skin. Removing them would need a local re-surface (an SDF re-mesh of the region), not vertex moves.
- **Repeated elements:** proven on known-answer shapes. Tripo melts milgrain into ridges and pavé into dimple fields, so there was nothing row-like to even out on these four. Rebuilding melted milgrain from the photo is a construction job (`lattice.milgrain`), not a finish.
- **Separation:** the metrics separate 12/15 raw Tripo GLBs from 46/49 designer files. CB16, CB17 and CB18 are smooth Tripo outputs at this scale, so for them form and the judge are the gate, not finish.
- **Render judge `sharpness` floor:** see §4, for the render owners.

## 7. In the ring job: `job.step_finish` (#312)

The finish now runs inside every job, as the `finish` step after `gallery` and `inlays` and before `lighten`. It
touches only the metal that is still the Tripo skin. Protected:
- every CAD face (seats, prongs, gallery, inlay cells, a rebuilt band or liner);
- the metal within `SEAT_GUARD_MM` of a stone;
- the finger hole.

The step keeps a ladder stage only when all of these hold: watertight, volume within 1 %, castability no worse, and
the ID within ±0.01 mm. A cheap bore bound (`job.bore_radius`) checks the ID; the exact `measure_id` runs only when
the bound exceeds 0.01. Data is in `analysis/finish_job/`. Every run below used the cached Phase 0/0b GLBs, at
0 credits.

| Job | Kept up to | Turn p95 | Chord p95 | Detail edge p95 | Castability p1 | ID moved | Finish s | Finish peak |
|---|---|---|---|---|---|---|---|---|
| H6 (`H6_job_fast.json`) | crisp detail | 25.3 → **20.1°** | 6.02 → **2.45 µm** | 0.071 → **0.050 mm** | 0.107 → 0.102 | 0.0 | 456 | 9.55 GB |
| H1 (`H1_job_fast.json`) | crisp detail | 25.0 → **19.6°** | 6.15 → **2.59 µm** | 0.079 → **0.061 mm** | 0.232 → 0.214 | 0.0 | 662 | 10.27 GB |
| H1 after the first two memory fixes (`H1_job_mem.json`) | crisp detail | **19.8°** | **2.61 µm** | **0.061 mm** | 0.221 → 0.220 | 0.0 | 877 | **8.83 GB** |

*Repeated elements* is dropped on both rings, because castability fails it: on H1 the thinnest wall p1 goes
0.22 → 0.02 mm. The turn bar (≤ 5°) still fails on the whole mesh. Boolean seams and facets dominate it
(`DETAIL_RESULTS.md` §4), so a turn bar that leaves out seams and designed features is still to come.

**Memory.** Per-function RSS on H1's work meshes, from `memprof.py`: `H1_memprof_before.txt` / `H1_memprof_after.txt`.
The baseline standalone is 1.1 GB; in the job it is 3.0 GB.

| Peak inside `finish.apply` | Before | After |
|---|---|---|
| `bilateral` (27 M face pairs as int64 lists and whole-length temporaries) | 4.53 GB | 2.51 GB (in blocks, int32; the same normals, 47 → 29 s) |
| The ladder: each rung's mirror and castability left ~2.5 GB of glibc arenas, three rungs | 9.75 GB | 6.19 GB (each rung freed: gc + `malloc_trim`; the mirror's caches and the kept stages' caches dropped) |
| **`step_finish` standalone** | **9.75 GB** | **6.19 GB**, the delivered STL the same byte for byte |

The H1 job above ran before the stage-cache drop (−0.35 GB standalone). What remains is castability itself, about
+3.7 GB on 2.3 M faces, and the mirror, about +2.5 GB. `job.release_memory`
runs between steps, so the job's peak is now the larger of `seats` (9.5 GB in the earlier run) and `finish`.

**Time.** On H1 the finish takes 11–15 min, against the 5 min target:
- polish 2 min, sharpen 2.7, unsharp 2.3, regularise 2.9;
- the wall map 1.2;
- each ladder rung about 2 min (mirror 50 s + castability 65 s).

The *repeated elements* rung always fails on these rings, so its regularise and its rung (about 5 min) are the next
saving.

**Why it failed, and the guard (`bda8a97`).** On H6's crisp-detail stage (`regularise_stages.py`,
`regularise_thin.py`, `H6_regularise_fit.json`) the only family found is a coarse "scale" row of 15 bumps (1.35 mm,
0.51 mm high): the seats, prongs and shoulders, not domes on a fair base. Its cap model asks for moves far past the
0.3 mm cap, so **60 % of the moved vertices sit at the cap and 16 % of the faces round them turn over**. Castability
reads those folds as walls: p1 0.102 → 0.014 mm, 143 → 35,748 samples under 0.06 mm, 99.4 % of them within 0.1 mm
of a folded face. It was a fold, not a thinned wall, so the wall map could not catch it.
- `regularise` now leaves a family as it is when more than `MAX_CLIPPED` (10 %) of its moves hit the cap or more
  than `MAX_FLIPPED` (2 %) of the faces round it fold. The synthetic bead plate in `test_finish` (0 % at the cap,
  0.2 % folded) is still evened.
- With no family applied there is no *repeated elements* stage, so the ladder's failing rung (mirror + castability,
  about 2 min) no longer runs. H6 `step_finish` (`H6_step_guard.json`): one rung, kept up to *crisp detail*,
  castability warn → warn, p1 0.107 → 0.134, ID 0.0, peak 3.6 GB standalone. The step took 935 s on this
  container, so the regularise pass itself (about 2 min) is the next saving, along with polish and sharpen.

**The regularise gate (`3dc9c4e`).** `regularise` evens beads, milgrain, granulation and domed scales. On H1 and
H6 it spent 1–2 min finding element families, then refused them (the seats and prongs are not domes on a fair
base). `finish.apply` now runs it only when the reading's `techniques` name one of those (`finish.REPEATED`). A spec
without `techniques` (no reading) still runs it. Full H6 job (`H6_job_gate.json`; cached GLBs, 0 credits): regularise
skipped, kept up to *crisp detail*, one ladder rung, castability warn → warn (p1 0.107 → 0.102), ID 0.0, finish
714 s on this container. The status is `partial` only because there is no Blender here (render stub).

**Exact-arithmetic speed-ups (`4dc2bab`).** `_cross` and `_centres` replace `np.cross` and `V[F].mean(1)`: the same
STL to the last bit, 767 → 721 s standalone (`H6_profile_gate.txt`). This container runs about 2× slower than the
one behind the 390 s profile, so the timings only compare within one container. What is left, in order:
- `sharpen` 186 s (`feature_faces`, called 4 times, 104 s; `two_flanks` 92 s);
- `vertex_update` 151 s, castability ×2 88 s, the mirror 59 s (refused on H6: 8 % of the metal lost);
- the wall map 53 s.

**The chunk loops on all cores (`finish._pmap`).** The finish's numpy work ran on one core of a 4-core runner. The
independent chunk loops now run on `FINISH_THREADS` threads (default: every core): the guidance rolls,
`feature_faces`, sharpen's `two_flanks`, unsharp, the wall map, `bilateral`'s row blocks and `vertex_update`'s
face and vertex blocks. numpy and cKDTree release the GIL. Each block is computed by the arithmetic it had alone, so
the result is the same bit for bit on 1 thread or many (`engine/test_finish_threads.py`). Bench: H6's delivered STL
subdivided to 0.06 mm, 2.18 M faces, `bench_stages.py`, `bench_exact_speedups.json`, this container:

| polish + sharpen + unsharp | polish | sharpen | unsharp | total |
|---|---|---|---|---|
| head `36570c7` | 119 s | 161 s | 110 s | 389 s |
| + threads (4 cores) | 47 | 80 | 58 | **185 s (−52 %)**, vertices identical after every stage |

End to end, `finish.apply` as `step_finish` calls it (`bench_apply.py`: refine local, no scoring, the bore protected)
on H6's delivered STL (136 k faces in, 1.22 M after `refine_local`): **452 s on 1 thread, 304 s on 4 (−33 %)**, the
same finished STL bit for bit, peak 3.5 → 3.9 GB. Both kept up to *polish* (a guard dropped *crisp detail*, so two
ladder rungs ran). What remains is mostly serial: castability (about 65 s per call on 1.2–2 M faces: `prepare` 28 s,
`check_print` 18 s, library calls) and the mirror.

**Castability inside the finish: the exact weld first (11:30Z run).** A profile of one guard call on H6's refined
skin (1.22 M faces) gave 93.5 s. Most of it, 56 s, was spent in repair-lite's 1e-5 mm weld. That weld pinched the
fine, full-precision skin into 12 open shells, and repair-lite then threw the result away for the exact-duplicate
weld, which closed it in 20 s.

The fix is in two parts:
- `castability.analyse(..., closed=True)` runs the exact weld first. The 1e-5 weld runs only if the exact one leaves
  an open shell. `finish.castability` passes `closed=True` for a watertight mesh, which is every input and rung the
  guard measures.
- `finish.apply(baseline=...)` keeps the input's castability and printer measure. `step_finish`'s second try, with
  a wider bore protected, reuses them instead of measuring the same mesh again.

Results:
- One castability call on the refined H6 skin: **93.5 → 41.2 s, the same report** (`cast_closed.py`,
  `cast_closed.json`). H6 and H1 as delivered (136 k / 345 k faces) give the same reports either way.
- End to end, `bench_apply.py` on H6 in this session, the old and new heads back to back: **448 → 350 s (−22 %)**.
  The finished STL is the same bit for bit (`--compare`: identical, max diff 0.0). Peak memory 3.93 → 3.08 GB.

**H2 and H3, full blind jobs on this branch** (head `4dc2bab`). Cached Phase 0/0b GLBs, `--budget 0` (0 credits),
4 cores. RSS was sampled every 0.5 s over the whole job. `before_after.py` measures `work/inlays.stl` against
`work/finish.stl`; data in `H2_job.json` and `H3_job.json`.

| Job | Kept up to | House noise µm (≤ 0.6) | Edge radius mm | House level | Chord p95 | Castability p1 | ID moved | Finish s | Finish peak | Job |
|---|---|---|---|---|---|---|---|---|---|---|
| H2 | crisp detail | 1.07 → **0.38** | 0.152 → 0.115 | fail → **pass** | 4.53 → **3.67 µm** | 0.134 → 0.133 | 0.0 (bound) | **189** | **3.2 GB** | 14.9 min, peak 4.9 GB (repair) |
| H3 | crisp detail | 2.07 → **0.40** | 0.141 → 0.110 | fail → **pass** | 4.27 → **3.67 µm** | 0.064 → 0.067 | 0.0 (bound) | **238** | **3.4 GB** | 12.2 min, peak 5.2 GB (repair) |

- **Both meet the ≤ 5 min and ≤ 8 GB targets.** Their marching-cubes skins are already dense (1,600–1,800 faces/mm²),
  so `refine_local` splits nothing. The finish runs on the input's 0.75–0.84 M faces. On H1 and H6 the refined mesh
  reaches 1.6–2.1 M faces, and the time and memory scale with that face count.
- `regularise` did not run: the readings name no beads, milgrain, granulation or scales (`3dc9c4e`). The symmetry
  mirror is not applied either, because both readings are asymmetric.
- The detail edge p95 is unchanged (H2 0.052 → 0.051, H3 0.046 → 0.046), and the designer floor passes on both.
- **Fixed: a few stretched facets failed the printer turn bar.** After the finish, H2 had **3 facet pairs in 997 k**
  wider than the 0.1 mm detail edge. `turn_wide_deg` / `turn_surface_deg` took their p95 (20.5°), so the delivered
  manifest read `printer_ready: fail` on a skin that passed before.
  - `detail_metrics.WIDE_MIN_SHARE` (0.1 % of the smooth pairs) now marks such a set as too few to be a surface:
    both numbers read 0, the same as when there are no wide pairs. H2 after the finish passes the printer bar.
  - New check: `test_detail_metrics` §12.
- The render step is the offline stub here, so both jobs read `partial`, as on main.

**The CB gate subset (complex benchmark).** CB designs run through `job.run_job` with finish, each on its cached
`bench-complex-v1` mesh, with the gate's order (US 7, 18k, recommended, the policy's first stone) and its recorded
bench reading. Driver: `analysis/finish_job/run_cb.py`. `--budget 0`, 0 credits, 4 cores and 16 GB in a cloud session.
`before_after.py` compares `work/inlays.stl` with `work/finish.stl`; the data is in `CB13_job.json` and `CB11_job.json`.

| Job | Kept up to | House noise µm (≤ 0.6) | Edge radius mm | House level | Chord p95 | Castability p1 | ID moved | Finish s | Finish peak | Job |
|---|---|---|---|---|---|---|---|---|---|---|
| CB13 | crisp detail | 1.79 → **0.57** | 0.130 → 0.106 | fail → **pass** | 4.73 → 4.70 µm | 0.485 → 0.468 (warn → warn) | 0.0 (bound) | 722 | 5.7 GB | 36 min, peak 5.9 GB |
| CB11 | crisp detail | 1.86 → **0.47** | 0.108 → 0.087 | fail → **pass** | 4.96 → 4.92 µm | 0.121 → 0.115 (warn → warn) | 0.0 (bound) | 787 | 5.8 GB | 110 min, peak 7.5 GB (lighten) |

- **Both deliver the finished skin with every guard passing:** watertight, volume change 0.0 %, castability no worse,
  ID unchanged, and no stage dropped. `refine_local` split nothing (1.85 M faces in and out), and neither the mirror
  (readings `symmetry: none`) nor `regularise` (no repeated elements read) ran.
- **Finish time is 12–13 min on these 1.85 M-face skins, against the 5 min target.** The memory target (≤ 8 GB) is
  met. Like H1/H6, the time scales with the face count.
- **CB11's `lighten` took 61 min** (3642 s) and saved 0 % (`open_back`). The finish left the face count unchanged, so
  this is lighten on a 1.85 M-face ring, not a cost of the finish. It belongs with the job-speed work.
- **The printer bar** is unchanged by the finish on both. CB11 passes it before and after. CB13 fails before and
  after on `turn_surface_deg` 38.5° (its designed facets are not read as feature lines), not on chord or edge.
- **CB01** was OOM-killed in `seats` at 13.9 GB on a 1.77 M-face ring, before the finish step, so it cannot be run in
  a 16 GB session.
- **CB03** spent more than 2 h (5.5 CPU-hours) in `seats`, still before the finish step. It was stopped, so this is a
  seats cost and is not measured here.
- **CB07 and CB08**, local runs by the parallel session (`CB07_job.json`, `CB08_job.json`):
  - **CB07:** applied, noise 1.56 → 0.39 µm, house level fail → pass, castability p1 0.173 → 0.167, ID 0.0, finish
    641 s. The job peaked at 12.9 GB.
  - **CB08:** the skin was already house level (noise 0.08 µm). The finish raised `turn_surface_deg` from 4.49° to
    7.71°, which would turn a passing printer grade into a failing one. That is why the ladder now refuses a rung
    that fails a printer grade the input passed (`e8349ed`).
- **CB14** (`CB14_job.json`, local, on the guarded head): delivers with the finish applied, kept up to *crisp
  detail*, nothing dropped. Noise 1.34 → 0.32 µm, house level fail → **pass**, edge radius 0.160 → 0.115 mm, chord p95
  5.45 → 3.70 µm, castability p1 0.719 → 0.726 (warn → warn), ID 0.0 (bound), volume 0.0 %, watertight. The printer
  turn failed before and after (6.69 → 8.52°), so the guard leaves it. **The finish took 1334 s on 2.95 M faces** (the
  first, interrupted run 1445 s), the slowest so far: the time scales with the face count. The finish step peaked at
  8.2 GB (system-wide sample), the job at 8.9 GB.
- **CB05** was OOM-killed in `seats` at 14.3 GB after about 2 h on 1.39 M faces, before the finish step, as CB01 was.
  Like CB01 and CB03, it can only be verified on a 64 GB gate runner.
- **Launch-gate run 18** (partial: CB07, CB08, CB14, CB05, guarded jobs on 64 GB runners, run 40254923983) had sat
  queued since 01:36Z as of 07:15Z, because the `jc-16` runners were not taking jobs.

## 8. Scope after full CAD (ledger #59, 2026-10-27)

**Still needed, on the mesh path only.** In the full-CAD job (PR #334, `cad_geometry`) a ring is built by `cad.plan`,
its organic figures by `cad.sculpt` as subdivision surfaces, and the job never calls `ring_geometry`, so
`step_finish` never runs on it (`test_job_cad.py` passes on #334 merged with this branch). The Tripo skin is
still delivered, and finish is its only polish, in three cases:
- a ring built without CAD (`run_job(cad=False)`, the default on #334);
- a PlanGap or any CAD failure, escalated to the mesh path (`report['cad_escalation']`);
- pendants, earrings and bracelets (`non_ring_geometry`; no CAD path yet, FULL_CAD order 3).

So the step stays as the escalation's safety net, already scoped to the skin (`on_skin`, CAD and seats frozen,
`FINISH_MIN_SKIN` skips a piece that is CAD). When the mesh path is retired for a category, its finish call goes
with it.

**In-session check after merging main** (CB13 cached GLB from `bench-complex-v1`, 0 credits, `run_cb.py`, 4 cores,
15 GB, peak 8.2 GB used): the job delivers (`partial` only because the render step had no Blender at that point);
finish applied, kept up to crisp detail, skin share 62.6 %, one try, ID moved 0.0 (bound), volume unchanged,
**251 s** (722 s in §7). `before_after.py` reproduces §7 exactly: house noise **1.79 → 0.574 µm** (fail → pass),
edge radius 0.130 → 0.106 mm, chord p95 4.73 → 4.70 µm (`finish_job/CB13_job_after_merge.json`).

![CB13 before | after](finish_job/img/CB13_hero_before_after.jpg)
![CB13 shoulder 3x](finish_job/img/CB13_hero_before_after_2x.jpg)

Looked at (preview preset, 1024 px): the ringed terracing Tripo leaves on the bezel shoulder and the shank is gone;
reflections still break into a fine speckle on the shoulder, and the form (soft bezel, lumpy shoulder) is Tripo's.
A finished mesh-path piece is better than raw Tripo but is not CAD quality, which is why it is only the fallback.

## Run it

```bash
uv run python engine/test_finish.py                                   # self-check, ~3 min
uv run python analysis/finish/verify.py CB05 CB05.glb CB05.input.png none out --render
uv run python analysis/finish/calibrate.py --designer <flat STL dir> --out rows.jsonl
uv run python analysis/finish/report.py                               # the tables above
uv run python analysis/finish_job/before_after.py <job_dir> <out.json> inlays [rss.txt]   # a JOB_KEEP_WORK=1 job
```
Workflow `finish` (Ubicloud): `analysis/finish/rerun.txt` selects the run. Empty means calibrate + verify; `calibrate` or `verify` runs one half; `publish <run id>` re-publishes a run's artifacts.

