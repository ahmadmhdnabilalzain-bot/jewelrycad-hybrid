# Griffin: where to go on (2 January)

Branch `claude/night-griffin`. Signed and castable: **only the two 18k files of `8ac9de12`** (README, "Run"). Judges 5 and 7 on them: same piece yes, luxury NO. Everything after that commit is clay and hand work, **not signed**; the signed pair fails the new hanging check, so it is not to be sold as it is.
Pictures (photo beside ours, same camera): `analysis/night/griffin/`.

## The joint list of judges 5 and 7
| point | state | figures, picture | where |
|---|---|---|---|
| Ruffs | done, the lead accepted them. Judge 7 also wants: round-backed rolls, no flat strip between two, one narrow groove, .4 to .5 high, about 8 on the viewer's left. **Groove width and the number of rolls were not measured against that** | outline scallops .46 .53 / .59 .61 .22 / .35 .81 .57 .39 / .80 .55 mm; `ruffs_try_clay.jpg` | `left.py` RIDGES, UNDER; `right.py` WIDE, RIDGES, UNDER; `strips()`; `scallop.py` measures |
| **Lips from the front** | **OPEN, nothing begun.** The gold: a full rolled rim runs unbroken round both corners; the lower lip is one thick clear edge with a small point in the middle. Ours: the slit ends in tight corners without the roll, the lower lip is flat, its inner edge ragged, a short doubled line under it | `open_lips_and_neck.jpg` | `mouth.py` (INNER, OUTER, ABOVE, HOLE, `lips_on`, `opening`); traced lines 'lip R/L ...' in `lines.py` |
| Eye rings | done | .26 (right), .28 mm (left) wide .06 mm under the top, thinnest .24; `eyes_again.jpg`. Floor .35 and .45 under the top: judge 7 wants it nearly flat, so look once more | `detail.py` `hoops()`, `hoop()`; cup: `left.ringed(floor=)`; `ringw.py` measures |
| Left ear | done | 12 pairs on one line, 48 px apart; six notches 104 px apart; rim .24 mm at the thinnest, .1 mm under the crest (was .29); `left_ear_again.jpg` | `detail.py` SPINE, PAIRS, EARS; `rims.py` measures |
| Ledge behind the left ruff | done | `behind_left_ruff.jpg` | `forms.py` NECK, "the corner behind the ruff" |
| **Loops and squiggles on the right neck** | **OPEN** | `open_lips_and_neck.jpg`, right half. They are most likely the rims of single hammer blows (not proven). Try: closer blows (SPREAD), so flats meet in edges, or none there | `detail.py` SPREAD, FACE, BLOW, `calm()`, `work()` |
| **Brow and eye edges .4 mm** | **OPEN in the form.** Signed: .26 (18k) and .32 (light), and polishing can take .2. Done: sheet and `making.yaml` name both edges. The rings cannot be .4 and narrow: the lead has to choose | | `forms.py` BROW, LID, EDGE; `left.py` BROW_OUT, BROW_IN, LID_IN |
| Hanging | done | trial castings 4.45 (18k), 4.63 degrees (light), 5 allowed, settles by itself; measure it again on the final files | `engine/bench/crossbar.py`, `hang.py`; `compose.py` BAR_UP, SADDLE |

Do not copy the gold's wear, pits or cracks.

**Trial casting of this very form, light version only, in a work folder and not a fresh checkout:** thickness, clearance, print, weight pass; 13 masses want a feeder, none severe; hangs 4.64 degrees; no blind well. **One nick is open and the sign-off would refuse it: .047 mm deep, .83 across, at (-1.68, -5.35, -6.73) mm, by the left corner of the mouth:** look again once the lips are done. 18k was not cast with rings and ear as they are now.

## Order of the work
1. Lips, neck, brow edges, one form at a time, each picture beside the photo.
2. Crops of lips (front), eye, ear, both ruffs beside the photo to the lead: `GOLD=1 $P seen.py $W/detail.npz out.jpg F:1560,1680,2600,2330:1 '|' L:1480,770,2270,1420:1.5`
3. Merge the newest `claude/eloquent-mccarthy-i5h0l3` (not merged here yet), rerun `engine/test_ornament.py` and the tests in `tools/`.
4. Build and sign both weights from a fresh checkout; build a second time in another one and compare the sha256. Then `making.yaml` beside `sign_off.json` in `agent/pieces/met324171/`, new sheets, new figures in README.

## Commands (from this folder, `P=../../.venv/bin/python`, `W` a new empty folder; `uv sync --locked` first)
| | minutes | GB |
|---|---|---|
| `masks.py photos $W; head.py $W; ground.py $W .07; sculpt.py $W ease; sculpt.py $W closed; detail.py $W` | 12 | 8.3 |
| a change in a form: `sculpt.py $W ease; sculpt.py $W closed; detail.py $W` | 12 | |
| a quick look: `sculpt.py $W try` | 2.5 | |
| only the strokes: `detail.py $W .044 again` | 2 | |
| `metal.py $W 18k .80 .60 .50 15.5` and `metal.py $W 18k_light .70 .60 .50 15.5` | 3 each | 8 |
| `cast.py skin $W NAME 18k $W/out` | 8 each | 5.2 |
| `cast.py check $W NAME 18k $W/out`; `hang.py $W/out/NAME.stl` | 3 each | 4.5 |
| `cast.py sign $W NAME 18k $W/out`, nothing heavy beside it | 12 each | 10 |

## Traps
- Sign only what a fresh checkout makes; an old `ease.npz` cost a round of signing.
- Any change of a `.py` here makes `ease.npz` stale: `ease` before `closed`.
- `cast.py` loads `detail.py` without this folder on its path: no import of the folder's files at its top.
- A ring's foot too steep (`out` too small) tears the socket of the left eye; floor lines too near the next ridge's root tear a ruff.
- Nicks: after any change look at the trial casting (`bench.nicks.find`); one in a valley floor is named in `cast.PINCH`.
- Check what this page or README claims against the code: README named eye rings for a whole round that were no longer there.
