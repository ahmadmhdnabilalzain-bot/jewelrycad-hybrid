# Griffin head, gold: the forms in clay (regions 1 to 7 of the judges' list, before any fine work)

Photos: The Metropolitan Museum of Art, object 324171, accession 51.125.7, "Ornament in the shape of a griffin head", gold,
Gift of Alastair Bradley Martin, 1951. Open Access, public domain. https://www.metmuseum.org/art/collection/search/324171

`clay_{front,right,left,back}.jpg` (3200 px): photo and the metal that is cast (18k standard, with hand work) from the same camera. `outlines.jpg`: gold line = photo, black = clay.
Right and left are the head's own. Frame in mm: X to the beak, Y up, Z to the head's right.

## What each photo shows
- **Front**: seen: eyes and lids, brows, cere, beak ridge, both lips, open mouth, cheek folds, ear bowls, crest front, ruff tips. Not seen: ear backs, neck, underside of the chin, depth of the mouth.
- **Right**: seen: brow to ruff, lower lid with a second groove, cheek bag, ruff locks, crest in two pieces with its notch, neck dents. Not seen: bowl of the right ear (a sliver only), the left side but for the far ear.
- **Left**: seen: bowl of the left ear, brow, cheek bag and grooves, ruff locks, neck crease, tear in the rim. Not seen: right side; crest and far ear are out of focus.
- **Back**: seen: rim and its thickness (about .2 to .35 mm), tear, bar, ear backs, rear ends of the ruff, daylight through the mouth. Not seen: the inside of the front, but for faint hollows.

**Never seen, so guessed:** underside of chin and throat (only its outline and lock tips are known); depth of the ear bowls (.5 mm under the rim's edge);
how the ears join behind their rims; thickness of the inner lips (.8 mm); wall away from the rim (.55 mm at the front); how far behind the rim the bar sits;
the swell of the beak's left flank (taken from the right one at low weight); how far the lips run back just beside the beak's tip (the sight lines run almost along them);
how deep the valley between the brows lies above the fan (its foot, the fan's body, is measured: six pit ends met from two photos). The height of each roll and groove over the mass is set by eye.

**Taken for damage:** torn rim with a slit and an inward fold on the left, bent lower rim corner, cracks (left cheekbone, right rim), hole behind the left ear, chip on the upper lip.
The left eye is hollow where the right is domed: probably pushed in. Built: slit, bent corner, hollow eye. The inward fold is built softer than it is. Not built: cracks, hole, chip, the torn inner edge of the lower lip (built clean).

## Measured
Outline miss, mm (both ways); the column "metal" is the 18k casting with all hand work, the others are clay (`outlines.json`). The clay was fitted to these outlines, so this is a fit, not an independent test.

| view | median | 95 % | worst | metal, 95 % (worst) | judged state (`ae8d3e5`), 95 % | older clay (`eba9245`), 95 % |
|---|---|---|---|---|---|---|
| front | .09 | .25 | .36 (under the lower lip, picture left) | .24 (.37) | .24 | .18 |
| right | .07 | .21 | .46 | .24 (.51) | .21 | .23 |
| left | .07 | .29 | 1.14 (far end of the gap between the lips) | .32 (1.09) | .29 | .27 |
| back | .17 | .50 | .73 (chin) | .47 (.70) | .46 | .43 |

Where front and back photo disagree about one place (chin, tops of the ears: up to .5 mm), the front is followed: weights 3 front, 2 sides, 1 back. In one same measure that took the front's 95 % from .29 to .21 and the back's from .34 to .44.

Ruff, how deep its outline is scalloped (`scallop.py`, each feather's crest over the valleys beside it, median, mm; one measure for photo and clay):

| | gold | `ae8d3e5` | clay | metal | deepest: gold / clay |
|---|---|---|---|---|---|
| front, picture left | .30 | .15 | .24 | .29 | .65 / .40 |
| front, picture right | .42 | .23 | .32 | .32 | .45 / .48 |
| back, picture left | .30 | .17 | .21 | .20 | .65 / .70 |
| back, picture right | .42 | .08 | .17 | .32 | .73 / .74 |

Cameras: marks left out of the fit one at a time miss by .09 mm (median), .45 (worst); two brow marks never used in it pass within .04 mm.
The back camera is the weakest: its marks, left out one at a time, miss by .35 mm (median), 1.08 (worst). Turning it 1.8 degrees more brought its outline closer but not these marks (.35, 1.16), so it was not kept. The beak's tip, seen through the neck, stays about 1 mm off from behind: open.
**Earlier fault worth knowing:** the side cameras were once 9 (right) and 15 (left) degrees wrong against the front one, while the left-out marks missed by only .092 mm; the right fit
has .088. The marks seen in both side photos all lay near the middle plane, which leaves the turn free. The ear tips, far out and seen from both sides, cured it; the brow marks, never in either fit,
went from .85 and .42 mm to .04 and .01. A small left-out miss alone does not prove a camera. Both fits with their marks: `camera_test_case.json`.

Size: length 26.0, width 19.8, height 18.5 mm after the scale of .982 (26.6 x 20.2 x 18.9 before); the museum gives 25.4, 20.6, 19.1 (depth, width, height; 1 x .81 x .75 in). The photos give only ratios, no absolute size, so:
- No likely resting pose turns the clay's box into the record within 1 % (on chin and ruff: 26.5 x 20.3 x 18.4). Free tilts about all three axes with a free scale can, as they could for almost any three numbers.
- The right photo alone, no camera fitted, neck level: outline height over length is .723. The record needs .752, and that camera stands about 16 degrees high, which can only make the height look larger.
- Forcing the record's ratios on the cameras (`size_check.py`) turns front and back by about 22 degrees, right 9, left 7; the spare brow marks then miss by 1.29 and .80 mm instead of .04 and .01.
  A quarter of the way (head 1.5 % shorter against its height) they still allow; half way they begin to object (.16). These fits are loose (the camera distances run off), so take them as rough.
- The inches look rounded to sixteenths (3/4, 13/16, 1). If so, the clay as it is agrees with all three at a scale of .980 to .984: about 26.1 x 20.0 x 18.3 mm. That the museum rounded so is our reading, not stated.
So the depth stays, and the whole is scaled by .982, last of all (`size.py`). All other numbers here are in the photos' frame, before that scale.

Head and bar are two bodies, each closed: 705 and 37 mm3 at the final scale, together about 14.3 g in fine gold; wall .30 / .56 / 1.30 mm (5, 50, 95 %), at the neck .24 / .34 / .54 if the walls are as guessed
(the museum page's weight, if it gives one, would test this).

Eyes: each a thin ring round one plain cup, no button inside (the gold's left cup is dished, its right one a little domed; ours are both dished). How far a ring stands up is read in the left photo for one eye only.
Brows, valley, fan and beak are now ONE height field x(y, z) seen from the front (`panel.py`): two faces down to one valley line, the fan's body on the line the side photo gives, the higher of the two stands and so makes the break; then nine pits gouged into it, narrow at the top and oval at the end.
The fan's lower edge is one clean step of about .2 mm, laid after the field (`forms.STEP`): inside the field its soft border ate it.
No photo looks into the valley from the side; its depth is by eye after the judge's word (half an eye ring deeper).

**The head is now built another way** (`sculpt.py`; the section below tells the older one, kept because its measures still teach). One calm ground, every form
measured from it once, nothing evened afterwards but an edge radius of .04 mm. Which form is made how: `agent/skills/animal_heads.md`, "A head sculpted after sharp photos".
Pictures, photo beside ours and photo / before / after: `analysis/night/griffin/`.

**The surface is cut, not modelled** (judge 4 on `78b577e7`: right forms, but like wax that got warm; photo, before, after: `../night/griffin/cut_before_after.jpg`).
Forms kept; order of the work, each on the .044 mm cells of the finished metal: `arris.py` brings planes to an edge (moves of .1 mm at most, never on rims, rings, ruff, nor on the hollow's inside);
`detail.py` then hammers (overlapping flats), cuts hair and facets stroke by stroke as traced off the photos, lays the eye rings as flat bands and the cheek creases as wires, sunk into the skin, and works the neck's end (`torn`: uneven bevels, the photo's tears).
`cast.py` fills knife valleys BEFORE the cutting and once more after it away from every stroke; filling after the cutting had softened the rings. `PINCH` fills one short sharp valley floor behind the left ruff.
`hold` keeps the hollow .50 mm (18k) or .60 mm (22k) from the cut outside, at the openings excepted; it moved nothing in these four, a guard only.
Least skin over the hollow, sheet to sheet at the three thinnest places of a map of the whole: 18k .68, 18k light .58, 22k .78, 22k light .68 mm (neck end and lips left out: they have their own rules).
**Eye rings** (front photo): the gold's are .07 to .31 mm wide. **The castings of `8ac9de12` have no such rings: the bands were taken out of `detail.py` when the head was sculpted anew (`f8380558`) and this page went on naming them; a broad slope stood in their place, and a judge saw it.** They are back (`detail.hoops`): .26 mm (right) and .28 mm (left) wide .06 mm under the top, in the middle of 48 places each, thinnest .24 (`ringw.py`), laid last on a flatter cup.
**Ears**: each chevron and rim facet traced on its own, with its own width and depth. In the casting a ball of .40 mm reaches every part of both, but for the last .2 mm of a crisp rim.
The left cheek's lobe is one form now: its rear edge had stood .34 mm outside the front photo's outline and read as a second lobe.

**The older way (up to `eba9245`): why the first clay looked draped:** the chain rounded its own edges. A known square ledge of .3 mm and a known edge of 120 degrees sent through each step (clay cells .1 mm):

| step | ledge spread over | steepest | edge radius |
|---|---|---|---|
| cells alone | .05 mm | 83 deg | .17 mm |
| evening after the rolls (.11) | .25 | 60 | .36 |
| cheeks, neck, jaw (.2, then .11) | .63 | 37 | .68 |
| bags (.6 more) | 1.79 | 14 | 1.39 |
| now: cheeks, bags, locks | .12 | 78 | .23 |

Then the bare mass was evened first and cheeks, bags and locks are laid last (`masses.py`): each a closed outline with a full back and a cut edge; nothing evens them afterwards but the fit to the outlines.
Brows and lids still passed through one evening of .13. The pictures themselves softened edges too, by reading slopes off a copy evened by .1 mm; now .07.

Regions 1 to 3 of the judges' list, older way (`region1_cheek.jpg`, `region2_locks.jpg`, `region3_beak.jpg`: photo, before, after). Read along one line across each place:

| | before | after |
|---|---|---|
| right locks: height over the valleys, median; valley to valley | .48; .89 mm | .37; .84 mm |
| left locks | .57; 1.83 mm (some ran together) | .36; .89 mm |
| right cheek and bags: depth of the creases | .29 (one) | .35, and .90 at the cut between the bags |
| left cheek to bag, steepest side | 33 deg | 54 deg |
| shield's ledge, right photo, along its length | .19 at most | .22 to .52 over the middle half, running out at both ends |

Ear bowls: brightness of the floor over that of the rim (medians, same places in photo and clay) does not tell their depth. With floors .5, .25 and .1 mm deep the clay gives nearly the same ratio:
left ear from the front .88, .89, .89 (photo .96); left ear from the left .74, .73, .75 (photo .75); right ear from the front .30, .28, .28 (photo .67). Built then: .25 mm, chosen by eye because the rim still reads as an edge.
The right ear's bowl is therefore dark for another reason: our light differs from the museum's there (light thrown up from the table?), or the floor is turned wrongly. Open.

Light in the pictures, the same in every view and fixed to the camera (`see.py`): a key light from above left, a broad soft one from the camera's side, a weak one from the right, a little sky; crevices darkened.

## Known weak places, for the judges
1. The back outline misses by .50 mm (95 %; .46 before the ruff stood out): front and back photo disagree there (above), and the front is followed.
2. Ears: the bowls render darker than the photo in the front view (the light, see above).
3. The pits of the fan are cleaner and more even than the gold's, and from the left they look shallower.
4. The beak's flats still wave a little under the fan's rim (.05 to .1 mm).
5. Between the brows a very faint light line still runs down the valley.
6. In the front view the tips under the chin show on the picture's right half only; the gold shows them on both.
7. The ruff's outline is scalloped as below: on the back's right side still flatter than the gold.
8. Under the chin all is set by eye; only the tips' ends are seen in any photo. Two clefts end there because no photo follows them.
9. Hand work is read off the photos where they show it; the crest's left side is out of focus there, so its hair is the least sure. The gold's strokes are more broken and uneven than ours.

## Run
From this folder, `P=../../.venv/bin/python`, `W` any empty folder, `h` the cell (.1 to try, .07 for the finished one):

    $P masks.py photos $W; $P head.py $W; $P ground.py $W .07       # outlines, bare mass, calm ground
    $P sculpt.py $W ease         # once, and again when a form that carries an outline has changed (3 min at .07)
    $P sculpt.py $W closed       # head.npz, bar.npz; clay.npz = both, for the pictures (3 min at .07, under 1 at .1)
    $P detail.py $W              # hand work: marks.npz (strokes, blows), detail.npz (the clay with them, to look at)
    $P size.py $W; $P sheets.py $W photos      # head.ply, bar.ply at the final scale; clay_*.jpg, outlines.*
    $P seen.py $W/clay.npz out.jpg F:1450,980,2700,2150:.8      # one place enlarged, photo beside clay
    $P cams.py                   # only when marks.py changes: fits the cameras anew into cams.json
    $P ringw.py $W               # how wide the eye rings are, how high over cup and socket
    $P hang.py file.stl out.png  # how a casting hangs on a cord round its bar, and a drawing of the threading

**The two delivered 18k castings from a fresh checkout of `8ac9de12`; later commits hold clay tries of the ruffs and the bar and make other files** (`uv sync --locked` first; run nothing heavy beside `sign`; minutes and most memory as measured on 4 cores, 15 GB):

    cd analysis/opus_sculptor_griffin; P=../../.venv/bin/python; W=/tmp/griffin; O=$W/out; mkdir -p $O
    $P masks.py photos $W; $P head.py $W; $P ground.py $W .07; $P sculpt.py $W ease; $P sculpt.py $W closed; $P detail.py $W      # 12 min, 8.3 GB, once for both
    $P metal.py $W 18k       .80 .60 .50 15.5; $P cast.py skin $W 18k       18k $O      # 3 min, 8.0 GB; then 7 min, 5.2 GB
    $P metal.py $W 18k_light .70 .60 .50 15.5; $P cast.py skin $W 18k_light 18k $O      # the same again
    sha256sum $O/*.stl
    for n in 18k 18k_light; do $P cast.py sign $W $n 18k $O; done      # 12 min, 9.0 GB each

    f99d44d6eb2d5d26d01623f6c5f9ff7aae7e702dcc3dd430a8ef6914512c603e  18k.stl
    5482e3d450a6b3abb604956206c67499cc6b6c2d5e0721100b7cf759a4809bfb  18k_light.stl
Made twice from zero, each time in a new checkout (`bac406f4`, `ca8b3749`), the same to the last bit; signed in the first of them. `sign` writes its own folder beside each.

22k, not made from this form and not signed: `metal.py $W 22k .90 .75 .68 17.8`, `metal.py $W 22k_light .80 .75 .68 17.8`, then `cast.py skin` and `sign` with 22k.

    $P way_out.py $W/cast_18k.npz       # the widest ball that passes the neck
    $P sheets.py $W photos metal_18k    # the four sheets from the metal itself
    $P section.py $W $O/18k.stl out.png  # do the cut edges survive into the file

Cut edges, sculpt against the 18k file (`../night/griffin/section_18k.png`): a crest hair .113 mm high, .104 in the file, its edge turns 53 and 49 degrees within .1 mm; a brow ridge .287 and .261 mm, 28 and 31 degrees; the two lines lie .018 and .031 mm apart at most.

`ease.npz` and `parts_*.npz` know the code they were made from; after a change `sculpt.py $W closed` asks for `ease` again. Files: `forms.py` every form with its traced lines and heights, `drawn.py` relief between lines, `bodies.py` locks,
`panel.py` brows, valley, fan and beak, `carve.py` ear bowls, `tent.py` (crest) and `ears.py` the solids, `compose.py` joining and outlines, `ground.py` the ground. `beak.py`, `masses.py`, `lines.py`, `relief.py`: the older way; `sculpt.py` still uses parts of the first three.
