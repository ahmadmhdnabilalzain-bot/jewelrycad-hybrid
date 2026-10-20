# Complex seats: stone detection and seats on the complex benchmark (#113, #67)

Written 2026-10-20 by agent gap-seats-complex (issues #113, #67; PR #124). Founder rules #48 (the mermaid ring is
the minimum difficulty), #49 (no paying to learn: cached Tripo only), #31 (no human judges), #35 (the vision judge
in development is a Claude session).

**Answer.** RESULTS_SUMMARY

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

## 4. Results on the 8 stone pieces

RESULTS_TABLES

## 5. #113 calibration

STONE_WIDTH

## 6. Vision judge (recorded)

JUDGE_SECTION

## 7. Limits

LIMITS

## Reproduce

```bash
# data: release bench-complex-v1 → <bench>/rep/CBxx_repaired.stl (bench_repaired_stl.zip), <bench>/CBxx.png (CBxx.input.png)
uv run python analysis/complex_seats/run.py <bench> <out> CB01 CB02 CB03 CB05 CB09 CB16 CB17 CB21 --no-render
uv run python analysis/complex_seats/render_seated.py <out> CB01 ...      # Blender (render/setup.sh)
uv run python analysis/complex_seats/report.py <out>                      # tables + results.json
uv run python engine/test_seat_detect.py                                  # offline self-check (CI)
```
