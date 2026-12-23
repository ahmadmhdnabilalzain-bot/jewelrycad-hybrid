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

## Step 4: the whole head by way (c), recut on the Met's originals (`sheet.jpg`)

```
.venv/bin/python analysis/opus_sculptor/finished.py out/     # about 17 minutes, 7 GB: hollow, clasp, hinge, both sign-offs
.venv/bin/python analysis/opus_sculptor/sheet.py 15_95_33.jpg 15_95_33_2.jpg out/standard.stl sheet.jpg     # 5 minutes, 3200 px
```

`whole.py` makes every form of the head as a crest-led lock or a ball. `finished.py` puts it in the piece's own build
(`agent/pieces/met446732/build.py`, not changed), with no limit changed. `sheet.jpg` shows the signed metal, from the photos' own
cameras. `whole.jpg` and `kada.jpg` are the two rounds before it, traced on the soft copy.

**Its maker does not judge it; another session does.** What anyone can see that still differs from the photo: the lobe is broader and its
end less round; the nose has two notches, not the forked plate; the eye has no pupil; the leaf under the crown is missing; the rosette
has 10 strokes, the photo about 14; the whole crown is punched, in the photo its upper part is matt and one row of larger dots runs below.

| Whole piece, 18k yellow, 7 cm wide | Old heads, standard | New, standard | New, lightweight |
|---|---|---|---|
| Sign-off | castable, nothing failing | castable, nothing failing | castable, nothing failing |
| Weight, cast | 53.40 g | **57.23 g** | **47.47 g** |
| Depth across the heads | 10.69 mm | 12.37 mm | 12.37 mm |
| Thinnest "wall" by the machine table | 0.605 mm | 0.608 mm | 0.582 mm |
| Narrowest gap / finest detail | 0.21 / 0.11 mm | 0.26 / 0.15 mm | 0.22 / 0.17 mm |
| Pattern printers that say yes | 5 of 10 | 5 of 10 | 5 of 10 |

- **Depth, from the photo** (`depth.py`, view 2): camera and tube radius fitted on 113 edge points of the hoop alone (median error 0.18 mm), then the
  heads' upper and lower edges. The heads are **1.55 tubes deep** (left 1.54, right 1.55). The tube itself reads 7.8 to 8.0 mm in view 1 and 9.0 in
  view 2, so the heads are between 12.1 and 13.9 mm; the views disagree and we do not know why. Built: 12.4 (`whole.SLIM`), at the low end. The museum's
  "D. 1 cm" fits the tube, not the heads; a first try at 10.8 mm lay clearly inside the photo's outline.
- **Weight:** the Met's record gives 7 x 7 x 1 cm and "Gold", **no weight and no karat**, so nobody can say from it whether ours is heavier than the
  original. Ours sits 45 % in the hoop and 55 % in the two heads with the clasp (standard: 1657 of 3692 mm3 in the hoop;
  lightweight: 1357 of 3063). The maker's piece may well be thinner sheet: not readable. The least that casts safely sets our walls.
- **Finish:** the head uses `bench.locks` and passed `locks.finish`: 503 saw teeth before, 10 after its mending (5 allowed), 1 after the one crevice they
  sat in was evened (`whole.eased`).
- **Head walls**, chased skin to hollow, away from the two end cuts: standard 0.81 mm or more, median 1.05; lightweight 0.64 or more, median 0.81.
- **A thin wall that the wall table did not show:** behind the collar the hoop's bore runs 4 mm into the neck; the lighter head was 0.38 mm thick there.
  The neck is raised by up to 0.4 mm (`whole.over_the_tube`); by section 1.00 / 0.77 mm at the shallower depth, not less now.
- **The hoop's thin reading** is not the tube's wall (0.80 mm): it is the metal beside the tapered openings. A tube of 0.85 did not help (0.516).
  `finished.with_bars` saws the crowded openings smaller (708 of 792; open share 40.5 to 37.4 %): narrowest bar 0.35 to 0.48 mm on the skin. The
  0.6 that was asked for is met in the standard (0.608); the lightweight, whose tube is 0.62, reads 0.582. The piece's own sheet (`NOTES.md`) should name this; it is not edited here.
- **A hidden wedge closed:** the clasp's root left 0.1 mm under the hollow's roof, and one printer (Form 4) said no. It now reaches the roof
  (`finished.with_full_root`).
- **Read before casting:** both: one clearance of 0.299 against 0.3, holes not checked against the photo. Standard: 14 masses need a feeder (none severe),
  7 thin tips, 4 patches under the engine's floor but over its fail floor. Lightweight: 13 masses need a feeder, **2 of them severe**; 8 thin tips, 3 patches.
- Not checked: the holes against the photo; the far cheek (made as a mirror of the near one; the maker's middle lies about 0.8 mm off).

The steps for another agent are in `agent/skills/sculpting.md`, "A head of locks"; what the tools lacked is in `TOOLS_WISHED.md`.

## The photos

The Metropolitan Museum of Art, "Bracelet (Kada), One of a Pair", 19th century, 15.95.33, John Stewart Kennedy Fund, 1915.
**Public Domain** (the Met's open access, CC0). Object page: https://www.metmuseum.org/art/collection/search/446732. The licence was read in the Met's own data
service (`isPublicDomain: true`, https://collectionapi.metmuseum.org/public/collection/v1/objects/446732); the page itself answers this environment with a bot check and was not opened.
Fetched 2026-12-23:

- view 1: https://images.metmuseum.org/CRDImages/is/original/15_95_33.jpg (2221 x 2141 px)
- view 2: https://images.metmuseum.org/CRDImages/is/original/15_95_33_2.jpg (3264 x 2448 px)

Steps 1 to 3 and the first two rounds used the 527 px copy in `agent/pieces/met446732/sheet.jpg`. It misled in the nose, the lobe's end and
the crown's matting; the crest lines of folds, rim and eye traced on it held on the originals.
