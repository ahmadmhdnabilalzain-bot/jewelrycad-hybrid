# bench-b: master bench step B, the sculpting surface

## Branch and hashes
Branch `claude/master-b-sculpting-surface`, no pull request.
- **Finished: `fcc00893`.** No WIP commit. On top: `f0e80e00`, a merge of `claude/eloquent-mccarthy-i5h0l3` (749f8b8d, no conflicts), and this page.
- **`fcc00893` and `bd93ac07` contain `d6ab7668`** (wire evening), which the lead holds back until camera.py is mended (below).
  Merge them together with that mend. A trial cherry-pick onto `f58dbb43` without the wire commits applied `bd93ac07`
  and conflicted on `fcc00893` in `bench/locks.py` and `bench/test_locks.py`; not resolved, not tested.
- `fcc00893` `clay.finish` evens its marching-cubes skin (`rounds=`), no zigzag on polish.
- `bd93ac07` `smooth`, `polish`, `locks.on(even=)` hold the edges cut by `carve` (step, v, flat), `raise_` (v, flat), `sharpen`.
  Also drops a call in `test_clay.py` to the test of `clay.rays`, which I had removed; the merge had brought the call back.
- `d6ab7668`, `03e9e641` `wires.solid` evens its skin. Earlier: `bench/cage.py`, `bench/locks.py`, `clay.plane`, `clay.masses`, `facets.planes`.

## The failing camera test (not changed, not skipped)
`engine/bench/test_camera.py:136` in `test_hole_not_cut_out`, limit check at `test_camera.py:117`:
`AssertionError` on head_deg 2.8, limit 2.5 (bare band, `wires.solid` at step .1).
**Green on `f58dbb43` (published tip), red from `d6ab7668` on.** So it is caused by my wire change.
Run: `cd engine && PYTHONPATH=. ../.venv/bin/python -c "from bench import test_camera as t; t.test_hole_not_cut_out()"`.
head_deg over steps .096-.104: old .75-1.1; new .95, 1.0, 2.8, 3.41, 1.09; steps .04/.05 give .5-.9 both.

## The changed test line: NOT APPROVED YET
`engine/bench/test_locks.py`, `test_the_hand_over_evens_the_triangles_without_moving_the_form`:
- before: `rough, metal = clay.finish(form)[0], locks.finish(form, ends)[0]`
- after: `rough, metal = clay.finish(form, rounds=0)[0], locks.finish(form, ends)[0]`

It asserts `turned(metal) < .9 * turned(rough)` (95th percentile lean of faces from the form), unchanged. Before, `rough`
was the unevened marching-cubes skin: .952 deg, against metal .791. `clay.finish` now evens by default: .779 deg, so the
old line compared metal with an already evened skin and failed (and `locks.finish`, evening twice, read .820).
After, `rough` is again the unevened skin and `locks.finish` takes it unevened too. .952 and .791 were measured on the old
code; on the new code the test passes, I did not print the two numbers again. Evening alone never got below .785.

## Tests
- On `f0e80e00` (the tip merge): `test_clay` green, `test_locks` green, `test_camera` RED (the one test above), `test_bench_brief` still running when this was pushed.
- On `fcc00893`: `test_clay`, `test_locks`, `test_pave`, `test_general`, `test_hollow`, `test_photo_cells`, `test_stones_on_photo`,
  `test_chase`, `test_tidy`, `test_warp` (all in `engine/bench/`), `engine/test_bench_units.py`: green.
- On `d6ab7668`: 17 suite files, 15 green; red `test_camera` (above) and `test_jeweller` (Pending 2).
- Not run on `fcc00893` or `f0e80e00`: `test_jeweller`, `test_bench.py`, `test_cage.py`, the lessons suite.
- Run one file: `cd engine && PYTHONPATH=. ../.venv/bin/python bench/test_clay.py`.

## Done
Cage with fit to traced photos (`agent/skills/cage.md`); locks, masses, plane (`agent/skills/sculpting.md`); the edges and
zigzag changes above. Finish and STL export take nothing off an edge (.1 cell: radius .3 reads .309; a .3 ledge stays .3000).

## Wrong or weak
- No sculpted head of mine passed against the old build (`analysis/cage_proof/README.md`). A 16-around cage carries a base
  form only; `masses`/`lock` give smoother, flatter locks than the old ones (`lock.jpg`, my eye only).
- Smoothing still softens round cuts and ridges, lock masses and `plane` rims, silently.
- `cage`'s photo residuals and `bench/fit_photo.py` are two implementations.
- `clay.plane` and `locks.compare` are proven on a ball, a dome or one griffin form, not on a finished piece.

## Pending, in order
1. `bench/camera.py` `fit_ring` (owner: audit 02, told at about 20:05 UTC): flips to a worse fit on a sub-pixel change.
   Done when the test above passes with `d6ab7668`; then merge my branch.
2. `bench/test_jeweller.py` on `f58dbb43` plus this branch: find whether "accepted with no light version" (4.806 g, seen
   on `9254905f` too) stays; the lead reports it green 42/42 without my branch. Done when green or the cause is named.
3. `bench/clay.py`: one shared fold / one-sided edge form, radius argument (default .15-.3), appends to `Clay.edges`.
   Neither sculptor's version reached me. Start: `handover/sessions/griffin.md` (opus-sculptor-3 branch), Pending 1; ask
   for sculptor 2's one-sided edge. Done when a test fails on the old code and `sculpting.md` names the call.
4. `bench/clay.py` `smooth`/`polish`, `bench/locks.py` `on`: hold the round forms, locks, masses and plane rims too, or say
   which lines the pass softened by more than .03 mm. Done when a test shows it; line in `sculpting.md`.
5. The same zigzag in the other marching-cubes users: `bench/forms.py:341`, `bench/heightmap.py:150`, `bench/rods.py:70`
   (`solid`). Mend through `facets.even`, one function. Done when a test like `test_clay.test_a_polished_form_shows_no_zigzag`
   fails before and passes after for each (p95 < 1.2, p99 < 2 deg). The list is from reading, none measured.
6. `bench/clay.py` strokes and rolls, `bench/locks.py`: distance along the skin, not through space (it thinned the
   griffin's locks). Done when a test on a thin fold shows no stroke reaching the other side.
7. `bench/cage.py`: the kada head (inner loops traced, ribs, tabs). Done when a judge prefers it to the old build.

## Decisions and numbers written nowhere else
- Evening: 2 rounds in `clay.finish` and wires, 5 in `locks.finish`; at most one grid step per point.
- `clay.finish` evens before the finger hole is cut, so the CAD cut stays exact.
- Teeth limit .5 per cm2 of sculpted skin: our judgement, no source (designer STLs have 40-74 thousand creases).

## Traps
- `facets.mend` moves the mesh's points in place: copy the vertices first, and pass the same `wanted`, or you measure nonsense.
- `tail` on a test run hides the exit code; print `$?` first.
- `bench/test_locks.py` takes about 4.5 min, `test_pave.py` 5.5, `test_general.py` 4.5.

## Lost with this machine
Only throwaway measuring scripts and public-domain Met photo downloads in the session scratchpad; the numbers are above,
the photos can be fetched again.
