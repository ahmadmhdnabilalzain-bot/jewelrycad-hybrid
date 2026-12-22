# Complex seats: stone detection and seats on the complex benchmark (#113, #67)

> 2026-12-22: feeder counts and the limit 21.85 below predate the re-baseline. The limit is `castability.MAX_FEEDERS` (16) and
> dragon measures 13 (`engine/castability_proven.json`), so a piece called near the limit here is over it.

Written 2026-10-20 by agent gap-seats-complex (issues #113, #67; PR #124). Founder rules #48 (the mermaid ring is
the minimum difficulty), #49 (no paying to learn: cached Tripo only), #31 (no human judges), #35 (the vision judge
in development is a Claude session).

**Answer.** **The exit is not met: 3 of the 8 stone pieces get correct seats (CB01, CB03, CB05), not 8.**
- **Detection (#113)** finds the pavé fields and the single stones on all 8 cached Tripo meshes. It measures the
  melee width within 0.1 mm on the synthetic and mermaid checks.
- **The builder (#67)** cuts real freeform pavé on the doubly curved sculpt: hex-packed seats, through-holes or
  open backs, beads, measured skin 0.6–0.9. On the three passing pieces every re-measured check passes,
  castability gets no worse, and the judge sees the stones where the photo has them.
- **Two more pieces now pass every seat check and the judge's layout bar, but fail castability flow:**
  - CB16: its solid head is pre-hollowed first, so skin p50 is 0.91 and the plate is ≥ 0.40 under 100 % of the
    seats.
  - CB21.

  The pavé cavities split the piece into more hot-spot masses than a sprue tree carries: 29 and 33 feeders
  against the proven limit of 21.85.
- **The other three are limited by the AI form:**
  - CB17's fused, splayed pair cannot be hollowed from one side (#68).
  - CB02's and CB09's lumpy tiles and petals hold only scattered stones (judge stone layout 2).

The next steps are a pavé-aware sprue/flow repair, separate parts (#68) and the photo reading of the stone
layout, not more seat rules. Every piece is measured and judged in section 4.

Data: the cached Tripo meshes of release `bench-complex-v1` (`bench_repaired_stl.zip`) and the exact Tripo uploads
(`CBxx.input.png`). **No Tripo credits were spent.** `holdout_targets.zip` was never downloaded.

## 1. The set

The benchmark generated 12 designs. The designer readings (`analysis/bench_complex/readings.json`) give stones to
**8** of them: CB01 panther ring, CB02 Serpenti, CB03 hedgehog, CB05 tiger, CB09 lotus, CB16 panther pendant,
CB17 panther earrings, CB21 panther cuff. CB08, CB11, CB13 and CB18 have no stones. `COMPLEX_BENCHMARK.md` §3
says "0 of 9 stone pieces"; the readings and the judgments (stone_layout ≤ 2 on exactly these 8) count 8, so the
exit "at least 8 of 9" is read here as **8 of 8**.

## 2. Detection (`engine/seat_detect.py`, #113)

Tripo melts pavé into a bump-and-groove texture whose rhythm is the stone pitch, and models a set stone as a dome
of metal. The detector measures both on the mesh and places them with the photo.

1. **Texture.** Dense samples (0.05 mm). E = the RMS residual of a local quadric fitted over 0.8 mm: smooth
   curvature (a dome, a shank edge, a fillet) goes into the quadric, the melted stones do not. A band-pass or
   plain energy measure lit up every shank edge on CB01; the quadric residual does not (E p50 on smooth sculpt
   0.005–0.007, melted pavé 0.012–0.03).
2. **The photo-matched pose.** The judge's view-sphere silhouette search, the 6 best distinct poses refined on a
   5° grid at 256 px and ranked by IoU less the outline's p95 distance. At 96 px the hedgehog's mirror pose won;
   at 256 px the right one wins (IoU 0.96).
3. **Where the stones are.** Two sources, both projected onto the visible samples through that pose:
   - **The reader's stone locations** (`analysis/complex_seats/stone_regions.json`): a polygon per pavé field
     and a point per single stone, in percent of the photo. This is part of the understanding step's reading
     (ledger #35: a Claude session now, the vision API at launch), read from the photo alone.
   - **Photo sparkle**, used when no reading is given: bright glints per mm² (pavé 2.7–3.1 at p50 on the bench,
     polished gold 0.2–0.6). It works on gold pieces and on pavé-dominated ones (CB01, CB02, CB09, CB21) but
     not on polished white gold (CB03's pyramids glint like diamonds) or chased gold (CB05's fur), which is why
     the reading carries the locations.
   The visible label is grown into the hidden side through textured samples, 0.4 mm at a time up to 4 mm,
   never across a 35° crease and never through a visible non-pavé sample; then closed on the surface (0.6 mm).
   Ring bore faces never take pavé.
4. **Stone width.** Local maxima of the band-passed height inside a field are the melted stone tops. Their
   density gives the hex pitch √(A / (n √3/2)) (the nearest-neighbour p50 is shortened by noise maxima); the
   stone is pitch − 0.05, snapped to the melee table.
5. **Matching to the DesignSpec.** Pavé groups take the fields; single stones take the reader's points (or, with
   no reading, the domes: the centre is the largest).
6. `seat_mm(det)` feeds `recommend.recommend(seat_mm=…)`, which keeps a measured width within 0.5–2× of the
   photo-ratio size.

## 3. Seats (`engine/complex_seats.py` on `surface_pave` / `seats`, #67)

- **Pavé fields** → `surface_pave.surface_pave` per field, with the stone type's construction rules
  (`stone_policy`: hole ratio, cone angle, cast in place or set after): freeform hex packing, `round_seat_cutter`
  seats with through-holes, `bead_pin` beads Ø 0.35–0.45, skin 0.8 (the middle of the designers' 0.6–0.9),
  open back.
- **Edge margin.** Rimmed fields keep the calibrated rim (D/2 + 0.35, pavedome). On a figure the pavé runs to the
  motif's edge with only a border bead: D/2 + half a bead (≈ D/2 + 0.2). CB03's 5 mm face took 1 stone with the
  tile rim and 25 with the figure rule.
- **Count fit.** The reading counts the stones. When a field holds a count more than 15 % off, the size steps to
  D·√(placed / read) (melee table, 0.8–2.0, within 0.5–2× of the photo size), as a designer graduates the melee
  to the form: CB01 0.9 → 1.1 mm (205 → 140 stones; the reading says 1.0–1.3).
- **Solid figures.** A cavity behind the skin may open only where its exit is hidden: within the bore on a ring,
  the back of a pendant or earring. On a solid ring head whose back is far (CB05's tiger, 16 mm), each seat gets
  a pocket under the skin and a Ø 0.7 drain to the finger side, cut only where the tube runs in metal and comes
  out in the bore or under the head facing the band.
- **Guards.** A seat build must not add a body (a cut through a thin neck) or a castability FAIL that the AI form
  did not have. Fields near a new fail are rebuilt with the back kept closed for the stones near the defect only
  (two rounds).
- **Finish.** manifold3d `simplify` at 5–10 µm and zero-volume shells dropped, kept as soon as castability's own
  reader (float32, like the delivered STL) sees a closed solid; otherwise `repair.repair`'s remesh, then the face
  budget. Grazing cuts on an AI surface leave vertices closer than float32 resolution; welded, they gave
  castability "no closed solid" on CB03 and CB05.
- **Measured, not reported** (`complex_seats.measure`, used by `verify.check_stone_seats`): plate ≥ 0.40 under
  ≥ 95 % of the seats (metal under each seat cone just outside its hole, 6 directions), the median skin between
  neighbouring seats in 0.6–0.9 (± 0.05), pitch p50 within stone + 0.05–0.25, beads ≥ 0.33, no girdle overlaps
  (`surface_pave.girdle_clashes` on the built frames), hole ratio 0.3–0.55.
- **Fancy and cabochon singles** (marquise, pear, cabochon eyes and noses) are placed as gems on their located
  point; stone_policy cuts seats for rounds only, so the setter cuts them. Round singles get `seats.seat_only`.

### Fixes to merged modules found on these meshes

| module | fix |
|---|---|
| `surface_pave` | seat cutters and beads at the melee tessellation (#101): a 150-stone field went from 4.8 M faces / 6.3 GB to 0.6 M / 2.1 GB |
| `surface_pave` | girdle clashes checked at the girdles' real height (S − 0.33 D), not on S: on a 2 mm snout the girdles are closer |
| `surface_pave` | cavity sag from the local convex radius (rc² / 2R; the rule's 0.05 assumed R ≥ 3); the hole reaches the sagged cavity top (no 9 µm membrane) |
| `surface_pave` | `back_exit_ok` (open back to a hidden exit up to 16 mm), `closed_near` (keep the back closed near a defect) |
| `surface_pave` | a cavity never reaches under a neighbour whose back stays closed or whose seat plane steps (CB02's tiles lost their skin) |
| `castability` | `prepare` retries an open shell with an exact-duplicate weld (designer files keep the 1e-5 weld) |
| `verify` | `stone_seats` fails a row whose re-measured seats fail, and a stone group that was never placed |
| `job` | step `seat_detect` after `shank` (detect → `recommend(seat_mm=…)` → stone rules again, measured vs read recorded); `step_seats` builds the detected pavé fields |
| `job` | `detect_and_seat` runs seat_detect and seats inside main's `ring_geometry` and `non_ring_geometry`; the cut settings reach castfix |
| `castfix` | `keep_out` (never adds metal inside the built seats; CB21 lost 191 seats to it); `kind`; a changed result is finished |
| `lighten` | `lighten(wall=, rail=)`: a thicker wall than the karat floor where the pavé needs it (never thinner) |
| `complex_seats` | `prehollow` (solid figures, above); `finish` rejects a pinched float32 copy; the castability guard releases memory between rebuilds |

## 4. Results on the 8 stone pieces

Generated by `analysis/complex_seats/report.py` from the run outputs (compact copy:
`analysis/complex_seats/results.json`). **Seats correct** = verify `stone_seats` PASS + watertight PASS +
castability not made FAIL by the seats + judge stone_layout ≥ 3. "bodies" is the count of shells over 0.001 mm³
after the finish (CB09's 14 are slivers that verify's own count, 1 body, does not see; the input has 4).

| id | stone groups (placed / read, size) | measured seats | verify stone_seats | watertight, bodies | castability before → after | judge stone_layout | seats correct |
|---|---|---|---|---|---|---|---|
| CB01 | melee 116/140 × 1.1; eye 2/2 × 2.5; accent 1/1 × 2.2 | ok | pass | pass, 1 | warn → warn | 3 | ✅ |
| CB02 | melee 100/160 × 1.4 | FAIL: median skin 1.10 outside 0.55-0.95 | fail | pass, 1 | fail → warn | 2 | ❌ |
| CB03 | melee 24/24 × 0.8; eye 2/2 × 1.2; accent 1/1 × 1.0 | ok | pass | pass, 1 | warn → warn | 3 | ✅ |
| CB05 | centre 1/1 × 4.0; halo 11/12 × 1.4; eye 1/2 × 1.0 | ok | pass | pass, 1 | warn → warn | 3 | ✅ |
| CB09 | centre 1/1 × 2.9; melee 65/126 × 1.3 | FAIL: median skin 0.96 outside 0.55-0.95, pitch p50 1.753 outside stone + (0.05, 0.25) | fail | pass, 14 | warn → fail | 2 | ❌ |
| CB16 | melee 141/90 × 1.4; eye 2/2 × 3.0; accent 4/4 × 3.0 | ok | pass | pass, 2 | warn → fail | 3 | ❌ |
| CB17 | melee 102/120 × 1.5; eye 2/2 × 3.0; accent 6/6 × 2.0; accent 6/6 × 3.0 | FAIL: median skin 1.57 outside 0.55-0.95, median skin 1.32 outside 0.55-0.95, pitch p50 2.268 outside stone + (0.05, 0.25), median skin 0.97 outside 0.55-0.95, median skin nan outside 0.55-0.95, pitch p50 1.788 outside stone + (0.05, 0.25), median skin 1.22 outside 0.55-0.95, median skin 2.76 outside 0.55-0.95 | fail | pass, 2 | warn → warn | 2 | ❌ |
| CB21 | melee 203/200 × 1.5; eye 1/2 × 3.0; accent 1/1 × 2.6 | ok | pass | pass, 1 | warn → fail | 3 | ❌ |

seats correct: 3 / 8

| id | pavé field | stones | pitch p50 | beads (Ø, per stone) | hole Ø | through or open / blind | skin p10 / p50 / p90 | plate ≥ 0.40 | in 0.6–0.9 |
|---|---|---|---|---|---|---|---|---|---|
| CB01 | melee 0 | 116 ({'0.9': 4, '1': 2, '1.1': 110}) | 1.202 | 0.44, {'3': 70, '4': 37, '5': 9} | 0.495 | 81 / 29 | [0.747, 0.854, 1.259] | 0.991 | 0.71 |
| CB02 | melee 0 | 54 ({'1.15': 1, '1.2': 2, '1.25': 1, '1.3': 4, '1.4': 46}) | 1.516 | 0.45, {'3': 40, '4': 12, '5': 2} | 0.63 | 36 / 12 | [0.805, 0.898, 2.267] | 1.0 | 0.512 |
| CB02 | melee 1 | 46 ({'1.15': 1, '1.2': 1, '1.3': 1, '1.4': 43}) | 1.509 | 0.45, {'3': 33, '4': 11, '5': 2} | 0.63 | 25 / 3 | [0.819, 1.102, 1.543] | 1.0 | 0.349 |
| CB03 | melee 0 | 18 ({'0.8': 18}) | 0.913 | 0.35, {'3': 14, '4': 4} | 0.4 | 14 / 2 | [0.609, 0.803, 0.85] | 1.0 | 0.8 |
| CB03 | melee 1 | 6 ({'0.8': 6}) | 0.941 | 0.35, {'3': 6} | 0.4 | 6 / 0 | [0.612, 0.686, 0.717] | 1.0 | 0.75 |
| CB05 | halo 0 | 6 ({'1.15': 1, '1.4': 5}) | 1.509 | 0.45, {'3': 4, '4': 2} | 0.63 | 4 / 2 | [0.717, 0.89, 0.892] | 1.0 | 1.0 |
| CB05 | halo 1 | 5 ({'1.15': 1, '1.4': 4}) | 1.5 | 0.45, {'3': 4, '4': 1} | 0.63 | 5 / 0 | [0.796, 0.85, 0.862] | 1.0 | 1.0 |
| CB09 | melee 0 | 19 ({'1.1': 1, '1.2': 1, '1.3': 17}) | 1.415 | 0.45, {'3': 12, '4': 7} | 0.585 | 8 / 4 | [0.215, 0.891, 1.015] | 1.0 | 0.188 |
| CB09 | melee 1 | 15 ({'1.3': 15}) | 1.4 | 0.45, {'3': 11, '4': 4} | 0.585 | 4 / 1 | [0.06, 0.864, 1.13] | 1.0 | 0.25 |
| CB09 | melee 2 | 11 ({'1.1': 2, '1.3': 9}) | 1.4 | 0.45, {'3': 7, '4': 4} | 0.585 | 3 / 0 | [0.805, 0.958, 1.035] | 1.0 | 0.364 |
| CB09 | melee 3 | 10 ({'1.15': 1, '1.25': 1, '1.3': 8}) | 1.4 | 0.45, {'3': 9, '4': 1} | 0.585 | 3 / 0 | [0.87, 0.92, 0.981] | 1.0 | 0.333 |
| CB09 | melee 4 | 3 ({'1.3': 3}) | 1.753 | 0.45, {'3': 3} | 0.585 | 1 / 0 | [0.856, 0.856, 0.856] | 1.0 | 1.0 |
| CB09 | melee 5 | 5 ({'1.2': 1, '1.3': 4}) | 1.4 | 0.45, {'3': 3, '4': 1, '5': 1} | 0.585 | 2 / 0 | [0.841, 0.879, 1.052] | 1.0 | 0.6 |
| CB09 | melee 6 | 2 ({'1.3': 2}) | 1.462 | 0.45, {'3': 2} | 0.585 | 0 / 0 | [0.758, 0.758, 0.758] | 1.0 | 1.0 |
| CB16 | melee 0 | 141 ({'1.15': 4, '1.2': 2, '1.25': 7, '1.3': 4, '1.4': 124}) | 1.522 | 0.45, {'3': 106, '4': 31, '5': 4} | 0.63 | 51 / 66 | [0.703, 0.911, 1.908] | 1.0 | 0.366 |
| CB17 | melee 0 | 35 ({'1.2': 1, '1.3': 2, '1.4': 4, '1.5': 28}) | 1.6 | 0.45, {'3': 27, '4': 7, '5': 1} | 0.675 | 3 / 32 | [0.913, 1.575, 2.298] | 1.0 | 0.065 |
| CB17 | melee 1 | 31 ({'1.3': 1, '1.4': 2, '1.5': 28}) | 1.6 | 0.45, {'3': 19, '4': 9, '5': 3} | 0.675 | 0 / 31 | [1.27, 1.322, 1.81] | 1.0 | 0.0 |
| CB17 | melee 2 | 8 ({'1.25': 1, '1.5': 7}) | 2.268 | 0.45, {'3': 8} | 0.675 | 4 / 3 | [0.611, 0.611, 0.611] | 1.0 | 1.0 |
| CB17 | melee 3 | 7 ({'1.4': 1, '1.5': 6}) | 1.599 | 0.45, {'3': 7} | 0.675 | 4 / 3 | [0.811, 0.811, 0.811] | 1.0 | 1.0 |
| CB17 | melee 4 | 6 ({'1.3': 1, '1.5': 5}) | 1.617 | 0.45, {'3': 6} | 0.675 | 3 / 2 | [0.871, 0.973, 1.462] | 1.0 | 0.2 |
| CB17 | melee 5 | 3 ({'1.3': 1, '1.4': 1, '1.5': 1}) | 1.788 | 0.45, {'3': 3} | 0.675 | 1 / 1 | None | 1.0 | 0.0 |
| CB17 | melee 6 | 4 ({'1.4': 1, '1.5': 3}) | 1.741 | 0.45, {'3': 4} | 0.675 | 3 / 1 | [0.835, 0.835, 0.835] | 1.0 | 1.0 |
| CB17 | melee 7 | 4 ({'1.5': 4}) | 1.598 | 0.45, {'3': 2, '4': 2} | 0.675 | 2 / 1 | [0.81, 1.221, 1.62] | 1.0 | 0.5 |
| CB17 | melee 8 | 4 ({'1.2': 1, '1.5': 3}) | 1.53 | 0.45, {'3': 3, '4': 1} | 0.675 | 1 / 3 | [2.758, 2.758, 2.758] | 1.0 | 0.0 |
| CB21 | melee 0 | 128 ({'1.2': 1, '1.3': 4, '1.4': 2, '1.5': 121}) | 1.6 | 0.45, {'3': 75, '4': 47, '5': 5, '6': 1} | 0.675 | 84 / 43 | [0.639, 0.805, 1.705] | 1.0 | 0.741 |
| CB21 | melee 1 | 75 ({'1.2': 2, '1.25': 1, '1.4': 1, '1.5': 71}) | 1.6 | 0.45, {'3': 45, '4': 22, '5': 8} | 0.675 | 39 / 12 | [0.74, 0.873, 2.011] | 1.0 | 0.613 |

| id | group | photo-ratio size | measured on the mesh | used | count read → placed |
|---|---|---|---|---|---|
| CB01 | melee | 1.2 | 0.9 | 1.1 (count fit from 0.9) | 140 → 116 |
| CB01 | eye | 2.0 | 2.51 | 2.5 | 2 → 2 |
| CB01 | accent | 1.75 | 2.16 | 2.2 | 1 → 1 |
| CB02 | melee | 1.4 | 1.15 | 1.4 (count fit from 1.15) | 160 → 100 |
| CB03 | melee | 1.0 | 1.15 | 0.8 (count fit from 1.15) | 24 → 24 |
| CB03 | eye | 1.2 | None | 1.2 | 2 → 2 |
| CB03 | accent | 1.0 | 2.67 | 1.0 | 1 → 1 |
| CB05 | centre | 5.0 | 4.17 | 4.0 | 1 → 1 |
| CB05 | halo | 1.0 | 1.0 | 1.4 (count fit from 1.0) | 12 → 11 |
| CB05 | eye | 1.0 | None | 1.0 | 2 → 1 |
| CB09 | centre | 3.0 | 2.92 | 2.9 | 1 → 1 |
| CB09 | melee | 1.2 | 1.0 | 1.3 (count fit from 1.0) | 126 → 65 |
| CB16 | melee | 1.0 | 1.4 | 1.4 | 90 → 141 |
| CB16 | eye | 3.0 | 2.88 | 3.0 | 2 → 2 |
| CB16 | accent | 3.0 | 2.65 | 3.0 | 4 → 4 |
| CB17 | melee | 1.1 | 1.1 | 1.5 (count fit from 1.1) | 120 → 102 |
| CB17 | eye | 3.0 | None | 3.0 | 2 → 2 |
| CB17 | accent | 2.0 | 2.2 | 3.0 | 6 → 6 |
| CB17 | accent | 3.0 | 1.8 | 3.0 | 6 → 6 |
| CB21 | melee | 1.1 | 1.1 | 1.5 (count fit from 1.1) | 200 → 203 |
| CB21 | eye | 3.0 | None | 3.0 | 2 → 1 |
| CB21 | accent | 2.0 | 2.58 | 2.6 | 1 → 1 |

## 5. #113 calibration

The stone width is measured, not assumed, and checked where the truth is known:

| mesh | truth | measured | error |
|---|---|---|---|
| synthetic melted sphere shell (`test_seat_detect.py`, CI) | 1.1 mm | 1.0 mm | −9 % |
| synthetic melted sphere shell | 1.3 mm | 1.2 mm | −7.7 % |
| mermaid ring, Tripo (`complex-multiview`, `mermaid-single.glb`) | designer 1.0–1.3 (leaf 1.1–1.15) | 1.0 (area-weighted 0.98) | within the designer's range |

The melted tops sit slightly closer than the stones (Tripo rounds the girdles together), so the hex pitch reads
about 0.1 mm short; the snap to the melee table absorbs most of it. On the bench pieces the measured width agrees
with the photo-ratio size on 3 of the 8 pavé groups (CB05, CB17, CB21: 1.0, 1.1, 1.1) and reads 0.2–0.25
small on 3 (CB01 0.9 vs 1.2, CB02 1.15 vs 1.4, CB09 1.0 vs 1.2), 0.15 large on CB03 and 0.4 large on CB16 (a
coarse Tripo texture). Single stones measured from their domes agree within 0.1–0.6 mm (CB09's centre 2.92 vs
3.0, CB16's eyes 2.88 vs 3.0). Where the reading's count and
the field area disagree with the measured width by more than 15 %, the count fit decides (section 3), within
0.75–1.35× of the photo size.

The cached `tripo-cache` GLBs are the holdout designs; their true seat sizes are only in the sealed targets, which
were not opened, so no per-stone accuracy is claimed on them.

## 6. Vision judge (recorded)

Rubric v3 (`judge.RUBRIC`), scored by this session on a sheet per piece: the Tripo input photo beside the seated
piece rendered in Blender (gold, stones as gems, `render_seated.py`, `judge_sheet.py`). Recorded in
`analysis/complex_seats/judgments.json` with the rubric's own verdict (`judge.judge_design_match`) and the judge's
call. A piece's seats count as **correct** only when all of these hold: verify `stone_seats` PASS (every group
placed, every field re-measured inside the checks), watertight PASS, castability not made FAIL by the seats, and
the judge's stone_layout ≥ 3 (the stones are where the photo has them).

| id | type / sil / motif / stones / prop / details | legibility, signature | weighted | rubric verdict | judge call | reason |
|---|---|---|---|---|---|---|
| CB01 | 4 / 3 / 3 / 3 / 3 / 3 | 4, 3 | 3.00 | match | partial | The head and neck now carry seated pavé with beads (116 seats against ~140 read; a few gaps on the neck where thin-plate seats were left out) and the marquise eyes and the nose are placed; the bypass and polished terminal match; the head is still softer than the photo. |
| CB02 | 4 / 3 / 2 / 2 / 3 / 1 | 3, 2 | 2.30 | partial | different | The coil and the open underside read, but Tripo's scales are lumpy blocks: the 100 seated stones sit in irregular clusters on them rather than filling each tile edge to edge as in the photo, and many tiles stay bare. |
| CB03 | 4 / 4 / 4 / 3 / 4 / 3 | 4, 3 | 3.70 | match | match | Pyramid-spiked bombé, bypass shank and the small face match; the face now carries seated pavé (24 seats as the photo reads) with the two eyes and the nose stone placed; the face is softer than the photo. |
| CB05 | 4 / 3 / 3 / 3 / 3 / 2 | 4, 2 | 2.90 | partial | partial | The halo now reads as a ring of seated stones round the cabochon dome (11 of the photo's ~12) and one eye is seated; the head is still Tripo's rosette-like misreading from the side view and the enamel stripes are raised relief. |
| CB09 | 4 / 4 / 4 / 2 / 3 / 2 | 4, 3 | 3.25 | match | partial | The lotus, the two leaves and the coiled shank read as the photo's; the leaves carry seated pavé, but the petals hold scattered stones (65 of ~126, pitch 1.75 on 1.3 stones) where the photo paves them edge to edge, and the bezel centre is placed. |
| CB16 | 4 / 2 / 2 / 3 / 2 / 1 | 4, 2 | 2.10 | partial | different | Pre-hollowed: the face carries seated pavé edge to edge where the photo shows it (141 seats, render_07) and the open back channel sits on the concealed side (most renders look at the back); the eyes and collar accents are placed. Tripo's head is still lumpy and oversized, the bail is a large ring and the drops are fused (#68). |
| CB17 | 4 / 1 / 2 / 2 / 1 / 1 | 4, 1 | 1.50 | different | different | Tripo's fused, splayed pair is unchanged (#68); the heads and several drops now carry seated pavé (125 seats against ~120 read) but the tassel links stay bare metal and the inlays are lost, so the stone pattern is only partly the photo's. |
| CB21 | 4 / 4 / 4 / 3 / 3 / 2 | 4, 3 | 3.45 | match | match | Open cuff with seated pavé on the head end and the tail end and a polished band between, as in the photo (about 200 seats as read); the head itself carries fewer stones and is smaller and softer than the photo's. |

## 7. Limits

- **Solid figurative heads.** Tripo models a panther head as a solid lump: CB16's pavé sat over 17–20 mm of
  metal, so 170 of its 192 seats stayed blind (skin 1.86). `complex_seats.prehollow` now does what designers do
  first (GROUP_figurative §4.5: an open back channel under a pavé head). When over half of the melted stone tops
  sit deeper than an open back reaches, `lighten.open_back` scoops the figure from its concealed side. It leaves
  seat depth + skin + 0.4 mm under every visible face (CB16: wall 1.66, 32.5 % of the metal saved, lighten's own
  checks pass), and every seat cavity then opens into the channel. On CB16 the pavé's measured checks now pass:
  skin p50 0.91, plate ≥ 0.40 under 100 % of the seats, 51 open and 66 blind of 141. A thinner wall (seat depth
  + skin) with through-holes only and no cavities was tried and rejected. The holes stopped short of the
  channel (0 through, skin 1.15), and flow still failed. CB17 cannot be hollowed
  this way: its two earrings are fused and splayed, so no single back direction has a line of sight from either
  head (lighten finds no cavity, and the photo pose fits at IoU 0.64 only). That needs split parts (#68).
  - **CB16 lost its whole pavé after the pre-hollow (found 2026-10-25, PR #326).** On the engine of #324 it
    placed **0 melee**: the row read "no field large enough", and castability read WARN only because nothing was
    cut.
    - **Cause:** `open_back`'s boolean re-triangulates the visible surface (500 k → 678 k faces).
      `_remap_fields` carried a field label over only where a new face centre coincided with an old one. The
      mask came back speckled with holes: 29 seed candidates instead of 400, so `surface_pave` had no
      admissible seed.
    - **Fix:** a new face takes the label of the old triangle it lies on (`_faces_on`). The field is back to
      661 of 663 mm², and field 0 packs 174 stones before the guards.
    - **CB16 with the fix** (cached mesh, recorded detection, 0 credits, 57 min on 4 cores):

      | | value |
      |---|---|
      | melee set | 164 (160 + 4), 1.4 mm, 307 beads |
      | castability guard | field 0's back closed in both rounds, field 1's once |
      | skin median | 1.32 / 2.28: **fails** the 0.55–0.95 rule (the closed backs) |
      | hot-spot feeders | **41** on all 9 grids, limit 21.85: flow **FAIL** (AI form: warn) |
      | `core_scoop` | not applied: "no concealed line of sight to the cores" (pose-back frame) |

    - **So CB16 is not deliverable through the castability gate.** It now escalates, where before it passed
      with no pavé at all.
    - **The 42 hot-spot sprues** sit on metal 2.1–3.1 mm thick (p25–p75, median 2.56): thicker than the
      1.66 wall. The isolated masses are rods of 2.8–3.7 mm fed through necks of modulus 0.53–0.75.
    - **Where they are is not yet located:** the hollow's rails, the figure's unhollowed rods, or the fused
      drops. That is the next step, from the hot-spot points in `complex_seats/runs/CB16_remap_2026-10-25.json`.
    - **The guard's closed backs** raise the skin to 1.32 without bringing the count under the limit.
- **Castability flow after the pavé** (CB16, CB21): the seat cavities cut the piece into masses fed through thin
  necks. Hot-spot feeders rise from 7 to 29 on CB21's cuff and to 32 on the hollowed CB16, against the proven
  limit of 21.85. CB21's cuff is already thin all over, so a pre-hollow finds nothing to remove. The local
  guard (closed back near the fail points) clears thin webs but not a whole-field feeder count.
  - **CB21 diagnosis (2026-10-25, PR #322).** Cached mesh, recorded detection, 0 credits. Counts are hot-spot
    feeders on the finished metal, as the median over the 9 grids. "Head" means the band's sculpted head at
    y > 27, round the pear eye and the 2.5 accent.

    | metal | feeders | in the head |
    |---|---|---|
    | AI form | 7 (9 after `finish`) | 2 |
    | seated, main (`run.py`) | 33 | ~10 |
    | seated, every pavé back closed (`back='keep'`, guard off) | **26** | ~14 |
    | field 1 alone, open back | 13 | 3 |
    | field 1 alone, closed back | 12 | 2 |
    | field 0 (round the head, 315 stones at 1.0) alone, open back | **40** | **26** |
    | field 0 alone, closed back | 41 | 24 |
    | feed rails (closed-back stones along the AI form's surface path from each new hot spot to the form's own feeders) | 35 → **29** (187 of 223 backs closed); round 2: 32 | – |

  - **The open backs are not the cause.** Closing every back removes only 7 of the 26 new feeders, and field 0
    reads the same open or closed.
  - **The cause is the head's thick core.** It is 2–5.5 mm thick round the eye and accent. Field 0's seats ring
    it with a perforated plate: skin 0.8 over a back about 2.3 mm deep, with Ø 0.4 holes at a 1.1 pitch. The
    plate's modulus (~0.65) is below the core's (lump 5.5/6 ≈ 0.9 ÷ the 1.3 feed ratio), so each lobe of the
    core becomes its own feeder. A closed rail is the same perforated plate, which is why rails bottom out
    near 26.
  - **What a designer does here is hollow the core behind the eye, and the pre-hollow cannot today:**
    1. CB21 lies flat, 68 × 68 × 12 mm. `judge.find_bore` reads its wrist bore at R 25.5, circularity 0.79, but
       `ring_bore` caps R at 13 mm. So `prehollow` takes the pose back, a `flat` frame with an oblique axis.
    2. `lighten.open_back` then saves 0.0 under both the flat and the ring frame. Only 4 % of the head's faces
       are concealed under the ring frame (the wrist face under the head), so no line of sight from a concealed
       face reaches the core.
    3. `deep_share` (0.23 for field 0, 0.17 overall, threshold 0.5) correctly does not call for a whole-piece
       pre-hollow.
  - **Next:** a local core scoop, run when the seated flow fails and the AI form passes. Under each new
    hot-spot lobe, cut a cavity from the nearest concealed face: the wrist face for a bangle (the `find_bore`
    axis at any radius), else the pose back. Keep seat depth + skin + 0.4 under every visible face. Keep it only
    if the feeder count drops. Rails were tried and are not shipped: they cost 84 % of the open backs (a heavier,
    blind-seated field) for a piece that still fails.
  - **Core scoop (PR #324): built, and kept by the guard, but CB21 still fails flow.**
    - **What it does.** `complex_seats.core_scoop` cuts a local open back from the wrist within 6 mm of each hot
      spot the seats added. `_scoop_guard` runs it last in `build`, only when the guard's last castability
      still fails flow while the AI form passes. It keeps the scoop only if no check newly fails and the
      feeder count drops.
    - **Why the wrist face needed its own test.** The head's wrist face is at R 27.75–28.33, against the bore's
      25.5. That is past lighten's 0.3 bore tolerance, so only 5 % of the head read as concealed.
      `_wrist_faces` conceals every face that faces the axis with no metal on the segment to it.
    - **Measured on CB21.** The seated metal is `run.py`'s build with the guard off. Cached mesh, 0 credits.
      Wall 1.25 unless noted, and it is measured from every visible face of the seated metal, seat pits
      included:

      | variant | removed mm³ | min wall | feeders |
      |---|---|---|---|
      | seated, no scoop | – | – | 32 |
      | near 4, recommended opening (1.0) | 2.5 | 1.48 | 33 (not kept) |
      | near 4, lightest opening (0.5) | 18.6 | 1.31 | 30 |
      | **near 6, lightest opening (shipped)** | 18.7 | 1.31 | **27** |
      | near 6, wall 1.0 | 40.2 | 1.04 | 29 (thickness fail) |
      | near 10, wall 1.0 | 41.9 | 1.05 | 30 |
      | near 10, wall 0.8 | 48.5 | 0.91 | 32 (thickness fail) |

    - **What the numbers say.**
      - The head core is 4.6 mm thick between the pavé faces. That leaves a channel about 2 mm wide between
        two 1.25 walls. The recommended version's 1.0 opening removed almost all of its 20 mm³ line of sight,
        so the scoop uses the lightest version's 0.5.
      - Removing more metal does not lower the count further. The count reads 27–32 across the variants, and
        thinner walls add a thickness FAIL. So the core is only part of the problem. The rest is the
        perforated plate itself: each ring of seats round a lobe makes a mass fed through the seats' necks.
    - **Next.** Join the masses through the plate, not under it: feed paths of solid metal between the seat rows
      to the AI form's own feeders. Or ask castability for the counts per field, to find which plate lobes the
      hot spots sit on. CB21 remains not castable as seated, and the job's castability gate does not deliver it.
  - **A flow FAIL no longer closes pavé backs (PR #330).**
    - **Why.** #324 brought in `_fail_points`' flow branch, and with it the castability guard closed backs near
      the hot spots the seats added. That never brought flow down: CB21 33 → 32 and 30 → 34, CB16 40 → 41. It
      did push the melee skin median out of the designers' 0.55–0.95 range (1.72, 1.69, 1.35).
    - **Change.** The guard now closes backs only near *located* FAILs: thin webs and walls, fusing gaps. A flow
      FAIL alone ends the guard, and `_scoop_guard` answers it.
    - **CB21 measured** (cached mesh, 0 credits, `run.py CB21 --no-render`):

      | | first commit (flow-only rounds undone) | this rule |
      |---|---|---|
      | backs closed by the guard | fields 0 + 1 (round 1: thin web + flow) | field 0 only (its thin web) |
      | field 1: open / blind seats, skin median | 26 / 26, 1.69 | 29 / 26, **1.55** |
      | field 0: skin median | 0.83 | 0.83 |
      | feeders before scoop → with scoop | 29 → 30 (not kept) | 33 → 37 (not kept) |
      | run time | 68 min | 52 min |

    - **What it shows.** Field 1's skin is still out of range with its back open. Its p10/p50/p90 are
      0.78/1.55/2.18, and only 33 % of its seats are in range, so the extra skin comes from field 1's blind seats
      on thick metal, not from the guard. Flow still fails, and the scoop no longer lowers the count on this
      metal.
    - **Next.** Field 1's blind seats on the arm: thin the metal under them, or drop them from the skin median as
      a designer would bezel-set them. Then the perforated-plate masses above.
  - **Field 1's blind seats get an open back, off-centre (PR #336).**
    - **Diagnosis.** Field 1's seats are not deep: every back is 1.65–2.4 mm away, under `back_max` 4.0. The 26
      blind ones were refused a cavity by the cavity-wall rule (≥ 0.45 from any side face). A centred disc
      reaches the arm's side wall even at 0.6 of its radius. Wrist drains (`bore_drains` with the bracelet's
      R 25.5 bore) were tried first and drained 0 seats, because they act only on backs deeper than `back_max`.
    - **Change.** `surface_pave._cavity_off_wall` runs only when every centred size fails. It moves the
      cavity in the seat plane away from the thin side walls, by the deficit + 0.02 in up to 3 steps. The
      move is at most r − hole r − 0.1, so the through-hole still opens into the cavity, and at most 0.35
      pitch. It gives up when walls stand on both sides. Seats that passed before are unchanged.
      Self-check: `engine/test_cavity_off_wall.py`.
    - **A gap found on the way.** The thin-plate rounds run after the castability guard and rebuild fields
      that the guard never re-measures.
      - On this run the guard read thickness WARN, and the plate rounds then left two 0.10 mm wire webs: one
        in field 0, which this PR leaves unchanged, and one in field 1.
      - The guard's own rebuild also passed only its new points as `closed_near`, so it dropped the plate
        rounds' closures.
      - Now the guard runs again after any plate round that changed the metal, and it keeps a field's
        earlier closures and exclusions. Self-check: `test_guard_flow` case 4.
    - **CB21 measured** (`run.py CB21 --no-render`, cached mesh, 0 credits, 98 min on 4 cores;
      `complex_seats/runs/CB21_offwall_2026-10-25.json`):

      | | #330 | this PR |
      |---|---|---|
      | field 1: open / blind seats | 29 / 26 | **41 / 24** |
      | field 1: skin p10/p50/p90, share in range | 0.78/1.55/2.18, 33 % | 0.74/**0.88**/2.06, 54 % |
      | field 0: skin median, share in range | 0.83 | 0.83, 77 % |
      | measured seat problems | field 1 median skin | **none** (both fields) |
      | castability guard | field 0 closed (thin web) | after the plate rounds: both fields closed at the two webs |
      | thickness | warn | warn |
      | hot-spot feeders (limit 21.85) | 33 → 37 with scoop (not kept) | 27 at the guard; 34 after the closures → **33** with the scoop (kept) |

    - **What it shows.** Both pavé fields now meet the designers' skin and plate rules on CB21. The piece is
      still not castable as seated: flow FAILs at 33 feeders, as on #330. That is the perforated-plate
      problem above, and the next step.
- **Where CB21's 33 feeders come from** (#344, `complex_seats.hot_spot_owners`,
  `analysis/complex_seats/flow_owners.py`).
  - **Run:** the same engine as #336 (`run.py CB21 --no-render`, cached mesh, 0 credits, 62 min). It reproduces
    the result: 225 gems, flow FAIL at 33 (grid median; the counts range 31–40), thickness WARN, and the scoop
    kept at 34 → 33.
  - **Rule:** a hot spot is the form's if it lies within 1.5 mm of the unseated form's hot spots, or more than
    10 mm from every seat. Otherwise it belongs to the field with the nearest seat within 3 mm, and the rest are
    off-field. Hot spots within 3 mm of each other form one lobe. The run record is
    `complex_seats/runs/CB21_flow_owners_2026-10-25.json`.

    | where (by position) | hot spots | lobes | thickness mm | seats within |
    |---|---|---|---|---|
    | form's own: the cuff ends, y ≈ −31 | 4 | 4 | 3.7–4.1 | 26–46 mm (none) |
    | **head core**, y 26–31: field 0's lobe of 7, plus 5 off-field round it | **12** | 1 + 4 | 2.9–4.1 | 1.5–5.5 mm |
    | field 0's arm, x −12 … −26 | 7 | 6 | 1.7–2.1 (one 3.0) | 1.0–3.1 mm |
    | field 1's arm, x 10 … 30 | 10 | 8 | 1.2–2.5 | 0.8–2.8 mm |

  - **What it shows:**
    - The AI form had 7 hot spots. The seats add 26: 12 in the head core and 17 along the two pavé arms.
    - To pass (≤ 21 feeders), at least 12 have to go. The head core alone is 12, but it is out of reach: no
      concealed line of sight reaches it, which is why the core scoop removed only 20 mm³.
    - The arms' 17 are lone lobes, 1.2–2.5 mm thick, about 2 mm from a seat. They are the nodes of the
      perforated plate: metal between neighbouring seat cavities, fed only through the necks between the
      seats.
  - **Next:** the arms first. Join each arm's nodes with one solid feed path: a row with no stone, along the
    arm's midline on the wrist side, to the form's own feeder at the cuff end. Then the head core, either by
    hollowing the AI form's head before seating or with a pose-back channel.
- **castfix and the seats** (#135, job step 11b, ring-only on main):
  - **Before:** on CB21, castfix's widened spine ran through the pavé, adding metal within one stone diameter
    of 191 of the 205 seats.
  - **Now:** `castfix.fix(keep_out=)` clips only the metal it adds to the seats' cutters, which
    `complex_seats.keep_out` collects; the beads and prongs inside them stay. The job hands the cut settings to
    the step.
  - **Result:** with the seats kept out, castfix no longer improves CB21 (29 feeders) and is not run on it, since
    a cuff is not a ring.
  - **Two findings for #135:** castfix grades its own candidates on manifold3d's float32 mesh, which can pinch.
    On the hollowed CB16 pendant it scored its result as a flow pass at 1 feeder. Cleaned (`finish`: repair
    remesh), the same metal failed flow and clearance with 29 bodies. So a changed castfix result is now
    finished before use, castfix takes the piece's castability `kind`, and it stays ring-only as on main.
- **Pinched float32 STL**: `castability.prepare`'s exact-duplicate retry can pass a mesh whose float32 copy
  pinches edges. CB16's seated STL had 1.2 % of its edges pinched: 1 655 bodies and 3 800 mm² of open surface.
  `complex_seats.finish` now also requires ≤ 0.01 % pinched edges, measured as the STL is read, before it keeps
  a pass.
- **Fused multi-part forms** (CB16's drops, CB17's pair and tassels): one Tripo mesh, so the drops and links stay
  bare or sparse (pitch p50 1.6–2.3 on 1.5 stones). Split parts are #68.
- **Count and size**: count fit moves the melee 0.2–0.4 mm from the measured width on CB17 and CB21 (1.1 → 1.5)
  because Tripo's field is larger than the photo's; the stones are then larger than the designer's. CB16 places
  166 against ~90 read because the fit window stops at 1.4.
- **Time and memory**: 5–40 min per piece on 4 cores, but CB09 (the lotus, 557 k faces after the budget, seven
  fields) takes 2.5 h and 11.7 GB, because every guard and thin-seat round re-applies all fields to the whole
  piece; it ran out of memory until the guard released the previous build (`complex_seats._release`). Pieces run
  one at a time on the 15 GB runner. Rebuilding only the fields that changed is the obvious next saving.
- **Fancy and cabochon singles** are placed as gems on their point, not seated (stone_policy cuts rounds only).

## 8. Launch gate and #194

- The latest launch gate lists `pave.freeform` as failing on 12 designs: H2, H5, CB01, CB02, CB03, CB05, CB09,
  CB16, CB17, CB20, pavedome, mermaid. The gate lists a block for every design that failed anywhere in its job
  (`tools/launch_gate.py`). It ran main's engine, where `pave.freeform` was `missing` in
  `knowledge/coverage/building_blocks.yaml` (no builder). This PR registers it (engine seat_detect +
  complex_seats, self-check `test_seat_detect.py`). On the bench, the pieces whose seats are correct are the ones
  above; the gate's own verdict per design needs a gate run on this engine.
- `head.prong` (5 designs) is `seats.prong_head`, which this PR does not touch.
- **`engine/seat_stones.py` (#194, PR #199, not merged):** this is a detector of *cut* seats (closed pits with a
  rim and pavilion room, claw tips). It finds them on a finished mesh so the renderer can put a gem in each.
  `seat_detect` is the step before: it finds *melted* stones (bumps on a Tripo surface) where no seat exists yet.
  The two do not overlap.
- **Cross-check, run now from #199's branch:** `seat_stones.detect_seats` on the seated STLs that pass.

  | piece | seats built | seats it finds | built seats it finds (within D/2) | size error p50 |
  |---|---|---|---|---|
  | CB03 | 27 | 9 | 2 | 0.05 |
  | CB05 | 13 | 12 | 10 | 0.41 |
  | CB01 | 119 | 69 | 51 | 0.21 |

  Most of these seats sit on doubly curved melee fields with beads between them, and #199's rim rule (a closed
  rim of at least 300° and a circle fit) misses them. For #194 that means the render must take the job's own
  stone placements whenever the engine cut the seats (`fill(stones=job_stones)`, as its docstring says), never
  a fresh detection.

## Reproduce

```bash
# data: release bench-complex-v1 → <bench>/rep/CBxx_repaired.stl (bench_repaired_stl.zip), <bench>/CBxx.png (CBxx.input.png)
uv run python analysis/complex_seats/run.py <bench> <out> CB01 CB02 CB03 CB05 CB09 CB16 CB17 CB21 --no-render
uv run python analysis/complex_seats/render_seated.py <out> CB01 ...      # Blender (render/setup.sh)
uv run python analysis/complex_seats/report.py <out>                      # tables + results.json
uv run python engine/test_seat_detect.py                                  # offline self-check (CI)
```
