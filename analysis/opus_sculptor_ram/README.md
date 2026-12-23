# Ram's-head amulet, Met 547771 (1989.281.98), public domain: the form in clay

State: masses in clay, not judged yet. No ribs, no scratches, no metal.
Size recorded: H 42, W 36, D 20 mm, 65 g. Only W sets the scale; H and D depend on how the museum held the piece.

## Pictures
`clay_front.jpg`, `clay_left_profile.jpg`, `clay_right_profile.jpg`, `clay_three_quarter.jpg`: photo beside clay, same camera, 3012 px.
`clay_lines.jpg`: the photo's outline in red on the clay. `tracing.jpg`: what was traced. `clay.txt`, `horns.txt`: measurements.

## Outline miss, mm (photo to clay and back, openings included, places touched by the stand left out)
| view | median | 90 % under | worst |
|---|---|---|---|
| front | 0.15 | 0.61 | 2.77 |
| left profile | 0.12 | 0.35 | 4.36 |
| right profile | 0.08 | 0.26 | 0.87 |
| three-quarter | 0.16 | 0.45 | 4.46 |

Read with care: the left, right and three-quarter cameras were settled on the clay's own outline (`settle.py`), so their numbers flatter.
The front camera was not. The marks took no part in the settling; afterwards their sight lines still meet within 0.51 mm (worst: nostril +x).
First fit, each mark left out in turn: 0.06 to 0.53 mm, except the cobra's foot on the -x side: without it the fit from the plain start
collapses (cameras 30 to 104 degrees off, 3.60 mm). Started near the answer it holds: that mark then misses by 0.30 mm.

The worst misses are openings: a gap between horn and ear that the clay has and the photo shows filled or dark (three-quarter, left profile).

## Are the side cameras right?
- Size, in no fit: turned 25 degrees about the ear axis the clay is 42.2 high and 20.2 deep; recorded 42 and 20. The angle is free, so one of the two is a real test.
- Outlines kept out of the settling (ring, cobra with disc, muzzle, one at a time): median miss 0.16 to 0.20 mm left, 0.05 to 0.17 right;
  no part shifts by more than 0.10 mm; the cameras turn by 0.7 degrees at most. The clay was shaped to these same photos, so this is a weaker test than the size.
- Weak spot: only the disc and the ring's hole are marked in both side photos. On marks alone, leaving one out turns the right camera by up to 4.6 degrees.
  The settling moved the cameras 1.0 to 2.1 degrees from the marks-only fit.

## Not in any photo, so guessed plain
Back of the head and neck, throat and underside of the jaw, backs of the ears, inner back faces of the horns, ear root on the -x side.
The museum's wire (round the head) and pin (under it) are left out. The wire hides both temples in three photos; the pin hides the throat.

Checks, run from this folder: `checks/size.py`, `checks/leave_one_out.py`, `checks/held_out.py PHOTOS`.

## Run (photos are not in the repo: images.metmuseum.org/CRDImages/eg/original/, names in `marks.py`)
    ../../.venv/bin/python cams.py            # first fit from marks; OVERWRITES cams.json, so settle.py and horns.py must follow
    ../../.venv/bin/python settle.py PHOTOS   # cameras settled on the outlines
    ../../.venv/bin/python horns.py PHOTOS    # horns from both their edges in three photos, about 90 s
    ../../.venv/bin/python look.py PHOTOS out.jpg .15   # quick look about 45 s; .1 for the pictures, about 130 s
The committed cams.json and horns.json came from fitting, settling, horns, twice over; the first clay had to exist before settling.
