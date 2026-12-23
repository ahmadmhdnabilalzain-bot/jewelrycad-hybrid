# Met 15.95.33, one head: form first

**Unfinished, photo refused.** The photos are too soft and too full of reflections to judge the form on. In the originals the head is only about
583 x 404 px (view 1, 2221 x 2141) and 817 x 539 px (view 2, 3264 x 2448). Do not mend further against them. The two judges' last list (nostril in view 1, rear of the
near horn's rim and its curl, lip slit, hair fan, lid) is NOT done. The method carries over: trace, masses in clay, one mend at a time, both views.

Photos (CC0): `https://images.metmuseum.org/CRDImages/is/original/15_95_33.jpg` and `15_95_33_2.jpg` (`curl -L`).

- Stage A: `traces.py` (every main form, in the photos' pixels), `tracing.jpg` (over the photos). Some lines were redrawn in stage B after a closer look.
- Stage B: `sculpt.py` with `mends.py`; `masses.jpg` (photo, clay), `masses_lines.jpg` (with the traced lines), `masses.txt` (misses, mm).

      ../../.venv/bin/python sculpt.py view1.jpg view2.jpg out.jpg          # the whole head: 75 s
      ../../.venv/bin/python sculpt.py view1.jpg view2.jpg out.png eye      # mends up to `eye`, only the eye, enlarged beside the photo: 60 s

  The plain skin (`masses.py`, heights in `form.py`) is a height field on learned lines, now frozen in `lines.npz`. `sculpt.py` turns it into a
  solid, and each function in `mends.py` adds or cuts bodies of its own. Run alone, `masses.py` shows the head WITHOUT eyes, nostrils, horn ends,
  palmette bead, curls and mouth. `<out>_lines.npz` from `masses.py` replaces `lines.npz` only after a change to `traces.py`.

`cams.py` fits both cameras together, `base.py` the plain body inside both outlines; rerun them only if their inputs change.

What the code can not show:
- View 1 shows the +Z cheek, view 2 the top and the -Z cheek: the bracelet was turned over. They are two pieces of handwork, not mirrored.
- Checked with fixed marks: both photos show the same (left) head, hinge pin to the right. The fitted cameras stand on opposite sides of the
  bracelet's plane (z +167 and -40 mm). With a mark left out of the fit, its two sight lines still pass this close: ball of the pin 0.18 mm,
  nose tongue 0.14, palmette tip 0.65 (`cams.PAIRS`).
- View 1's camera leans about 21 degrees; it is not a facing view.
- The jaw's underside and the low -Z cheek are in neither photo: they are the +Z cheek mirrored, a guess. On the sheet: "not visible in the photos, mirrored".
- Undercuts are possible in `mends.py`, not in `form.py`. `s.at` gives places on the plain body, `s.seen` places on the solid as it is at that moment:
  a cut on something added earlier needs `seen`, or it runs beside it.
- The beads at the crown's rear are closed drops, each hanging on a tail that leaves the horn's rim. The judges differed; enlarged, neither shows a hole.
- `masses.txt` flatters: most lines once moved by their own miss (`frozen`). It shows that lines lie where they were traced, not that volumes are right.
- There is no measure of volume. The outlines in both views are measured (`O` lines) and are the only check on it. Shading direction was not used:
  the photos show polished gold, whose light and dark are reflections of the room, so they do not give the skin's slope. The eye decides.
