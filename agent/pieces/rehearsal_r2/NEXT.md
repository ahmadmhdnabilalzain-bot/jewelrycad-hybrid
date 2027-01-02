# rehearsal_r2 (parrot pendant): where it stands, 2 January 02:00 UTC. NOT SIGNED

`sign_off.json` here is the OLD metal. Today's metal (piece as of 0554b7fd) was refused; git does not
keep `sign_off.failed.json`, so what it says stands below.

**Accepted by the lead:** neck, feathers, back, shoulders, eyes, pearl and its seat (do not change them), pistil, petals, feet, the closed
corner under the flower. `palms_pistil.jpg` shows the last two beside the photo.

**Proven on 0554b7fd, LIGHT weight, built and read alone (not on the written files):** bird 12.97 g, top mount 1.40, eyes 0.02 each; one body each;
five tests of the bought parts pass; no enamel or hole fault; hollow wall passes; quality gate passes, facets 4.53 degrees (limit 5).
**Proven in parts:** the film of 0.08 mm behind the right shoulder is gone (standard weight, build before the last two commits). Leg edges:
the metal stands within 0.1 um of the drawn form; the ripple in close crops is the picture's 0.05 mm facets.
**Signing of 01:06 to 01:49: standard weight REFUSED, for one thing only:** facets, turn p95 6.14 degrees (limit 5). All else on its written files passes
(16.71 g cast, 17.58 g gold, four castings, 2 of 10 printers, 10 of 10 casting machines). The LIGHT weight was not judged: the tool stops when the
standard one fails.
**Cause, measured on the written file:** 1586 of 28023 graded pairs turn more than 5 degrees (5.7 %; 5 % may). Perch now 5, thighs and belly 659,
breast and back 361, feet and tail 296, top 231. Of the 1020 between thighs and breast at least a quarter lie at z = -3.1, more than half face forward: most likely the floor
of the hollow behind the big pearl, which the standard weight has only since ee078fa4 (`body.hollow`, `CORE_SHELL`). The pearl hides it.
It says (2.08, 5.19, 3.17) in the report; that is only the worst single place.
**Mend, not tried:** draw that hollow finer or as an exact solid, or move its skin on to the true form as `perch.settled` does. No change of form, no
change of the limit. About 200 pairs fewer are enough, more is safer.
**Not proven:** the light weight on its written files; likeness; camera score.

## Next steps
1. Mend the hollow's facets, run `pre.py std` (its `gate` line must say pass), then sign (30 to 40 min standard, then about 35 min light, 13 GB, nothing beside it):
   `curl -o photo.jpg <address in NOTES.md>`; `.venv/bin/python agent/pieces/rehearsal_r2/cut_photo.py photo.jpg photo_cut.png`;
   `MALLOC_ARENA_MAX=2 .venv/bin/python tools/sign_record.py sign rehearsal_r2=photo_cut.png`. Keep the session awake.
   After any change of form run `SCRATCH=<dir> .venv/bin/python handover/night/piece-4/pre.py light|std` first (15 min each; it wants the photo at
   `data/night/r2/photo_cut.png`): it reads all that refused this piece so far, bar the written files.
2. `making.yaml`: draft in `handover/night/piece-4/making_rehearsal_r2.draft.yaml`. It had no problem against an older record under `bench/making.py` of
   branch `claude/night-how-made` (322de60); ask it again against the new record.
3. `NOTES.md`: new text in `handover/night/piece-4/NOTES_rehearsal_r2.draft.md`; put grams and hash where it says SIGNED_BLOCK.
4. Sheets beside the photo (1500 px or more), customer pictures (3000 px, 16 samples, with and without enamel), likeness, three fresh readers.

## To tell the customer and the caster
Millimetres may be off by 13.5 % (one known length). The bed is open from behind: investment and polish are washed out BEFORE the pearl is set, the
pearl's cement closes it. Only 2 of 10 printers take the standard bird: a V cut 0.06 mm wide at [3.03, -0.7, 4.03]; worth opening.

## Traps
- `feathers.py`: a new pitch or leaf size changes which leaf gets which colour. The signing imports the code again for the light weight: do not edit
  the piece or the engine until both are through. Narrow cells: cut them as exact solids, the 0.05 grid makes steps of 7 degrees.
