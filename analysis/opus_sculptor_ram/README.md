# Ram's-head amulet, Met 547771 (1989.281.98), public domain: the form in clay

State: form stands, fine detail laid anew as height maps (`detail.py`), solid and hollow finished and checked (`metal.py`); both pass the casting check on their sprues (`metal.fed`); both signed off by the engine through `agent/pieces/met547771/build.py`; the judges' round on brow, eyes, cobra, ribs and ears is in, and two more rounds; waits for the judges.
Sheets, photo beside clay in all four views and before/after: `analysis/night/ram/`.
Size recorded: H 42, W 36, D 20 mm, 65 g. Clay across the ears: 36.05. Only W sets the scale; H and D depend on how the museum held the piece.

## Pictures
`clay_front.jpg`, `clay_left_profile.jpg`, `clay_right_profile.jpg`, `clay_three_quarter.jpg`: photo beside clay, same camera, 3012 px.
`clay_lines.jpg`: the photo's outline in red on the clay. `tracing.jpg`: what was traced in the first round.

## Outline miss, mm (photo to clay and back, openings included, places touched by the stand and one named shadow left out)
| view | median | 90 % under | worst |
|---|---|---|---|
| front | 0.08 | 0.34 | 2.67 |
| left profile | 0.05 | 0.14 | 0.84 |
| right profile | 0.08 | 0.26 | 0.55 |
| three-quarter | 0.10 | 0.29 | 3.46 |

Before this round (0f8ef7fc): .08/.33/2.68, .05/.14/.84, .09/.26/.55, .10/.28/3.46. The 3.46 is a pinhole between horn and ear that the photo shows too, but the traced outline does not.

The cameras now come from 32 marks alone; no outline took part. (Before, they were settled on the clay's own outline, which made the
right profile look better, 0.08, than it was.) The clay itself was shaped to these photos, so the table shows fit, not proof.
The worst misses are at the small openings between horn, ear and head.
Not proven: the lower edge of the +x horn's upper arm beside the front opening. The photo's outline there follows a dark shadow, not the gold, so
that stretch is left out by name (`SHADOW` in `traces.py`). Without the mask `checks/judge_lines.txt` would read 1.09 mm there instead of 0.32;
the clay did not get better at that place, it is only no longer judged.
`before_after.jpg`: photo, the round before, this round, for the forms changed.

## Are the cameras right? (`checks/marks.txt`)
- Leaving one mark out turns every camera by 1.0 degree or less for 29 of the 32. The other three: ear tip on the -x side turns the right camera 3.4,
  horn tip on the +x side 1.4, ear tip on the +x side 1.5 (left camera). They are the only marks far out to the side.
- Eight marks kept out together (nostril, muzzle, tear duct, both ear joins, hole, neck, hairline): they still meet within 0.03 to 0.24 mm,
  but the right camera turns 1.9 degrees and the three-quarter 1.5 (`checks/kept_out.txt`). Ear and horn tips were not in that group.
- Three cobra grooves kept out of the fit: sight lines meet within 0.04, 0.09, 0.14 mm.
- Outlines, now unused, would turn the left camera 0.7 degrees and the right one 0.6 to 2.8 (`checks/held_out.txt`). The right camera is the weak one.
- Size: turned 25 degrees about the ear axis the clay is 42.1 high, 21.1 deep; recorded 42 and 20 (good to about 0.8 mm if taken in inches). First round: 42.2 and 20.2. So depth is now 1.1 mm over.
- Volume 4.31 cm3; with 65 g recorded that is 15.1 g/cm3, what gold with a good share of silver would weigh. The alloy is not recorded here,
  so the weight neither proves nor disproves the form.
- The cameras are fixed from here on; `cams.json` is not to be refitted.

## Does the chain melt edges? (`checks/edges.txt`)
A .3 mm edge came out at .40, a sharp one at .29: the last smoothing before the mesh. It is now .07 mm instead of .14: .34 and .18. Most of the softness
was in the forms themselves (rings through few points, bell-shaped hollows), so edges are now laid as edges (`Clay.fall`).

## Not in any photo, so guessed plain
Back of the head and neck, throat and underside of the jaw, backs of the ears, inner back faces of the horns,
how deep the ears are hollowed; how the horns run on inside the skull and behind the ears (`roots.py`: one even curve
through the traced border and edges); the solder between ears and horns (`Clay.weld`: a rolling ball), whose outline is seen in front and three-quarter only;
the join of ear, horn and head behind the mount wire (both sides): the full temple on the +x side and the walls behind the ears were chosen
so that only the openings seen in the photos stay.
The museum's wire (round the head) and pin (under it) are left out. The wire hides both temples in three photos; the pin hides the throat.

## Run (photos are not in the repo: images.metmuseum.org/CRDImages/eg/original/, names in `marks.py`)
    ../../.venv/bin/python cams.py            # cameras from marks, starting near the saved cams.json, which it OVERWRITES
    ../../.venv/bin/python horns.py PHOTOS    # horns from both their edges in three photos, about 100 s; run after cams.py
    ../../.venv/bin/python roots.py PHOTOS    # first part of each horn, after horns.py
    ../../.venv/bin/python arms.py            # lower arms: section, ridge and inner edge fitted together in up to three photos, writes arms.json, 20 s
    ../../.venv/bin/python look.py PHOTOS out.jpg .15   # quick look about 40 s; .1 for the pictures, about 75 s
    PYTHONPATH=. ../../.venv/bin/python -c "import form, numpy; numpy.save('FORM.npy', form.build(.1).f)"      # the form's field, 3 min
    PYTHONPATH=. ../../.venv/bin/python detail.py FORM.npy DETAIL.npy            # ribs, rungs, hair on a .045 grid, 2 min, 11 GB of memory
    PYTHONPATH=../../engine:. ../../.venv/bin/python -P metal.py OUT FORM.npy DETAIL.npy      # solid and hollow STL, casting checks, 20 min, 11 GB, bare and on their sprues
    PYTHONPATH=../../engine:. ../../.venv/bin/python checks/inside.py OUT ../night/ram      # hollow_inside.jpg, feeding.jpg
    ../../.venv/bin/python checks/judge_lines.py PHOTOS  # the judge's lines, photo against clay; also checks/size.py, checks/held_out.py PHOTOS

Open: 156,447 saw teeth reported for the hollow made WITHOUT a detail field: not reproduced. Four forms tried (75460ae2, 2b937e8c, ba0fcc9c, one of this round): 0, 0, 0 and 3 teeth, inside the limit. Cause unknown.
