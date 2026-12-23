# fix-03 (audit 03: photo and stones)

## Branch and hashes
Branch `claude/audit-03-photo-stones`.
- Last finished: **e79103c8** (second tip f58dbb43 merged). Code after it: none. This file is a later commit.
- WIP: none.
- Contains: `bench/gem_fit.py` (each gem against the seat cut for it), the seat record (`seats.py`: tags on the cutters,
  `seat_level`, `seat_body`, `seats_from_data`), the handover carrying every field of a Piece (`jeweller/handover.py`:
  `pack`, `unpack`, `_words`, `STAYS_BEHIND`), no automatic stone finder in the draft (`bench/start.py`, `pair.py`).

## Tests
Run from `engine/` with `PYTHONPATH=. uv run --no-sync python <file>`; files in `engine/cad` and `engine/bench` with
`python -P` from their own folder and `PYTHONPATH=<engine>`.
On **e79103c8**, green: `bench/test_gem_fit.py`, `test_handover_fields.py`, `test_jeweller_handover.py`, `test_bench.py`,
`bench/test_pave.py`, `bench/test_pair.py`, `bench/test_start.py`, `bench/test_stones_on_photo.py`.
Did not finish (stopped at the time limit): `test_handed_over.py`, `cad/test_heads.py`, `bench/test_bench_brief.py`.
Did not run on this hash: the rest of the 104 affected files, `test_seats*.py`.
Earlier, on 54222bec..33ec7e09: 101 files ran; reds then were since mended, or are the `cad/` four below.

## Done
- A gem is held against its seat record for size, height, offset and tilt; no record borne out by the metal = open line.
- The record crosses the handover as data (kind, size, pose); the grader rebuilds cutter and height and judges the mesh.
- `as_set`, `words`, `remarks`, `shut_mm`, assembly `bought`/`notes`/`heads` now cross (they were dropped: words were
  never read back at handover). `test_handover_fields.py` fails for a new field neither carried nor named.
- A weld through a trimesh (`trimesh_to_manifold`) keeps the record. `assembly.joints` (gaps C b9e620c5) is packed there.

## Wrong or weak
- **The full affected run (104 files) never finished on e79103c8.** It was stopped for this wrap-up.
- `N6` loses its record: `pair()` joins copies with `trimesh.util.concatenate`, which drops metadata. Open line.
- `N7`, `glbr0031`, `met238030` cut seats by hand: open lines. An open line holds the sign-off.
- `rg154` read no stone before the weld fix (`build.py:289`); not re-measured after it.
- `rg173`'s 7 false faults: fixed by test on the same seat type; `rg173`, `rg230`, `neck10010` themselves not run
  (their photos are not in the repo; session 10 has them).
- Seats cut with a non-default cone angle, fit or head fit may rebuild differently and read as open lines (assumption).
- `cad/` `test_bracelet_line`, `test_bracelet_station`, `test_shanks`, `test_locket` failed under `python -P` on
  33ec7e09; not compared with the base.

## Pending, in order
1. Full affected run on e79103c8: every test importing `seats`, `gem_fit`, `checklist`, `handover`. Done when green or
   each red is shown red on f58dbb43 too.
2. The four `cad/` reds above: run them on f58dbb43. Done when each is named as old or mended.
3. Lost record must fail in the builder's own run (lead's order), `bench/piece.py` `Piece.__post_init__`: raise when
   library seats were cut and the metal carries no record. Lead: yes, together with `N6`'s edit, so that `pair()` carries the record.
4. Rebuild `N7`, `glbr0031`, `met238030` with the library cutters (after the third merge).
5. Camera scale with session 02: compare a second known length (bore or overall width) in photo and build.
6. Name why the rim compare missed 2 of 68 stones; band width at 5 places.
7. A small blind set (~40 each) for bezel and lone prong with the mended reader prompt, rules frozen before.

## Decisions and numbers
`bench/gem_fit.py`, set on planted faults (assumption beyond those): height 0.05 mm (planted 0.1), beside 0.1 (0.3),
tilt 2.5 degrees (5), cutter full of metal at most 0.002, pushed 0.1 mm in at least 0.001, seat surface shown 0.03.
True seats read 0.000 full; a 6.5 mm claw head shows only 0.067 of its surface.

## Traps
- A share of seat surface on metal alone accepts a record 0.1 mm too high; the push-in test is what refuses it.
- manifold leaves `run_transform` empty when nothing moved.
- Feeding run ids back into `m3d.Mesh` would change what `simplify` may collapse; the record rides beside instead.
- `test_jeweller_handover.py` holds a whole build script in a string: an edit near its imports can land inside it.

## Lost with this machine
Only probe scripts and logs in the scratchpad (planting faults on real pieces: move each stone by 0.1 mm or 5 degrees
and call `gem_fit.check(metal, stones, as_set)`). Nothing needed.
