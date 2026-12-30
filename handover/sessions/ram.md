# ram: gold ram's-head amulet, Met 547771 (1989.281.98, public domain), form in matt clay from four museum photos

**Overtaken on 30 December: points 2 to 6 and the loop are worked. State, numbers, next steps: `handover/night/ram.md`. Below is the history up to `4b872cf`; its rules, keeps and traps still hold.**

All in `analysis/opus_sculptor_ram/`; its `README.md` has the numbers, camera checks, guesses and run lines. "Left/right" = the picture's side in the FRONT photo.
In code: `+` = right (seen in the left profile, view L), `-` = left (right profile, view R). mm; x right, y up, z to the front viewer. Views F, L, R, Q (three-quarter).

## Branch and hashes
Branch `claude/opus-sculptor-2`.
- `a316c77`: last finished state, safe to merge (this folder only). Edges, horn roots, brow/eye/cheek reworked.
- `b9d3f68`: what the two judges saw ("before" in `before_after.jpg`).
- The commit after `a316c77`: this file and `checks/kit/` (measuring scripts). No clay changed. No WIP commit: nothing half done.
- `claude/master-b-sculpting-surface` bd93ac07 is NOT merged; the clay here has its own small engine, `clay.py`.

## Tests
On the state of `a316c77`, after its last change: outlines, judges' lines, openings, what moved, size (README and `checks/judge_lines.txt`). There are no unit tests for this folder; the engine's tests were not run (engine untouched).
All of them were run again from the repo files with `checks/kit/all.sh` (20:20 to 20:28 UTC): same numbers. `zoom.py`, `elbow.py`, `grid.py` ran only from the scratchpad, before their paths were changed.
No judge has seen `a316c77`.

## Done (the judges' six points; both said MEND FIRST: "The drawing is right; the planes and joints are not")
| | point | state |
|---|---|---|
| 0 | does the chain melt edges? | done: a little. Last smoothing halved: a .3 edge came out .40, now .34; a sharp one .29, now .18 (`checks/edges.txt`) |
| 1 | horn roots | done, not judged. Sharpest turn from the side: right 20 -> 15 deg/mm, left 27 -> 21. Upper arm worst: left .58 -> .40, right .40 -> .21 |
| 2 | brow, eye, cheek | done with rests, not judged (below) |
| 3 | muzzle | not begun |
| 4 | cobra, disc | not begun |
| 5 | lower horns, tips | not begun |
| 6 | ears | not begun |
| | then the loop's collar | not begun |

## Wrong or weak
Worse than before:
- Right brow edge above the eye .24 to .41 too narrow (was within .05).
- Hood up to .29 too wide at front row 340 (was .02): the lighter smoothing. Mend with point 4.
- Small spots outside the two regions moved more than the allowed .1: muzzle folds up to .55 (at about 2,-13,12 and -1,-13,12), hood edges .20, ear edges .18. Probably the lighter smoothing; not looked into. Right ear's underside up to .84: the guessed fill, on purpose.
- Front outline worst 2.61 -> 2.69 (small openings by horn and ear).

Still wrong (my eye):
- Three-quarter: the lid covers about half of the bead; in the gold the bead shows fully.
- Lid edge ragged close up; small nick at the front of the right profile's eye.
- Right profile: a light ridge from the tear groove down the cheek; the false crease to the mouth is weaker, not gone.
- Small step at the inner side of the guessed fill under the right ear; fine ripples on the right ear's stalk.

Assumed or unproven:
- Bead stands about .6 out by how it was placed; NOT measured on the three-quarter photo, which the judges asked for.
- Brow edge radius: laid at .25, not measured on the finished piece nor on the photo. The lead asked for the width of the light's change across the edge on the photo, in mm, written down.
- The plane under the brow must be FLAT, facing up and out, not a hollow (lead). Not checked by surface direction against the lit part of the photo.
- Cheek below the eye taken in about .3, judges said about 1: at .6 the front outline went wrong.
- Right horn's upper arm beside the front opening: 1.01 mm off without the named shadow mask (`SHADOW` in `traces.py`). Open.
- I MOVED A TRACED LINE: left horn's inner edge in the front photo, `traces.py`, first piece now `(436,652),(400,651),(368,655)`; the old one followed a lit edge .4 above the opening's rim. The lead agrees; a fresh judge should confirm.
- Depth 21.2 against 20 recorded; back, throat and all wire-hidden places are guesses (README).

## Pending, in order (one region at a time, nothing else moves more than .1; after each: change, before/after number, crop photo | before | after)
All in `form.py` unless said. Judges' numbers are by eye: measure on the photo before cutting.
1. **Rests of point 2.** `BROW`/`c.fall` depths (`+` list) until `judge_lines` gives the right brow edge 6.8 6.9 6.9 within .1. `EYE` and the bead loop below it: free the bead in Q. Done when the bead shows fully in Q, standing .3 to .8 measured there, and the ridge over it is gone.
2. **Muzzle (3).** "Nostril = wide open triangular pit at the outer top, then a nearly straight channel slanting in to an open V; the M-step, end pits and stacked lip folds away; full smooth upper lip and one low mouth line; round chin; the tab tapered and grown out of the chin, not a box."
3. **Cobra, disc (4).** "Neck in profile about 4.5, gold about 3: take it off the back, with the lump under the disc. Eyes set in (.3-.5 a side), snout one with the head, hood foot a square block standing .5 proud. Disc: a ball seated with a tight crease, no cone." Also hood width at rows 300/340/380 back to 5.52/6.21/5.89.
4. **Lower horns, tips (5).** "Clean taper without hump, notch and knob (right about .8-1 too heavy outside); in profile the last 5 mm about 1 more body, blunt tip; the inner flat with a crisp ridge."
5. **Ears (6).** "A solid cup: wall .8-1, roll continuous from root to blunt tip, bowl .5-.8 deeper, a lower rim and an inner end wall, clean seat on the horn. No nipple tip, no pinched blob." Redo the guessed fill under the right ear with it.
6. **Loop**: collar about 1 wide, round outline.
7. Closing judges (fresh, not the sculptor) on the mended spots only, with `before_after.jpg`. Only after their yes: ribs, cobra rungs, metal.
8. Open order of the lead: offer the one-sided edge tool (`Clay.fall`) to the shared sculpting kit (session B), so there is one and not two. Not sent.

## Decisions and numbers
- Keep: outline, proportions, eye place, horn sweep, hood and loop outline (both judges). Do not widen the head.
- Cameras are fixed: never run `cams.py` again, it overwrites `cams.json`. `horns.py` need not be run either; `roots.py` fits the first 24 (`+`) and 31 mm (`-`) of the horns into `roots.json`.
- px/mm: F 37.7, L 41.6, R 38.1, Q 57.2. Head axis (y,z) = (-.86,.51), across it (.51,.86).
- Openings in front, gold: left x 367-430, top 650; right x 949-1005, y 682-725. Each edge within .3 is fine (lead).
- Eye read off the photos: left profile bead x 510-630, y 770-865 (2.9 x 2.1 mm); right profile x 715-825, y 785-835.
- The two sides are handwork, not mirrored. The museum's wire and pin are the stand: left out.
- Rules given: no limits loosened, no photos in the repo by themselves, no paid service, no pull request, no metal before the form is signed off, the sculptor does not judge the own work.

## How to build
1. Four photos into one folder: names in `marks.py` (`FILES`, plus .jpg), from images.metmuseum.org/CRDImages/eg/original/.
2. In `analysis/opus_sculptor_ram`: `../../.venv/bin/python look.py PHOTOS out.jpg .12` (quick, about 40 s; use .1 for the pictures).
3. Before a change save the old state: the four `clay_*.jpg` and `np.save('before.npy', form.build(.15).mesh()[0])` in one folder BEFORE.
4. After it: `bash checks/kit/all.sh PHOTOS BEFORE` (about 8 min; rewrites clay.txt, before_after.jpg and checks/judge_lines.txt).
5. Close-ups: `PYTHONPATH=. python checks/kit/zoom.py out.png "[('Q',860,1080,1140,1360)]"` after a build, with `PHOTOS` set. Crops of before_after.jpg: list `W` in `checks/kit/before_after.py` (F, L, R only).

## Traps
- Outlines within .1 to .4 say nothing about planes and joints: both judges failed a clay with good outlines. Look close, in all four views.
- A hollow shaped like a bell looks melted at any smoothing. For an edge use `Clay.fall` (skin falls away on one side of a line). It needs averages along the line (nearest point jumps in bends) and a fade past both ends.
- A box-shaped cut for the brow leaves a pit in the other profile. A gap all round the bead reads as a ring: room under the lid only.
- The fit to photos turns horn ends to the camera inside the skull, so thickness and bend are tied in `roots.py`.
- Lit edges and shadows are not form edges: check a traced line in two photos.
- `form.py` stops with "sight lines miss the clay" when a line's last point lies off the edge: end it one point sooner.
- Changing the skull rings to fix the brow moves the whole head; use local lines.
- Run every check AFTER the last change.

## Lost with this machine
The photos (public, step 1), pictures of single tries, old form backups. Nothing else: the scripts are in `checks/kit/`.
