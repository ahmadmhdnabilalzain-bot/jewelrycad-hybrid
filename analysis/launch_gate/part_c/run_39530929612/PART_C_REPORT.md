# Launch gate part C: **FAIL**

Engine `4f39f43`, 2026-10-21T03:09:20Z. Rule (analysis/LAUNCH_GATE.md §5): every pair with a designer STL runs, the engine is not worse than the designer on any axis beyond the tolerance, every engine output is at the house bar, the blind judge prefers the designer on ≤ 50 % of the pairs, and our finish is indistinguishable from the high-jewelry reference. Cached meshes only, 0 Tripo credits.

| Pairs | Not worse on every axis | Worse on an axis | Holdout awaiting score-c | Not runnable | Crashed | No engine output | Failures |
|---|---|---|---|---|---|---|---|
| 36 | 0 | 11 | 4 | 16 | 0 | 5 | **32** |

## Per axis (pairs where the engine is not worse)

| Axis | Not worse | Compared |
|---|---|---|
| fidelity | 6 | 11 |
| surface | 0 | 11 |
| stone_setting | 2 | 11 |
| castability | 7 | 11 |
| weight | 3 | 11 |
| wearability | 11 | 11 |
| render | 0 | 11 |
| house_finish | 6 | 11 |

Engine outputs at the absolute house bar: **12/15**.

## Blind A/B judge

| Question | Engine preferred | Designer preferred | Tie | Judged | Designer share |
|---|---|---|---|---|---|
| factory | 0 | 11 | 0 | 11 | 1.0 |
| buyer | 1 | 10 | 0 | 11 | 0.909 |
| finish | 0 | 11 | 0 | 11 | 1.0 |

House reference (finish indistinguishable from VCA / Cartier / Graff / Bulgari catalogue shots): 0/0 judged.

## Per pair

| Pair | Kind | Piece | Outcome | fidelity | surface | stone_setting | castability | weight | wearability | render | house_finish | A/B (factory, buyer) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| adcad323 | training | ring.eternity.half | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| crossrod | training | pendant.geometric | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| dragon | training | ring.signet | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| earring122 | training | earring.drop | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| fivestone | training | ring.five_stone | worse | ✅ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ✅ | designer, designer |
| glbr0013 | training | bracelet.line.bar_link | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| glbr0020 | training | bracelet.station | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| glbr0031 | training | bracelet.tennis | no_output | — | — | — | — | — | — | — | — | —, — |
| gpd0006 | training | pendant.solitaire | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| mermaid | training | ring.figurative | worse | ❌ | ❌ | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ | designer, designer |
| neck10010 | training | pendant.charm.key | no_output | — | — | — | — | — | — | — | — | —, — |
| panther | training | ring.figurative | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| pavedome | training | ring.cocktail.dome | worse | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | designer, designer |
| r46 | training | ring.cocktail | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| rg112 | training | ring.signet | worse | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | designer, designer |
| rg154 | training | ring.fashion.motif | worse | ✅ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ | designer, engine |
| rg158 | training | ring.fashion.motif | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| rg168 | training | ring.halo | worse | ✅ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ✅ | designer, designer |
| rg173 | training | ring.bypass | worse | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ | designer, designer |
| rg180 | training | ring.cluster | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| rg188 | training | ring.cluster | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| rg190 | training | ring.fashion.wire | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| rg193 | training | ring.fashion.motif | worse | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ❌ | ❌ | designer, designer |
| rg230 | training | ring.fashion.wire | worse | ✅ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ | designer, designer |
| ring008 | training | ring.cocktail | worse | ✅ | ❌ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | designer, designer |
| ring021 | training | ring.solitaire | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| scrollband | training | ring.band.wide | worse | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ | ❌ | ❌ | designer, designer |
| stark | training | ring.signet.mens | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| sunflower | training | ring.figurative | not_runnable: no cached Tripo mesh of this photo (never generated) | — | — | — | — | — | — | — | — | —, — |
| H1 | holdout | ring.halo | engine_only | — | — | — | — | — | — | — | — | —, — |
| H2 | holdout | ring.cluster | engine_only | — | — | — | — | — | — | — | — | —, — |
| H3 | holdout | ring.fashion.motif | engine_only | — | — | — | — | — | — | — | — | —, — |
| H4 | holdout | bracelet.station | no_output | — | — | — | — | — | — | — | — | —, — |
| H5 | holdout | pendant.drop | no_output | — | — | — | — | — | — | — | — | —, — |
| H6 | holdout | ring.solitaire.accented | engine_only | — | — | — | — | — | — | — | — | —, — |
| H7 | holdout | earring.drop | no_output | — | — | — | — | — | — | — | — | —, — |

## Axis detail

### fivestone

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.9 | 4.0 | not worse: rubric 3.9 vs 4.0 (tol 0.25) |
| surface | noise_um 2.58, crispness 0.504 | noise_um 1.24, crispness 0.781 | WORSE: noise 2.58 vs 1.24 µm; edge crispness 0.504 vs 0.781 |
| stone_setting | coverage 1.0, seat_d_cv 0.085, seat_depth_cv 0.116, seats 10 | coverage 1.0, seat_d_cv 0.053, seat_depth_cv 0.03, seats 5 | WORSE: 5 stones read; seats 10 vs 5 |
| castability | warn | warn | not worse: warn vs warn |
| weight | 3.521 | 3.641 | not worse: 18k 3.521 g vs 3.641 g at the order ID |
| wearability | sharp 0.0022, id_mm 17.323997842924722 | sharp 0.0043, id_mm 17.33376996709959 | not worse: sharp convex edges 0.0022 vs 0.0043; ID 17.323997842924722 vs order 17.3196 |
| render | 3.5 | 4.667 | WORSE: render rubric 3.5 vs 4.667 |
| house_finish | symmetry_error_mm 0.0081, repeated_size_cv 0.054, repeated_spacing_cv 0.009 | symmetry_error_mm 0.0033, repeated_size_cv 0.048, repeated_spacing_cv 0.033 | not worse: symmetry 0.0081 vs 0.0033 mm; repeated_size_cv 0.054 vs 0.048; repeated_spacing_cv 0.009 vs 0.033; house bar PASS |

### mermaid

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 2.5 | 3.8 | WORSE: rubric 2.5 vs 3.8 (tol 0.25) |
| surface | noise_um 5.18, crispness 0.462 | noise_um 2.46, crispness 0.682 | WORSE: noise 5.18 vs 2.46 µm; edge crispness 0.462 vs 0.682 |
| stone_setting | coverage 1.0, seat_d_cv 0.33, seat_depth_cv 0.48, seats 785 | coverage 1.0, seat_d_cv 1.295, seat_depth_cv 0.873, seats 433 | not worse: 151 stones read; seats 785 vs 433 |
| castability | warn | warn | not worse: warn vs warn |
| weight | — | — | WORSE: 18k None g vs None g at the order ID |
| wearability | sharp 0.0116, id_mm 17.31838644011729 | sharp 0.0136, id_mm 16.56472422494601 | not worse: sharp convex edges 0.0116 vs 0.0136; ID 17.31838644011729 vs order 17.3196 |
| render | 3.5 | 4.667 | WORSE: render rubric 3.5 vs 4.667 |
| house_finish | symmetry_error_mm 0.4743, repeated_size_cv 0.2, repeated_spacing_cv 0.6 | symmetry_error_mm 0.1272, repeated_size_cv 0.146, repeated_spacing_cv 0.301 | WORSE: symmetry 0.4743 vs 0.1272 mm; repeated_size_cv 0.2 vs 0.146; repeated_spacing_cv 0.6 vs 0.301; house bar PASS |

### pavedome

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 1.7 | 3.65 | WORSE: rubric 1.7 vs 3.65 (tol 0.25) |
| surface | noise_um 6.13, crispness 0.734 | noise_um 0.27, crispness 0.694 | WORSE: noise 6.13 vs 0.27 µm; edge crispness 0.734 vs 0.694 |
| stone_setting | coverage 1.0, seat_d_cv 0.317, seat_depth_cv 0.781, seats 252 | coverage 1.0, seat_d_cv 0.313, seat_depth_cv 0.487, seats 277 | WORSE: 200 stones read; seats 252 vs 277 |
| castability | fail | warn | WORSE: fail vs warn |
| weight | 16.96 | 6.584 | WORSE: 18k 16.96 g vs 6.584 g at the order ID; engine thickness FAIL (under the gauge floor) |
| wearability | sharp 0.0267, id_mm 17.31898066981683 | sharp 0.0384, id_mm 16.827560082857122 | not worse: sharp convex edges 0.0267 vs 0.0384; ID 17.31898066981683 vs order 17.3196 |
| render | 2.333 | 4.0 | WORSE: render rubric 2.333 vs 4.0 |
| house_finish | symmetry_error_mm 2.0389, repeated_size_cv 0.112, repeated_spacing_cv 0.63 | symmetry_error_mm 0.8639, repeated_size_cv 0.079, repeated_spacing_cv 0.203 | WORSE: repeated_size_cv 0.112 vs 0.079; repeated_spacing_cv 0.63 vs 0.203; house bar FAIL: castability |

### rg112

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.6 | 4.0 | WORSE: rubric 3.6 vs 4.0 (tol 0.25) |
| surface | noise_um 3.64, crispness 0.205 | noise_um 0.66, crispness 0.753 | WORSE: noise 3.64 vs 0.66 µm; edge crispness 0.205 vs 0.753 |
| stone_setting | seat_d_cv 0.434, seat_depth_cv 0.283, seats 34 | seat_d_cv 0.546, seat_depth_cv 0.459, seats 76 | not worse: no stones in the reading |
| castability | warn | warn | not worse: warn vs warn |
| weight | 5.492 | 6.847 | not worse: 18k 5.492 g vs 6.847 g at the order ID |
| wearability | sharp 0.0044, id_mm 17.321509643981653 | sharp 0.0254, id_mm 18.176466608232698 | not worse: sharp convex edges 0.0044 vs 0.0254; ID 17.321509643981653 vs order 17.3196 |
| render | 3.167 | 4.667 | WORSE: render rubric 3.167 vs 4.667 |
| house_finish | symmetry_error_mm 0.0564 | symmetry_error_mm 0.0584 | not worse: symmetry 0.0564 vs 0.0584 mm; house bar PASS |

### rg154

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.25 | 2.6 | not worse: rubric 3.25 vs 2.6 (tol 0.25) |
| surface | noise_um 5.75, crispness 0.257 | noise_um 4.67, crispness 0.999 | WORSE: noise 5.75 vs 4.67 µm; edge crispness 0.257 vs 0.999 |
| stone_setting | coverage 0.5, seat_d_cv 0.417, seat_depth_cv 0.373, seats 6 | coverage 1.0, seat_d_cv 0.72, seat_depth_cv 0.159, seats 16 | WORSE: 12 stones read; seats 6 vs 16 |
| castability | warn | pass | WORSE: warn vs pass |
| weight | 2.072 | — | WORSE: 18k 2.072 g vs None g at the order ID |
| wearability | sharp 0.0032, id_mm 17.32101913981918 | sharp 0.0489, id_mm 17.283608355514207 | not worse: sharp convex edges 0.0032 vs 0.0489; ID 17.32101913981918 vs order 17.3196 |
| render | 3.5 | 4.5 | WORSE: render rubric 3.5 vs 4.5 |
| house_finish | symmetry_error_mm 0.4449, repeated_size_cv 0.176, repeated_spacing_cv 0.49 | symmetry_error_mm 0.4179, repeated_size_cv 0.126, repeated_spacing_cv 0.583 | not worse: repeated_size_cv 0.176 vs 0.126; repeated_spacing_cv 0.49 vs 0.583; house bar PASS |

### rg168

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.8 | 3.05 | not worse: rubric 3.8 vs 3.05 (tol 0.25) |
| surface | noise_um 3.45, crispness 0.104 | noise_um 3.13, crispness 0.883 | WORSE: noise 3.45 vs 3.13 µm; edge crispness 0.104 vs 0.883 |
| stone_setting | coverage 0.455, seat_d_cv 0.67, seat_depth_cv 0.411, seats 5 | coverage 1.0, seat_d_cv 1.136, seat_depth_cv 0.415, seats 13 | WORSE: 11 stones read; seats 5 vs 13 |
| castability | warn | warn | not worse: warn vs warn |
| weight | 2.234 | 2.325 | not worse: 18k 2.234 g vs 2.325 g at the order ID |
| wearability | sharp 0.0011, id_mm 17.318894707567495 | sharp 0.0541, id_mm 17.294068136590532 | not worse: sharp convex edges 0.0011 vs 0.0541; ID 17.318894707567495 vs order 17.3196 |
| render | 3.5 | 4.333 | WORSE: render rubric 3.5 vs 4.333 |
| house_finish | symmetry_error_mm 0.0523 | symmetry_error_mm 0.0577 | not worse: symmetry 0.0523 vs 0.0577 mm; house bar PASS |

### rg173

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 2.25 | 3.0 | WORSE: rubric 2.25 vs 3.0 (tol 0.25) |
| surface | noise_um 4.51, crispness 0.52 | noise_um 2.61, crispness 1.0 | WORSE: noise 4.51 vs 2.61 µm; edge crispness 0.52 vs 1.0 |
| stone_setting | coverage 0.25, seats 2 | coverage 1.0, seat_d_cv 0.404, seat_depth_cv 0.03, seats 8 | WORSE: 8 stones read; seats 2 vs 8 |
| castability | warn | pass | WORSE: warn vs pass |
| weight | 2.548 | — | WORSE: 18k 2.548 g vs None g at the order ID |
| wearability | sharp 0.0066, id_mm 17.319600453175543 | sharp 0.0578, id_mm 17.274071522118238 | not worse: sharp convex edges 0.0066 vs 0.0578; ID 17.319600453175543 vs order 17.3196 |
| render | 3.167 | 4.333 | WORSE: render rubric 3.167 vs 4.333 |
| house_finish | symmetry_error_mm 0.4497, repeated_size_cv 0.101, repeated_spacing_cv 0.115 | symmetry_error_mm 0.2922, repeated_size_cv 0.231, repeated_spacing_cv 0.297 | not worse: repeated_size_cv 0.101 vs 0.231; repeated_spacing_cv 0.115 vs 0.297; house bar PASS |

### rg193

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.65 | 3.15 | not worse: rubric 3.65 vs 3.15 (tol 0.25) |
| surface | noise_um 4.7, crispness 0.229 | noise_um 2.76, crispness 1.0 | WORSE: noise 4.7 vs 2.76 µm; edge crispness 0.229 vs 1.0 |
| stone_setting | coverage 1.0, seat_d_cv 0.597, seat_depth_cv 0.538, seats 24 | coverage 1.0, seat_d_cv 0.305, seat_depth_cv 0.164, seats 21 | WORSE: 7 stones read; seats 24 vs 21 |
| castability | warn | warn | not worse: warn vs warn |
| weight | 1.561 | — | WORSE: 18k 1.561 g vs None g at the order ID |
| wearability | sharp 0.004, id_mm 17.31936160241533 | sharp 0.0855, id_mm 17.297667187842027 | not worse: sharp convex edges 0.004 vs 0.0855; ID 17.31936160241533 vs order 17.3196 |
| render | 3.833 | 4.333 | WORSE: render rubric 3.833 vs 4.333 |
| house_finish | symmetry_error_mm 0.3323, repeated_size_cv 0.097, repeated_spacing_cv 0.523 | symmetry_error_mm 0.2912, repeated_size_cv 0.031, repeated_spacing_cv 0.19 | WORSE: repeated_size_cv 0.097 vs 0.031; repeated_spacing_cv 0.523 vs 0.19; house bar PASS |

### rg230

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.75 | 4.0 | not worse: rubric 3.75 vs 4.0 (tol 0.25) |
| surface | noise_um 5.42, crispness 0.881 | noise_um 2.37, crispness 1.0 | WORSE: noise 5.42 vs 2.37 µm; edge crispness 0.881 vs 1.0 |
| stone_setting | coverage 1.0, seat_d_cv 0.428, seat_depth_cv 0.121, seats 11 | coverage 1.0, seat_d_cv 0.234, seat_depth_cv 0.143, seats 5 | WORSE: 1 stones read; seats 11 vs 5 |
| castability | warn | pass | WORSE: warn vs pass |
| weight | 1.157 | — | WORSE: 18k 1.157 g vs None g at the order ID |
| wearability | sharp 0.02, id_mm 17.32013039346429 | sharp 0.0134, id_mm 17.279482530945423 | not worse: sharp convex edges 0.02 vs 0.0134; ID 17.32013039346429 vs order 17.3196 |
| render | 3.333 | 4.333 | WORSE: render rubric 3.333 vs 4.333 |
| house_finish | symmetry_error_mm 0.1931, repeated_size_cv 0.187, repeated_spacing_cv 0.937 | symmetry_error_mm 0.2446, repeated_size_cv 0.336, repeated_spacing_cv 0.583 | WORSE: repeated_size_cv 0.187 vs 0.336; repeated_spacing_cv 0.937 vs 0.583; house bar FAIL: normal_jitter_deg |

### ring008

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 3.3 | 3.0 | not worse: rubric 3.3 vs 3.0 (tol 0.25) |
| surface | noise_um 3.35, crispness 0.022 | noise_um 1.27, crispness 1.0 | WORSE: noise 3.35 vs 1.27 µm; edge crispness 0.022 vs 1.0 |
| stone_setting | coverage 1.0, seat_d_cv 0.186, seat_depth_cv 0.044, seats 25 | coverage 1.0, seat_d_cv 0.118, seat_depth_cv 0.0, seats 20 | WORSE: 16 stones read; seats 25 vs 20 |
| castability | warn | warn | not worse: warn vs warn |
| weight | 2.048 | 1.277 | WORSE: 18k 2.048 g vs 1.277 g at the order ID |
| wearability | sharp 0.0008, id_mm 17.316912097062435 | sharp 0.0622, id_mm 18.533590473009095 | not worse: sharp convex edges 0.0008 vs 0.0622; ID 17.316912097062435 vs order 17.3196 |
| render | 3.167 | 4.167 | WORSE: render rubric 3.167 vs 4.167 |
| house_finish | symmetry_error_mm 0.0106 | symmetry_error_mm 0.0159 | not worse: symmetry 0.0106 vs 0.0159 mm; house bar PASS |

### scrollband

| Axis | Engine | Designer | Verdict |
|---|---|---|---|
| fidelity | 1.75 | 3.8 | WORSE: rubric 1.75 vs 3.8 (tol 0.25) |
| surface | noise_um 5.09, crispness 0.462 | noise_um 0.5, crispness 1.0 | WORSE: noise 5.09 vs 0.5 µm; edge crispness 0.462 vs 1.0 |
| stone_setting | coverage 1.0, seat_d_cv 0.352, seat_depth_cv 0.387, seats 604 | coverage 1.0, seat_d_cv 0.634, seat_depth_cv 0.204, seats 68 | WORSE: 4 stones read; seats 604 vs 68 |
| castability | warn | warn | not worse: warn vs warn |
| weight | — | 7.923 | WORSE: 18k None g vs 7.923 g at the order ID |
| wearability | sharp 0.0205, id_mm 17.31968045109539 | sharp 0.03, id_mm 18.983322172959184 | not worse: sharp convex edges 0.0205 vs 0.03; ID 17.31968045109539 vs order 17.3196 |
| render | 3.0 | 4.333 | WORSE: render rubric 3.0 vs 4.333 |
| house_finish | symmetry_error_mm 0.1146, repeated_size_cv 0.097, repeated_spacing_cv 0.701 | symmetry_error_mm 0.0148 | WORSE: symmetry 0.1146 vs 0.0148 mm; house bar PASS |

