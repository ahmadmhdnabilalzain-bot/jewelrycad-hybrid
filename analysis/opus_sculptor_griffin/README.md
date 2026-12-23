# Griffin head, gold: the masses in clay (step 5, before any fine work)

Photos: The Metropolitan Museum of Art, object 324171, accession 51.125.7, "Ornament in the shape of a griffin head", gold,
Gift of Alastair Bradley Martin, 1951. Open Access, public domain. https://www.metmuseum.org/art/collection/search/324171

`clay_{front,right,left,back}.jpg` (3200 px): photo and clay from the same camera. `outlines.jpg`: gold line = photo, black = clay.
Right and left are the head's own. Frame in mm: X to the beak, Y up, Z to the head's right.

## What each photo shows
- **Front**: seen: eyes and lids, brows, cere, beak ridge, both lips, open mouth, cheek folds, ear bowls, crest front, ruff tips. Not seen: ear backs, neck, underside of the chin, depth of the mouth.
- **Right**: seen: brow to ruff, lower lid with a second groove, cheek bag, ruff locks, crest in two pieces with its notch, neck dents. Not seen: bowl of the right ear (a sliver only), the left side but for the far ear.
- **Left**: seen: bowl of the left ear, brow, cheek bag and grooves, ruff locks, neck crease, tear in the rim. Not seen: right side; crest and far ear are out of focus.
- **Back**: seen: rim and its thickness (about .2 to .35 mm), tear, bar, ear backs, rear ends of the ruff, daylight through the mouth. Not seen: the inside of the front, but for faint hollows.

**Never seen, so guessed:** underside of chin and throat (only its outline and lock tips are known); depth of the ear bowls (.5 mm under the rim's edge);
how the ears join behind their rims; thickness of the inner lips (.8 mm); wall away from the rim (.55 mm at the front); how far behind the rim the bar sits;
the swell of the beak's left flank (taken from the right one at low weight); how far the lips run back just beside the beak's tip (the sight lines run almost along them);
how deep the hollow between the brows lies (.55 mm at its head, 2.2 where it runs out into the beak), how far the plate on the beak stands proud (.3 mm at its sides, nearly nothing on the ridge) and how deep its grooves go (.16 mm), how full the beak's two planes swell (.35 mm). The height of each roll and groove over the mass is set by eye.

**Taken for damage:** torn rim with a slit and an inward fold on the left, bent lower rim corner, cracks (left cheekbone, right rim), hole behind the left ear, chip on the upper lip.
The left eye is hollow where the right is domed: probably pushed in. Built: slit, bent corner, hollow eye. The inward fold is built softer than it is. Not built: cracks, hole, chip, the torn inner edge of the lower lip (built clean).

## Measured
Outline miss of the finished clay, mm (both ways, from `outlines.json`). The clay was fitted to these outlines, so this is a fit, not an independent test.

| view | median | 95 % | worst |
|---|---|---|---|
| front | .07 | .18 | .27 (tip of the beard) |
| right | .05 | .23 | .50 (foot of the rim) |
| left | .05 | .27 | 1.22 (far end of the gap between the lips) |
| back | .16 | .43 | .60 (chin) |

Where front and back photo disagree about one place (chin, tops of the ears: up to .5 mm), the front is followed: weights 3 front, 2 sides, 1 back. In one same measure that took the front's 95 % from .29 to .21 and the back's from .34 to .44.

Cameras: marks left out of the fit one at a time miss by .09 mm (median), .45 (worst); two brow marks never used in it pass within .04 mm.
The back camera is the weakest: its marks, left out one at a time, miss by .35 mm (median), 1.08 (worst). Turning it 1.8 degrees more brought its outline closer but not these marks (.35, 1.16), so it was not kept. The beak's tip, seen through the neck, stays about 1 mm off from behind: open.
**Earlier fault worth knowing:** the side cameras were once 9 (right) and 15 (left) degrees wrong against the front one, while the left-out marks missed by only .092 mm; the right fit
has .088. The marks seen in both side photos all lay near the middle plane, which leaves the turn free. The ear tips, far out and seen from both sides, cured it; the brow marks, never in either fit,
went from .85 and .42 mm to .04 and .01. A small left-out miss alone does not prove a camera. Both fits with their marks: `camera_test_case.json`.

Size: length 26.0, width 19.8, height 18.6 mm after the scale of .982 (26.6 x 20.2 x 18.9 before); the museum gives 25.4, 20.6, 19.1 (depth, width, height; 1 x .81 x .75 in). The photos give only ratios, no absolute size, so:
- No likely resting pose turns the clay's box into the record within 1 % (on chin and ruff: 26.5 x 20.3 x 18.4). Free tilts about all three axes with a free scale can, as they could for almost any three numbers.
- The right photo alone, no camera fitted, neck level: outline height over length is .723. The record needs .752, and that camera stands about 16 degrees high, which can only make the height look larger.
- Forcing the record's ratios on the cameras (`size_check.py`) turns front and back by about 22 degrees, right 9, left 7; the spare brow marks then miss by 1.29 and .80 mm instead of .04 and .01.
  A quarter of the way (head 1.5 % shorter against its height) they still allow; half way they begin to object (.16). These fits are loose (the camera distances run off), so take them as rough.
- The inches look rounded to sixteenths (3/4, 13/16, 1). If so, the clay as it is agrees with all three at a scale of .980 to .984: about 26.1 x 20.0 x 18.3 mm. That the museum rounded so is our reading, not stated.
So the depth stays, and the whole is scaled by .982, last of all (`size.py`). All other numbers here are in the photos' frame, before that scale.

Head and bar are two bodies, each closed: 748 and 36 mm3 at the final scale, together about 15.1 g in fine gold if the walls are as guessed
(the museum page's weight, if it gives one, would test this).

Eye rings in the front photo, outer width x height, mm: photo 1.41 x 1.83 (right), 1.55 x 2.10 (left); clay 1.41 x 1.80 and 1.57 x 2.06. Ring width: photo .13 to .21, clay .17. How far it stands up is read in the left photo for one eye only.

**Why the first clay looked draped:** the chain rounded its own edges. A known square ledge of .3 mm and a known edge of 120 degrees sent through each step (clay cells .1 mm):

| step | ledge spread over | steepest | edge radius |
|---|---|---|---|
| cells alone | .05 mm | 83 deg | .17 mm |
| evening after the rolls (.11) | .25 | 60 | .36 |
| cheeks, neck, jaw (.2, then .11) | .63 | 37 | .68 |
| bags (.6 more) | 1.79 | 14 | 1.39 |
| now: cheeks, bags, locks | .12 | 78 | .23 |

Now the bare mass is evened first and cheeks, bags and locks are laid last (`masses.py`): each a closed outline with a full back and a cut edge; nothing evens them afterwards but the fit to the outlines.
Brows and lids still pass through one evening of .13. The pictures themselves softened edges too, by reading slopes off a copy evened by .1 mm; now .07.

Regions 1 to 3 of the judges' list (`region1_cheek.jpg`, `region2_locks.jpg`, `region3_beak.jpg`: photo, before, after). Read along one line across each place:

| | before | after |
|---|---|---|
| right locks: height over the valleys, median; valley to valley | .48; .89 mm | .37; .84 mm |
| left locks | .57; 1.83 mm (some ran together) | .36; .89 mm |
| right cheek and bags: depth of the creases | .29 (one) | .35, and .90 at the cut between the bags |
| left cheek to bag, steepest side | 33 deg | 54 deg |
| shield's ledge, right photo, along its length | .19 at most | .22 to .52 over the middle half, running out at both ends |

Ear bowls: brightness of the floor over that of the rim (medians, same places in photo and clay) does not tell their depth. With floors .5, .25 and .1 mm deep the clay gives nearly the same ratio:
left ear from the front .88, .89, .89 (photo .96); left ear from the left .74, .73, .75 (photo .75); right ear from the front .30, .28, .28 (photo .67). Built: .25 mm, half of before, chosen by eye because the rim still reads as an edge.
The right ear's bowl is therefore dark for another reason: our light differs from the museum's there (light thrown up from the table?), or the floor is turned wrongly. Open.

Light in the pictures, the same in every view and fixed to the camera (`see.py`): a key light from above left, a broad soft one from the camera's side, a weak one from the right, a little sky; crevices darkened.

## Known weak places, for the judges
1. Brows: thick ridges that turn into the beak's root, with one wandering hollow between; their edges are softer than the gold's, and their upper rim, where they meet the crest's foot, is slightly lumpy.
2. Lids: the band runs down the outer side to a point under the eye. Under the eye itself, toward the beak, the lower lid is only a soft edge.
3. Ears: the right ear's bowl and the gap between crest and left ear render darker than the photo; see above. No photo shows the bowls' depth.
4. Cheeks: in the front view the fold beside the right corner of the mouth curls into a deep hollow where the gold has flat slanting folds. The right cheek's back is a little uneven.
5. Locks: the lowest tips run together, on the right into a small knot, where the gold has separate ones; from behind they are longer streaks than the gold's short scallops. The rim's fold is too soft.
   Beak: a dent of about .15 mm (by eye) in the front profile just above the lip; the shield's tip sits about .4 mm too high in the front view.
6. Fine work is not begun: hatching on ears and crest, tool marks.

## Run
From this folder, `P=../../.venv/bin/python`, `W` any empty folder; each step takes under a minute:

    $P masks.py photos $W; $P head.py $W; $P compose.py $W .1; $P size.py $W; $P sheets.py $W photos      # head.npz, bar.npz; clay.npz = both, for the pictures; head.ply, bar.ply at the final scale
    $P cams.py          # only when marks.py changes: fits the cameras anew into cams.json
    $P side.py $W photos out.jpg F:1450,1750,2800,2250:1      # one place enlarged, photo over clay

Traced lines and the heights of the rolls are in `lines.py`, ears in `ears.py`, crest in `crest.py`, lips in `mouth.py` (planes between met corners where the light breaks in a line, `planes.py`), cheeks, bags, locks and the beak's shield in `masses.py`, beak, brows and lids in `beak.py` (one height seen from the front).
