# Which way makes a sculpted head (Met 446732, public domain)

```
python analysis/opus_sculptor/region.py out/      # about 7 minutes: three versions of one region, checked and pictured
```

## Step 3: brow, eye and folds in three ways (`region.jpg`)

| | Way | By eye |
|---|---|---|
| a | old build: even bars laid on a ground | plump and clean, but even: round ends, crest in the middle, nothing lies over anything |
| b | a + `masses`, `raise_`, `carve` | **worse than a**: every tool leaves its own edge on the finished bar, so it reads as scars and doubled lines |
| c | `lock.py`: each lock drawn by its crest | the folds flow, narrow to points, lie over one another; closest to the photo |

**(c) wins for the folds and the brow. It is not yet good enough to sell:** the eye is a set of rings round a ball, the
lobe has none of the photo's cut leaves at its end, the tips taper but hardly turn, and the metal between folds and nose is still bare. The dome, frill,
nose and collar in (c) are the old build's bars and look foreign beside the new folds.

Machine check of the half shown (thinnest mm: wall / wire / gap / detail; pattern printers that say yes):
a 1.78 / 0.66 / 0.21 / 0.21, 10 of 10; b 0.68 / 1.17 / 0.19 / 0.14, 9 of 10; c 0.57 / 0.75 / 0.17 / 0.18, 10 of 10.
c's 0.57 wall lies in the 0.4 to 0.6 band where the check warns that the fill depends on the area: it is an edge near
the collar and must be thicker in the whole head. The same shape decimated another way read 0.90 there and a gap of
0.14 (9 of 10), so these figures move with the mesh. Not checked here: the hollow inside, the weight, the back.

What `lock.py` does: the traced line is the **crest**; `back` and `lead` are the widths either side of it (so the crest is
off the middle), the back flank is hollow and dives under, the lead is full and turns back under itself, the root's
blend is 0.5 mm wide and runs out to 0.07, the tip narrows and sinks over 1.2 to 2 mm. Heights are read along the form's
own skin.

(`region.jpg` was made with a valley blend of 0.07 mm; `lock.py` now has 0.18, so a new run comes out a little softer.)

## Step 4: the whole head by way (c) (`whole.jpg`, `kada.jpg`)

```
.venv/bin/python analysis/opus_sculptor/finished.py out/     # about 10 minutes, 7 GB: hollow, clasp, hinge, sign-off
```

`whole.py` makes every form of the head as a crest-led lock or a ball. `finished.py` puts it in the piece's own build
(`agent/pieces/met446732/build.py`), with no limit changed.

**By eye:** closer to the photo than the old head in both views. The eye has an upper lid over a sunk ball, the lobe
carries the head and ends in claws, and the rims lie over a low crown. **Weak:** the nose is a plain bulb with a ring for a nostril, where
the maker cut a forked, notched one; the crown is mirror-smooth, where his is matt and punched; the leaves between eye
and collar are a guess; the claws are longer than his. Nobody but its maker has judged it yet.

| Whole piece, standard version | Old heads | New heads |
|---|---|---|
| Sign-off | castable, nothing failing | castable, nothing failing |
| 18k yellow, cast | 53.40 g | **56.97 g** |
| Thickness across the heads | 10.69 mm | 12.74 mm |
| Thinnest wall anywhere | 0.605 mm | 0.577 mm, on the pierced hoop, not on a head |
| Narrowest gap / finest detail | 0.21 / 0.11 mm | 0.23 / 0.10 mm |
| Pattern printers that say yes | 5 of 10 | 5 of 10 |

- **The head's wall** (chased skin to hollow): median 1.05 mm. From 0.1 to 0.9 of its length, 99 % is 0.80 mm or more
  in every tenth; the least is 0.77 but for about 3.5 mm2 under 0.75 beside the two end cuts. At those cuts (hoop, clasp)
  this measure counts the cut faces too, so it says nothing about the wall there; the sign-off covers them.
- **The dark speckle along the valleys was the mesh, not the render**: at a blend of 0.07 mm on a 0.06 mm grid 1449 edges
  turned over 60 degrees; at 0.18 mm, 287. A few teeth can still be seen at 15 times enlargement.
- Sign-off notes to read before casting: 8 thin tips, 3 patches under the engine's floor but over its fail floor, 10 masses that need
  a feeder, 16 abrupt steps from thick to thin, one clearance of 0.299 against 0.3.
- Not done: the lightweight version, a blind judging, a check of the holes against the photo.

What the soft photo cannot tell: the leaves behind the eye, the lines in the lobe's end, the ring between crown
and nose, the strokes of the fan (their number is ours), the far cheek (made as a mirror of the near one; the maker's middle lies about 0.8 mm off).

The steps for another agent are in `agent/skills/sculpting.md`, "A head of locks"; what the tools lacked is in `TOOLS_WISHED.md`.

## The photo

The Met's original (2221 px) cannot be reached from this environment: `metmuseum.org` is not on its list of hosts. Used:
the 527 px copy in `agent/pieces/met446732/sheet.jpg`, about 11 px per mm, which is soft. It is still the only animal
head with locks among the repository's public photos (the owl met238030 is sharp, but wire and feathers). The crests were
traced on that copy, within about 0.3 mm. **The original should be used before any judging.**
