# light: the light-weight version (branch claude/night-light)

## State
1. PR 520 (shown loss) merged by hand; its two limits mended: a stone hides metal only where its rays prove it
   (a clear stone that windows does not), and far small spots add up.
2. 21.0 x 1.3 band: the trilinear field kinked at every voxel plane and left needle facets; the printer guard refused
   the scoop. A cubic read is now the second pass (only after that refusal). Band table below.
3. Stored pieces: reasons below. When nothing can come out the reason now says so.
4. `bench.versions.light_option(karat, inner, width, thick, plain_flat_band)`: yes / no + reason / design.
   web/ does not call it yet. Pictures: `light_before_after.png` (two of our own pieces).

## Plain 18k bands, flat section (standard signed off, then the whole `lightweight` step)
Grams saved (and %) over inner 14, 16, 18, 20, 22; all 180 rows in `light_bands.tsv`. Width 1.5 and 2: none, at any size.
| thick | 3 wide | 4 wide | 6 wide | 8 wide |
|---|---|---|---|---|
| 1.2 | 0.10-0.20 g (3-5 %) | 0.36-0.65 g (8-12 %) | 0.93-1.50 g (17-18 %) | 1.44-2.34 g (20-22 %) 4/5 |
| 1.3 | 0.19-0.29 g (6-7 %) | 0.52-0.81 g (14-14 %) | 1.18-1.83 g (20-21 %) | 1.84-2.86 g (24-24 %) |
| 1.5 | 0.28-0.42 g (8-8 %) | 0.73-1.13 g (16-16 %) | 1.65-2.54 g (24-25 %) | 2.55-3.93 g (28-29 %) |
| 1.7 | 0.36-0.56 g (9-10 %) | 0.95-1.46 g (18-19 %) | 2.11-3.27 g (27-28 %) | 3.28-5.04 g (32-32 %) |
| 2 | 0.50-0.77 g (11-11 %) | 1.28-1.96 g (21-21 %) | 2.84-4.35 g (30-31 %) | 4.41-6.74 g (35-36 %) |
| 2.4 | 0.69-1.05 g (12-12 %) | 1.75-2.65 g (23-23 %) | 3.87-5.85 g (34-34 %) | 5.98-9.04 g (39-40 %) 4/5 |
Between the grid points, 6 of 6 came out: 14.6 x 1.4 x 4.7 wide 5.13 -> 4.19 g, 15.3 x 1.25 x 3.4 wide 3.42 -> 3.11 g, 17.7 x 1.2 x 3.2 wide 3.53 -> 3.35 g, 19.1 x 1.85 x 5 wide 9.44 -> 7.02 g, 21 x 1.3 x 3 wide 4.24 -> 3.95 g, 21.4 x 2.3 x 5.6 wide 14.86 -> 10.12 g.

## Stored pieces that said "no lightweight"
| piece | why | real limit or tool |
|---|---|---|
| N5, H5 | thickest half-section 0.9 mm: nothing left after 0.6 wall and 1.0 side | metal |
| glbr0031 | thickest half-section 0.75 mm | metal |
| met451447 | scoop reaches 0.03 %; halves are thin hollow sheets, the deep pocket is 87 % inside the side wall | metal, mostly (below) |
| rehearsal_r2 | the old overlap is gone; the STANDARD fails the sign-off today: turn p95 12.0 deg > 5.0 at (3.85, -0.02, 4.02) | neither: standard is refused |
| N7 | standard is not castable (unfinished build) | neither |

## Traps, open
- rehearsal_r2 `sign_off.json` still says castable; today's gate refuses it. Not mine to mend.
- The 180 rows ran after the first lead merge; after the second (lead 1ce0aff6, it changes the sign-off) 14 sizes were
  rerun (the box's 8 corners, 4 inside, both 8 mm failures): all 14 gave the same grams and reasons.
- Tests after the last merge, all exit 0: test_lighter_metal, test_bench_versions, test_lighten, test_lighten_printer,
  bench/test_shown_loss, test_bench_finished, tools/test_check_lighter. After the first merge also: test_sculpt_cavities,
  test_core_scoop, test_sculpt, test_pave_dome, cad/test_sculpt. Not the whole suite.
- Lead's branch is red by itself: tools/test_ci_shards, engine/test_nonring_job_earring.py is timed at 1500 s (cap 900).
- Large pieces get a coarse voxel grid (met451447: 0.3 mm). Upper bound with the safety voxel removed: 3.6 % (704 mm3).
  A finer grid needs tiling; the margin was not removed.
- 18k bands 8 mm wide: 18 x 1.2 fails the nick check, 18 x 2.4 the STL check (35 zero-area faces, 56 without the
  cubic read: a level-set / bore-edge fault, export.clean_for_stl cannot collapse them). So 8 mm is not in BAND_YES.
- 22k and rose/white 18k bands are not measured: light_option answers 'design'.
- A 'design' answer must not be offered as light weight before the piece is built.
- One band takes 3 to 7 minutes to prove; the intake answers from the measured box, it does not build.
- Test expectations changed, with why: test_shown_loss (two cases that asserted the two named limits),
  test_bench_versions (lighter fixture band 10.3 -> 10.45: it was visibly smaller outside), test_lighter_metal (fixture
  is a real Piece; the area-cap test is replaced, the cap is gone).

## Next
Call light_option from the intake; tile the voxel grid for large pieces; mend the bore-edge slivers.
