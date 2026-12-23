# Ram's-head amulet, Met 547771 (1989.281.98), public domain: the form in clay

State: masses in clay, second round after the judge's "mend first". Not judged again yet. No ribs, no scratches, no metal.
Size recorded: H 42, W 36, D 20 mm, 65 g. Clay across the ears: 36.2. Only W sets the scale; H and D depend on how the museum held the piece.

## Pictures
`clay_front.jpg`, `clay_left_profile.jpg`, `clay_right_profile.jpg`, `clay_three_quarter.jpg`: photo beside clay, same camera, 3012 px.
`clay_lines.jpg`: the photo's outline in red on the clay. `tracing.jpg`: what was traced in the first round.

## Outline miss, mm (photo to clay and back, openings included, places touched by the stand left out)
| view | median | 90 % under | worst |
|---|---|---|---|
| front | 0.13 | 0.45 | 2.69 |
| left profile | 0.12 | 0.31 | 3.86 |
| right profile | 0.17 | 0.48 | 0.86 |
| three-quarter | 0.15 | 0.48 | 4.38 |

The cameras now come from 32 marks alone; no outline took part. (Before, they were settled on the clay's own outline, which made the
right profile look better, 0.08, than it was.) The clay itself was shaped to these photos, so the table shows fit, not proof.
The worst misses are openings between horn and ear that the clay has and the photo shows filled or dark.

## Are the cameras right? (`checks/marks.txt`)
- Leaving one mark out turns every camera by 1.0 degree or less for 29 of the 32. The other three: ear tip on the -x side turns the right camera 3.4,
  horn tip on the +x side 1.4, ear tip on the +x side 1.5 (left camera). They are the only marks far out to the side.
- Three cobra grooves kept out of the fit: sight lines meet within 0.04, 0.09, 0.14 mm.
- Outlines, now unused, would turn the left camera 0.7 degrees and the right one 0.6 to 2.8 (`checks/held_out.txt`). The right camera is the weak one.
- Size: turned 25 degrees about the ear axis the clay is 42.2 high, 21.2 deep; recorded 42 and 20. First round: 42.2 and 20.2. So depth is now 1.2 mm over.
- Volume 4.23 cm3, 72 to 80 g if solid; recorded 65 g. The clay is heavier than the gold, or the gold is hollow somewhere. Not explained.

## Not in any photo, so guessed plain
Back of the head and neck, throat and underside of the jaw, backs of the ears, inner back faces of the horns,
the join of ear, horn and head behind the mount wire (both sides).
The museum's wire (round the head) and pin (under it) are left out. The wire hides both temples in three photos; the pin hides the throat.

## Run (photos are not in the repo: images.metmuseum.org/CRDImages/eg/original/, names in `marks.py`)
    ../../.venv/bin/python cams.py            # cameras from marks, starting near the saved cams.json, which it OVERWRITES
    ../../.venv/bin/python horns.py PHOTOS    # horns from both their edges in three photos, about 100 s; run after cams.py
    ../../.venv/bin/python look.py PHOTOS out.jpg .15   # quick look about 40 s; .1 for the pictures, about 75 s
    ../../.venv/bin/python checks/judge_lines.py PHOTOS  # the judge's lines, photo against clay; also checks/size.py, checks/held_out.py PHOTOS
