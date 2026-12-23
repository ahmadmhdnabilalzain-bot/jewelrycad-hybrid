# Met 15.95.33, one head: form first

Photos (CC0): `https://images.metmuseum.org/CRDImages/is/original/15_95_33.jpg` and `15_95_33_2.jpg` (`curl -L`).

- Stage A: `traces.py` (every main form, in the photos' pixels), `tracing.jpg` (over the photos). Some lines were redrawn in stage B after a closer look.
- Stage B: `masses.py`, heights in `form.py`; `masses.jpg` (photo, clay), `masses_lines.jpg` (with the traced lines), `masses.txt` (misses, mm).

      ../../.venv/bin/python masses.py view1.jpg view2.jpg out.jpg 300     # a look: 16 s; 420: 30 s

`cams.py` fits both cameras together, `base.py` the plain body inside both outlines; rerun them only if their inputs change.

What the code can not show:
- View 1 shows the +Z cheek, view 2 the top and the -Z cheek: the bracelet was turned over. They are two pieces of handwork, not mirrored.
- Checked with fixed marks: both photos show the same (left) head, hinge pin to the right. The fitted cameras stand on opposite sides of the
  bracelet's plane (z +167 and -40 mm). With a mark left out of the fit, its two sight lines still pass this close: ball of the pin 0.18 mm,
  nose tongue 0.14, palmette tip 0.65 (`cams.PAIRS`).
- View 1's camera leans about 21 degrees; it is not a facing view.
- The jaw's underside and the low -Z cheek are in neither photo: they are the +Z cheek mirrored, a guess.
- The skin is one height field: no undercuts.
- `masses.txt` flatters: the build moves its lines by the misses it measures, so it shows that the lines lie where they were traced, not that the volumes are right.
