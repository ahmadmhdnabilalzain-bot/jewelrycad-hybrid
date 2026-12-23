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
- The jaw's underside and the low -Z cheek are in neither photo: they are the +Z cheek mirrored, a guess. On the sheet: "not visible in the photos, mirrored".
- The skin is one height field: no undercuts. The piece needs them in three places, each to be a second body joined to the head before stage D:
  under the front tip of each brow lobe where it wraps towards the crown (a lofted leaf tip); inside the crown curls and the lobe's rolled tail
  (a tapering tube along the stroke in `form.STROKES`); under the hood over the front bead (a short lofted band).
- `form.py`: curls, lobe tails and rims are STROKES that start inside the form they grow from; only the eyes, the front bead and the palmette's boss are BALLS.
- `masses.txt` flatters: it says per line whether the build moved it by its own miss. It shows that lines lie where they were traced, not that volumes are right.
- There is no measure of volume. The outlines in both views are measured (`O` lines) and are the only check on it. Shading direction was not used:
  the photos show polished gold, whose light and dark are reflections of the room, so they do not give the skin's slope. The eye decides.
