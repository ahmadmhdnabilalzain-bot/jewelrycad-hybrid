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
First fit, each mark left out in turn: 0.06 to 0.53 mm, except the cobra's foot on the -x side, 3.60 (two nearly parallel sight lines).
The worst misses are openings: a gap between horn and ear that the clay has and the photo shows filled or dark (three-quarter, left profile).

## Not in any photo, so guessed plain
Back of the head and neck, throat and underside of the jaw, backs of the ears, inner back faces of the horns, ear root on the -x side.
The museum's wire (round the head) and pin (under it) are left out. The wire hides both temples in three photos; the pin hides the throat.

## Run (photos are not in the repo: images.metmuseum.org/CRDImages/eg/original/, names in `marks.py`)
    ../../.venv/bin/python cams.py            # first fit from marks; OVERWRITES cams.json, so settle.py and horns.py must follow
    ../../.venv/bin/python settle.py PHOTOS   # cameras settled on the outlines
    ../../.venv/bin/python horns.py PHOTOS    # horns from both their edges in three photos, about 90 s
    ../../.venv/bin/python look.py PHOTOS out.jpg .15   # quick look about 45 s; .1 for the pictures, about 130 s
The committed cams.json and horns.json came from fitting, settling, horns, twice over; the first clay had to exist before settling.
