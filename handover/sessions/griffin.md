# griffin: gold griffin head, Met 324171 (public domain), clay from four museum photos

All of it lives in `analysis/opus_sculptor_griffin/`; its `README.md` has sources, measures, guesses and the run line. Left and right below are the picture's side unless it says "head's own".

## Branch and hashes
Branch `claude/opus-sculptor-3`.
- `eba9245`: last finished state, safe to merge (this folder only, engine untouched). `10c7a1d`: the same clay, older README. `fb9b56f`: the clay both judges saw ("before" in the region pictures).
- The commit after `eba9245`: measuring tools and this file. No WIP commit: nothing half done.
- `claude/master-b-sculpting-surface` bd93ac07 is NOT merged here.

## Tests
- Clean build from an empty folder with the code of `eba9245` (19:56 to 20:07 UTC): head and bar each one closed body, no air shut in. Outline miss 95 %: front .18, right .23, left .27, back .43 mm. An earlier clean build of the day came out identical to its working build (0.0); this last one was not compared.
- Every script in `tools/` ran once. No unit tests exist for this folder. The engine's tests were not run (engine not touched).

## Done
- Cause of the "draped, melted" look: our own evening passes (table in the README). `masses.py` now lays cheeks, bags and locks last, with cut edges.
- The judges' list, seven regions:

| | region | state |
|---|---|---|
| 1 | right cheek, bags | done, three rests (below) |
| 2 | locks | done in the side views; tips and back view weak |
| 3 | beak root, beak | done, two rests |
| 4 | brows, sockets | only the eye rings (thin collars, .17 mm); brows, saddle, torn seam, band, socket crease not begun |
| 5 | ears | not begun |
| 6 | crest | not begun |
| 7 | mouth corner, lower beak tip, lip roll | not begun |
| | collar dents, stray ridges; then fine work | not begun |

Pictures photo / before / after: `region1_cheek.jpg`, `region2_locks.jpg`, `region3_beak.jpg`. Whole views: `clay_*.jpg`. No judge has seen this state.

## Wrong or weak
- Front, left cheek beside the mouth corner: the fold curls into a deep hollow; the gold has flat slanting folds.
- Lowest locks run together, in the right photo into a small knot; the gold has separate tips. From behind the locks are streaks, not short full scallops.
- Beak: a dent (about .15 mm, by eye) in the front profile just above the lip. Setting the groove's course back by .17 did not cure it, so its cause is elsewhere. Shield tip about .4 mm too high in the front view.
- All heights of masses, locks and shield are set by eye; no photo measures them.
- The museum-light pictures the lead asked for (front and left, fitted light beside ours) are not made.

## Pending, in order
1. **Fold form for `engine/bench/clay.py`: NOT written.** Session B asked for: line, which side is over, height, edge radius (default .2); it should append `(line.points, height)` to `clay.edges`. What exists is another form, `masses.py` (`picture`, `masses_on`): closed outlines on a side photo as one height map. It has a cut edge, no radius argument, no unit test, and uses this folder's own `Field`. To write: start from `_stroke(profile='step')`, whose high side fades over a width; the over side should stay full instead. Done when the ledge and edge in `tools/edge.py`, as a unit test, come out with the radius asked for (within .05 mm on .1 mm cells).
2. Rests of regions 1 to 3. `masses.py`, `MASS['R']`: 'lock 8' to 'lock 10' (knot), 'eye strand' and front end of 'cheek' (front hollow). `masses_on`, variable `face`: how far masses wrap round to the back. Dent: write out the front profile (largest x per height) after each of `beak_on`, `shield_on`, `lips_on`, `true_to_outlines` in `compose.join`, and see where it appears. Done when `tools/tri.py` shows none of them.
3. Region 4: `beak.py`, `BROW`, `FOOT` (third number = depth, saddle .5 to .8 deeper), `corners` (evening .28 along the brow tops, .13 on the band; it leaves the lumpy seam: lay the brows as masses after it).
4. Region 5: `ears.py` (`ROUND`, `FLOOR`): upper rim .4 to .5 narrow and bevelled, bowl wide open, tips as a corner of three planes.
5. Region 6: `crest.py`: three slanting tiers flowing into the skull, channel .5 to .8 deep, trough at the rear plume filled.
6. Region 7: `mouth.py`, `INNER`, `OUTER`: no closed loop at the right corner; lower beak tip .3 to .5 slimmer; upper lip roll .2 to .3 slimmer.
7. Collar dents, stray ridges. Then the closing judges, who see only these spots. Fine work (hatching, tool marks) after them.

After each region: build, look at it enlarged in every view, and check that front 95 % stays at .24 mm or better.

## Decisions and numbers
- Fitted museum light, direction to the lamp as (right, up, toward us): front (.60, .34, .72), even light about 2/5 of the lamp, explains about half of the brightness spread; left (.17, .17, .97), about a quarter. `tools/light.py`. The left ear's dark bowl in the front view is our light: floor against face, photo .29, our light .07, fitted light .47. So do not carve that ear for it.
- Locks: the valley is .3 to .4 under the back (judges' number). Distances to a roll or crease must run along the skin, not through space.
- Pictures read slopes off a copy evened by .07 mm: .1 spreads a square ledge over .27 mm, less than .07 shows the grid along the lips.
- The shield stands .3 proud at its sides and .03 on the ridge: there the side outline already contains it, and more is cut back into a notch by the outline fit.

## Traps
- Look at ALL views after each change: dropping the old locks also dropped the beard under the chin, seen only from the front.
- `true_to_outlines` shaves whatever stands past an outline: thin lids broke, ledges got teeth. Lids and lips are left alone by it.
- Masses are projected along the photo's sight line: without the `face` weight and the 'only between masses' ground they print dents on the neck behind.
- Smoothing after a form is laid undoes it. Even the bare mass first.
- One build takes about two minutes: run it in the background.

## Lost with this machine
Built clays (`clay.npz`, 71 MB, `head.ply`, `bar.ply`). To make them again: the run line in the README, about 2.5 minutes. For a "before", check out `fb9b56f` and build the same way. Tools run from the folder: `PYTHONPATH=. ../../.venv/bin/python tools/<name>.py ...`; `tri.py before.npz after.npz out.jpg R:x0,y0,x1,y1:scale` makes the region pictures.
