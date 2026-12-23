# Griffin head, gold: the masses in clay (step 5, before any detail)

Photos: The Metropolitan Museum of Art, object 324171, accession 51.125.7, "Ornament in the shape of a griffin head", gold,
Gift of Alastair Bradley Martin, 1951. Open Access, public domain. https://www.metmuseum.org/art/collection/search/324171

`clay_{front,right,left,back}.jpg` (3200 px): photo and clay from the same camera. `outlines.jpg`: gold line = photo, black = clay.
Right and left are the head's own. Frame in mm: X to the beak, Y up, Z to the head's right.

## What each photo shows
- **Front**: seen: eyes and lids, brows, cere, beak ridge, both lips, open mouth, cheek folds, ear bowls, crest front, ruff tips. Not seen: ear backs, neck, underside of the chin, depth of the mouth.
- **Right**: seen: brow to ruff, lower lid with a second groove, cheek bag, ruff locks, crest in two pieces with its notch, neck dents. Not seen: bowl of the right ear (a sliver only), the left side but for the far ear.
- **Left**: seen: bowl of the left ear, brow, cheek bag and grooves, ruff locks, neck crease, tear in the rim. Not seen: right side; crest and far ear are out of focus.
- **Back**: seen: rim and its thickness (about .2 to .35 mm), tear, bar, ear backs, rear ends of the ruff, daylight through the mouth. Not seen: the inside of the front, but for faint hollows.

**Never seen, so guessed:** underside of chin and throat (only its outline and lock tips are known); depth of the ear bowls (.42 mm);
how the ears join behind their rims; thickness of the inner lips (.8 mm); wall away from the rim (.55 mm at the front); how far behind the rim the bar sits;
the swell of the beak's left flank (taken from the right one at low weight). The height of each roll and groove over the mass is set by eye.

**Taken for damage:** torn rim with a slit and an inward fold on the left, bent lower rim corner, cracks (left cheekbone, right rim), hole behind the left ear, chip on the upper lip.
The left eye is hollow where the right is domed: probably pushed in. Built: slit, bent corner, hollow eye. Not built yet: cracks, hole, chip, most of the inward fold.

## Measured
Outline miss of the finished clay, mm (both ways, from `outlines.json`). The clay was fitted to these outlines, so this is a fit, not an independent test.

| view | median | 95 % | worst |
|---|---|---|---|
| front | .12 | .35 | .49 |
| right | .07 | .24 | .55 (notch of the crest) |
| left | .08 | .37 | 1.40 (the gap between the lips runs less deep than in the photo) |
| back | .12 | .41 | .55 |

Cameras: marks left out of the fit one at a time miss by .09 mm (median), .45 (worst); two brow marks never used in it pass within .04 mm.
The back camera was then turned 1.8 degrees more, using the beak tip seen through the neck: the clay behind the brows moved with it (38 % of that skin by more than .1 mm, mostly under .3).
**Earlier fault worth knowing:** the side cameras were once 9 (right) and 15 (left) degrees wrong against the front one, while the left-out marks missed by only .092 mm; the right fit
has .088. The marks seen in both side photos all lay near the middle plane, which leaves the turn free. The ear tips, far out and seen from both sides, cured it; the brow marks, never in either fit,
went from .85 and .42 mm to .04 and .01. A small left-out miss alone does not prove a camera. Both fits with their marks: `camera_test_case.json`.

Size: length 26.6, width 20.4, height 18.7 mm; the museum gives 25.4, 20.6, 19.1 (depth, width, height; 1 x .81 x .75 in). The photos give only ratios, no absolute size, so:
- No likely resting pose turns the clay's box into the record within 1 % (on chin and ruff: 26.5 x 20.3 x 18.4). Free tilts about all three axes with a free scale can, as they could for almost any three numbers.
- The right photo alone, no camera fitted, neck level: outline height over length is .723. The record needs .752, and that camera stands about 16 degrees high, which can only make the height look larger.
- Forcing the record's ratios on the cameras (`size_check.py`) turns front and back by about 22 degrees, right 9, left 7; the spare brow marks then miss by 1.29 and .80 mm instead of .04 and .01.
  A quarter of the way (head 1.5 % shorter against its height) they still allow; half way they begin to object (.16). These fits are loose (the camera distances run off), so take them as rough.
- The inches look rounded to sixteenths (3/4, 13/16, 1). If so, the clay as it is agrees with all three at a scale of .980 to .984: about 26.1 x 20.0 x 18.3 mm. That the museum rounded so is our reading, not stated.
So the depth stays, and a scale of .982 for the whole is proposed; not applied yet.

Head and bar are two bodies, each closed: 873 and 29 mm3, together about 17.4 g (16.5 at that scale) in fine gold if the walls are as guessed
(the museum page's weight, if it gives one, would test this).

## Known weak places, for the judges
1. Mouth: corners fall away too steeply and too dark; the lower lip is thinner than the photo's rounded band; the upper lip ends in a small knob at the beak's tip.
2. Ears (rebuilt as faces with firm edges): the right ear's lower rim should be a broad sloping face and is only a soft one; its rear end is a corner where the photo is round; small nicks at the left ear's tip; bowl depth (.42 mm) is a guess.
3. Ruff: locks are too even, like fingers; the photo's are flatter, longer and overlap. The top two on the left are weak.
4. Left cheek: the lower bag is flatter than the photo. Crest (rebuilt as planes): front and web still too machine-straight; a strip of bare forehead is left above the brows.
5. Beak: a shallow pit remains beside the ridge, on the right, over the lip.

## Run
From this folder, `P=../../.venv/bin/python`, `W` any empty folder; each step takes under a minute:

    $P masks.py photos $W; $P head.py $W; $P compose.py $W .1; $P size.py $W; $P sheets.py $W photos      # head.npz, bar.npz; clay.npz = both, for the pictures
    $P cams.py          # only when marks.py changes: fits the cameras anew into cams.json
    $P side.py $W photos out.jpg F:1450,1750,2800,2250:1      # one place enlarged, photo over clay

Traced lines and the heights of the rolls are in `lines.py`, ears in `ears.py`, crest in `crest.py`, lips in `mouth.py` (all as planes between met corners, `planes.py`).
