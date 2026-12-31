# Night checks 2 (branch claude/night-checks2)

Five holes found by the builder of the link bracelet (`handover/night/piece-4.md`). Hole 3 was left to merge-a.

## Now true
1. **Bought parts** (`bench/finish.bought_problems`, called by `sign_off`): every finding and every pearl fill is
   checked against the metal by solids. Refused with place and volume. A pearl with more than 0.5 mm2 of skin lying
   on the gold is refused as trimmed or without room.
2. **Printers**: the first note of a sign-off, and a line on the spec sheet, say how many printers and casting
   machines accept and the one reason most refuse, with its place (`bench/machines.said`).
4. **`tools/sign_record.py sign`**: a failing run writes `sign_off.failed.json`, `--trial` writes
   `sign_off.trial.json`; a passing record is not overwritten.
5. **Windows** (`seat_stones._window`): a cut "seat" with nothing to sit on in two opposite directions is no seat.

## Signed records that would change answer on the next sign (not re-signed, not edited)
| piece | what is refused |
|---|---|
| rehearsal_r2 | jump rings 0.523 and 0.008 mm3; two pearls trimmed to the gold (59.8 and 34.6 mm2 of skin) |
| rehearsal_r3 (both weights) | two ear posts, 0.563 mm3 each: sunk 0.25 mm "for the solder", no hole |
| rehearsal_r6 (both weights) | all six jump rings, 0.557-0.640 mm3 each, standing in the pendant body |
| H5 | four chain ends, 0.087-0.323 mm3 |
| N5 | two chain ends, 0.052 mm3 each |

Pass: N6, N7, glbr0031, met238030, met446732, neck10010, rehearsal_r1, r4, r5. CB05, CB17, CB23 not checkable
(no build.py in git). night-piece-4's rehearsal_r2: pearls pass, `chain_left` 0.105 mm3 refused.

## Decisions taken on the safe side
- A post or ring end sunk into gold "for the solder" is refused. The lead decided it stays so: the metal file must
  hold the drilled recess or hole, and the refusal says to cut it or move the part.
- Enamel and inlays are not bought parts (made to fit); faceted stones stay with `gem_fit`.

## Not done, and traps
- glbr0031 at 256be95 still shows 5 empty seats (was 12), so `render_job` still refuses its pictures: one claw
  reading in a slit, one 0.7 mm pit, three "vote" readings in coves or on a plain hole. None is a window.
- On the same piece, one missing stone (no. 2 of 31) was noticed before only through a window beside it; it is not
  noticed now. Its own claw seat was never found by the detector.
- A channel with an open slot under it gets no per-stone seats, before and after.
- neck10010's `build.py main()` (not `build()`) passes a plating zone as a finding; the new check would refuse that
  run. Not tried.
- `tools/judge_pack.py` calls `sign_record.sign`; a failing sign there now leaves the old record in place.
- The machines table is now computed before the PDF, inside the files step.
