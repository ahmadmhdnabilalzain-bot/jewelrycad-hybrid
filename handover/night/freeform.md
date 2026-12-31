# Night session "freeform" (branch claude/night-freeform)

## State
- audit-06 merged; lead branch merged; its page's steps 1 and 2 done (plain arc declared, ripple refused).
- The 41 sketched pieces: **9 solid before, 7 after**. The pass mark "more right than before" is **not met**.
  CB03 and N3 were solid and are now refused: a band was laid across the hollow under their head, metal the sketch
  does not have. The old gate could not see it. Every piece: `freeform_table.tsv` beside this page.
- Solid now: CB05, CB18, CB19, CB21, CB22, N1, N6. Stop (not built, with the reason): 9. Refused: 25.
- "before" = the plain merge (799b380), "after" = 4455ce8. Both built on this branch, not on the lead's tree.
  On 9383ce3f (lead merged) the seven solid ones were rebuilt: solid, the same readings.

## What changed, by cause
- Band read once, on the sketch (openings bridged after the surface fit): mm2 fell on rg154, rg168, rg173, CB04,
  CB07, CB09, CB14, N4. None of them crossed the limit.
- Gate: a band the sketch never had is refused, in the lower half by arc (30 degrees), under the head by area (0.40).
- Gate: a right-angle edge reads the same however its corner rounds (SIDE_COS 0.001). An earlier 0.1 of mine moved
  readings on curved pieces and was wrong: the gains I reported from it (ring008, glbr0031) do not exist.
- Lighter versions of a plain band no longer read as ripple or as "another order".
- No limit moved.

## Traps
- A test builds its variant by replacing text in a fixture: an argument added in the middle makes the replace do
  nothing (test_jeweller, `'../x'), cam`).
- A piece build takes up to 6 GB and the box has no swap: two builds beside tests are killed (exit 137).
- The gate's reading depends on which faces it averages at an edge: compare gates on one mesh, never two builds.

## Not done, next steps
1. Builder: lay no band under a hollow head (lead's step 2): `freeform_step2.patch`, **not applied**, because its
   measure is not met. Under the head: CB03 88 -> 0.52 mm2, CB13 87 -> 7.97, N3 15 -> 0 (bar 0.40). The other seven
   stay solid; CB05 moves 0.27 -> 0.23 and N1's step 0 -> 0.02. It rewrites two expectations in test_freeform_function
   (a band was wanted across a hollow), all 32 functions passed before the merges.
2. Lost engraving (CB13): no gate. A prototype also fired on solid pieces (N1 213 mm2), not understood, not pushed.
   The lead's `lost_mm2` refuses a lost part of the form; it was not read against these 41 pieces.
3. The ripple check against designer files: not run (no designer files here).
4. Cause not mended: steps on the band's join (CB01, CB07, CB14, N4, rg168, rg173, ring008, glbr0031, rg112);
   walls under 0.35 mm that thickening cannot carry (rg230, CB10, N5, neck10010: hand to the bench path).
5. Lead's gate reads without the declared band: its figures on filled pieces (2.5 to 290 mm2) are not comparable.

## Tests
Merged code 9383ce3f, every function run on its own: 126 pass in 15 files (ripple, plain band, gate-facing,
versions, joint, split, swivel, hand-over, general) and 67 of 67 in test_jeweller. 0 fail. Not run on 9383ce3f: the
rest of the suite (the lead runs it). The lead branch moved 33 commits after that merge; no conflicts, not merged.

## Closed 31 December, what is left to whoever takes this over
- The lead tip 4659086d is in this branch. Nothing was merged or run against anything newer.
- Two tool faults from piece-2 (12: the customer-picture gate takes petal openings for empty seats on rg154, rg173;
  30: a re-made mesh loses the seats' record) were sent here and **not started**: the close-out came first.
- CB and other brand pieces: no further work (lead's order). It was read late: seven solid pieces, five of them CB,
  were rebuilt once after it was sent, to check the final code. Nothing new of theirs is in git.
  Go on with N3 and the rg and met pieces.

## Step 2 is in (after the close-out; this replaces the "not applied" lines above)
No band is laid where the head is hollow. On 8daa5ccd, without -> with: N3 refused (head 15.05 mm2) -> solid
(head 0, step .328, volume 223.5 -> 205.9 mm3); N1 solid -> solid (step 0 -> .022); N6 unchanged. Brand pieces
were not built. N3's picture: the sketch's gap now stays open; its ends are cut blunter than the sketch's tips.
Green: freeform_function 32, freeform_blemish 14, plain_band 7, general 9, test_freeform, test_pendant_build.
