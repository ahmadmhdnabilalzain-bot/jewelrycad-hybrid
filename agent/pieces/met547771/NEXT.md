# Ram's head met547771: where it stands, 2 January 2027, 01:00 UTC

Branch `claude/night-ram`. Nobody from the old session can be asked; this page and `handover/night/ram.md` are all there is.

## State
- **Signed: eea3d341** (built at feb7d9ab). Solid 66.1 g, light 51.9 g with its two plugs, both castable, 10 of 10 printers. Hashes of both STL: `NOTES.md` 10. The files themselves are NOT in git, they are built again.
- **WIP, clay only, NOT signed:** everything in `form.py` and `detail.py` after eea3d341 (sides of the face turned to the front, brow line on the viewer's left, flatter balls with a dent). `sign_off.json`, `sheet.jpg`
  and the four views in `analysis/night/ram/` still show eea3d341; only `round3_eyes.jpg` shows the clay. So `build.py` on this branch gives ANOTHER piece than the signed record.
- Words changed after the signing: `build.py` (spec sheet: plug sizes, warning to the customer) and `making.yaml`. Neither has been seen on a finished PDF.
- **Both judges have read eea3d341.** Judge 3, eyes left out: yes expected for both weights once the eyes sit. Judge 7: solid, same piece YES, luxury NO; the light weight not judged.

## The judges' joint list, as the lead sent it, word for word
> From the lead, to ram: judge-7's card on eea3d341 is in. Put this JOINT LIST (3 and 7) into NEXT.md word for word; do not build any more. Standard: same piece yes, luxury no; light not judged (their signing was killed for memory).
> MUST, one build: 1. EYES (worst): brow's front corner cut back on BOTH sides so that from straight ahead one looks into a dark hollow and sees the bead; groove under the bead 0.05 to 0.15 now, to about 0.4; brow over the bead 1.0 to 1.2 and groove above 0.45 to 0.7 are good; judge-3: eye 0.2 inside the brow gap of 0.3. 2. FRINGE: a real step of about 0.2 to the forehead, by eye as in the photo; judge-3: hair line's lip rounded. 3. LEFT NOSTRIL (viewer's): same round upper end and depth, about 1 mm, as the right; now a plain slot 0.6 deep. Welcome: thinner ladder bars (accepted as they are, 17 at 0.60).
> GONE: strokes of the fringe, right nostril, ear root, unnamed feeds in the standard. NOT LOOKED AT: light version (weight, drains, plugs, the "no torch" line).
> Then sign both twice from a fresh checkout, close-ups from the signed file, guide looked at, both judges' points checked by a new judge. Push and report the hash by 01:30 UTC.

Judge 3's own words, as the lead passed them on: "(1) the viewer's-left eye at least 0.2 mm inside the brow like the other one, gap near 0.3"; "(3) the line under the hair: 0.13 to 0.15 proud with a small undercut and blunt ends short of both horns, reads as a strip laid on: round the lip, let both ends fade into the horns".

## Where, all in ONE build
All numbers above were measured on eea3d341. The WIP clay has moved both eyes' surroundings since: **measure it first**, then cut only what is still missing.

| what | where in `analysis/opus_sculptor_ram` |
|---|---|
| 1. Brow's front corner, both sides | `form.py`: `BROW` (1 and -1), `BOSS` (the corner stands OUT over the eye: the first thing to look at), function `face`; front outline of the brow must stay (`edgepx.py`) |
| 1. Groove under the bead to about .4; the one above stays | `form.py`: `BED` (.24, depth of the cut on the cheek's side) and `MOAT` (.24, its width), `bed` in `eye`; `detail.py`, `eyes`, smooths it after that (radius .08) |
| 1. Viewer's-left eye further in | `form.py`: `SEAT['R']` (.15 now), `EYE['R']`, `SIDE['R']` |
| 2. Step to the forehead, lip, ends | `detail.py`, `hair_band`: `STEP_UP` (.15), `rim` (lip), `ends` (fade over 34 px now), `BAND` (its two end points) |
| 3. Viewer's-left nostril | `form.py`, `muzzle`: `CHANNEL[-1]`, `PIT[-1]`; the viewer's-left channel is made shallower and narrower on purpose by the factors `.6` and `.7` in `deep` and `c.crease` (the three-quarter outline holds that wing fuller), so look at the comma's `c.strip` first |
| Lead, earlier: the dent in the balls soft, no ring, no kink in the ball's edge from the front, slow fall, only the lower edge crisp. Still a pit in gold: halve the depth | `form.py`: `DENT_SIZE` (third number is the depth, .14) and the line `dent = ...` in `eye` |
| Light weight: if the eye goes deeper, keep 1.4 mm of wall behind it | `metal.py`: `THINNER`, `hollowed` |

Known and left: the balls' front tips are still .35 mm (viewer's left) and .55 mm (right) too deep. Tilting them out made a snout.
Rules that stand: nothing else moves over .1 mm; no limit is loosened; the sculptor does not judge.

## Commands
```
uv sync --locked && bash render/setup.sh
. analysis/night/ram/kit/env.sh /path/outside/git        # fetches the museum's four photos, checks their sha256, goes to the sculptor's folder
$PY $KIT/clay_build.py formA                             # the clay; stages are kept, only what comes after a change is made again
$PY detail.py $S/cache/formA.npy $S/cache/fineA.npy      # eyes, ribs, hair line on the fine grid
WAYS=cm $PY $KIT/eyem.py fineA "[('F',405,690,540,880),('F',870,690,1005,880),('R',680,720,930,910),('L',390,710,660,930)]" $S/out/eyes.jpg 620 -a    # photo | clay | gold
$PY $KIT/miss.py formA | grep median                     # outline against all four photos; must stay as in handover/night/ram.md
$PY -P $KIT/moved.py fineOLD fineA                       # how much skin moved, and where; OLD = the same two steps in a checkout of eea3d341
$PY $KIT/side.py formA; $PY $KIT/tip.py formA; $PY $KIT/edge.py formOLD formA; $PY $KIT/edgepx.py formA      # eye lines, ball tips, box edges, front outline at the brow
$PY -P $KIT/both_weights.py formA fineA metalA           # locks.finish and casting check of both weights, bare and on sprues
$PY -P $KIT/orders.py metalA solid 0 1 2 3               # sprues united in four orders; the same with `hollow`
$PY $KIT/sheets.py formA metalA                          # writes the four views, customer_size.jpg and detail.jpg into analysis/night/ram/
```
Signing, decided by the lead: `tools/sign_record.py` from a FRESH checkout without kept files, twice, in two folders, then compare the sha256 of both weights:
```
git clone --branch claude/night-ram <repository> A && cd A && uv sync --locked && bash render/setup.sh
.venv/bin/python tools/sign_record.py sign met547771     # the photo comes from photo.yaml; files in data/proof/signed/met547771/, record in sign_off.json
```
Then: look at the PDF page of both weights with your own eyes; new hashes and commit into `NOTES.md` 2, 3, 10; `sheet.jpg`; views; page; merge the newest `claude/eloquent-mccarthy-i5h0l3` (165 commits behind); tests.

## How long (4 cores, 15 GB)
| step | measured |
|---|---|
| clay from nothing | 5.5 min; after a change in the eyes about 4 |
| fine grid | 6.5 min |
| measuring scripts and the eye picture, all together | 1.5 min |
| `both_weights.py` | about 20 min, alone |
| `build.py`, both weights | 75 to 80 min, alone |
| `sign_record.py`, twice | not measured; reckon with more than 80 min each |

## Proven and not
Proven on 2 January, in a fresh clone with an empty work folder: `env.sh`, `clay_build.py` and `detail.py` give the WIP clay again, difference 0.0 at every point of both grids; outline misses as on the page;
`miss`, `tip`, `side`, `edge`, `edgepx`, `depth`, `moved`, `eyem` run. `sign_record.py` finds the piece, its photo (sha256 right) and `build(photo, light=False)`; it was not started.
NOT proven: `both_weights.py` and `sheets.py` were given arguments in place of fixed names and not run since. Nothing in metal on the WIP clay: no wall, no `locks.finish`, no casting check. eea3d341 was never built twice.
Groove under the bead by our `depth.py fineA formA` (deepest place against the chord of .9 mm across): viewer's right eye .20 to .29 signed, .33 to .43 WIP; viewer's left .20 to .45 signed, .24 to .37 WIP.
The judges say .05 to .15 for the signed one, so they measure it differently: ask how, or cut by their way of measuring.
In gold the WIP eye still shows the dent as a ringed pit with a kink at the ball's edge.

## Traps
- The brow's corner cannot be cut back AND its front outline kept unchanged to .1 mm if both touch the same edge: the outline miss against the photos (`miss.py`) decides.
- The signing and `both_weights.py` take 12.7 GB: ALONE on a machine with 15 GB or more, no picture beside them, or they are killed. That happened to judge 7.
- Right and left: the lists speak as the viewer. In the code the viewer's LEFT eye is 'R' (right profile, x < 0), key -1; the viewer's right one is 'L', key 1.
- `sign_record.py` has never been run on this ram. It calls `build()` only, so plug STL and customer card (written by `main()`) are not in its folder; the sheet no longer names them.
- It builds the solid piece again for the light weight, so expect it to take longer than `build.py`.
- The sprue check is not steady: the same shape with its points in another order gives PASS or WARN (limit .5 mm3). Given to the session "casting". Do not call one PASS a proof.
- Never run `cams.py` or `horns.py`; `arms.py` rewrites `arms.json`.
- The saved fields are keyed by `form.py`'s code for each stage; `horns.json` and `roots.json` count, `detail.py` keeps nothing.
- `making.yaml` is checked by `engine/bench/test_making.py`, which is on `claude/night-how-made` (9cc7efef), not here: 6 of 6 there.
- In `form.py` two equal names of constants overwrite each other without a word: run `tools/test_undefined_names.py`.
- Museum photos never go into git by themselves, only inside sheets beside ours.
