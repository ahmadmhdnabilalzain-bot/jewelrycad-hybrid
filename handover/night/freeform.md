# Night session "freeform" (branch claude/night-freeform)

## State
- audit-06 merged; its page's steps 1 and 2 done (plain arc declared, a planted ripple refused).
- 41 sketched pieces: **9 solid before, 7 after** (4455ce8). The pass mark "more right than before" is **not met**.
  CB03 and N3 passed only because the gate could not see a band laid across the hollow under their head.
  Every piece: `freeform_table.tsv`. That table is **before** step 2 below.
- After step 2, N3 is solid again. CB pieces were not rebuilt: no further work on brand pieces (lead's order, read
  late: five CB solids were rebuilt once after it was sent; nothing new of theirs is in git).

## Step 2: no band under a hollow head
On 8daa5ccd, without -> with: N3 refused (head 15.05 mm2) -> solid (head 0, step .328, 223.5 -> 205.9 mm3);
N1 solid -> solid (step 0 -> .022); N6 unchanged. N3's picture: the sketch's gap stays open; its ends are cut
blunter than the sketch's tips.

## Piece-2 faults 12 and 30
- 12: the customer-picture gate takes the seats a piece's own record names (`metadata['seats']`), not holes found by
  shape; a recorded seat is filled by a stone on its axis or is empty (none of the search's excuses: with them a
  missing 1.75 mm centre stone passed as "an opening"). A mesh with no record is searched as before.
  rg154 14/14 and rg173 8/8 seats filled; each stone left out in turn is refused. Both rings drawn through the gate,
  both sets `catalogue` (preview preset; builds from claude/night-piece-2 5618065a, **pictures not committed**).
  The photos are not in git: built with a blank cut-out of the photo's size, rg173's outline check switched off.
  A claw seat with no cutter is in no record, so the gate does not watch it once another seat is recorded
  (claude/night-seat-gate takes this over).
- 30: the record is not kept by force; the sign-off's open line now says the mesh carries none and to carry it over.

## What else changed
- Gate: a band the sketch never had is refused (lower half by arc, under the head by area 0.40). A right-angle edge
  reads the same however its corner rounds (SIDE_COS 0.001; an earlier 0.1 of mine was wrong, and the gains I
  reported for ring008 and glbr0031 do not exist). No limit moved.
- Lighter versions of a plain band no longer read as ripple or as "another order".

## Traps
- A test builds its variant by replacing text in a fixture: an argument added in the middle makes it do nothing.
- A piece build takes up to 6 GB and there is no swap: two builds beside tests are killed (exit 137).
- The gate's reading depends on the faces it averages at an edge: compare gates on one mesh, never two builds.
- `apply_transform` moves a mesh and not its seat record (`seats.join` moves both).

## Closed 31 December. Not done, next steps
1. Lost engraving (CB13): no gate. My prototype also fired on solid pieces (N1 213 mm2), not understood, not pushed.
2. The ripple check against designer files: not run (none here).
3. Steps on the band's join (rg168, rg173, rg112, ring008, glbr0031, N4); walls under 0.35 mm that thickening cannot
   carry (rg230, N5, neck10010: the bench path).
4. The lead's gate reads without the declared band: its figures on filled pieces (2.5 to 290 mm2) do not compare.

## Tests (every run 0 fail)
- 9383ce3f, function by function: 126 in 15 files, test_jeweller 67/67.
- Step 2 on 8daa5ccd: freeform_function 32, freeform_blemish 14, plain_band 7, general 9, test_freeform,
  test_pendant_build.
- Faults 12/30: seat_stones, seat_detect, gem_fit (27), setter, render_schedule, render_step, stone_tools, cad/plan,
  jeweller_handover (9).
- On 184d83e0: all 67 functions of test_jeweller (test_jeweller 49, the rest by test_jeweller_b, c, d, e, f, play),
  test_jeweller_models, test_jeweller_reserved, test_card_design_match.
- Not run: the rest of the suite (the lead runs it).
