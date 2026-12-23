# What the tools could not do on this head, most costly first

1. **A lock drawn by its crest with two different flanks.** Nothing in `bench` had it; `lock.py` was written for it.
   Wished: `clay.locks(form, cam, [Lock(crest_px, back, lead, high, side, root, tip)], seen=plain)` in the engine, with tests.
2. **A quick look.** A change costs 50 to 75 s to build and 75 s to picture, and that was most of the time.
   Wished: `look.sheet(photos, {'old': a, 'new': b}, cams, quick=True)`, all views on one sheet in under 10 s, and
   `locks(..., only=3)` that lays one lock again and keeps the rest.
3. **Crisp valleys without saw teeth.** The mesh steps along a valley narrower than three cells: 1449 edges over 60
   degrees at a blend of 0.07 mm, 287 at 0.18. Wished: `Clay.mesh(sharp=True)`, which puts points on the valley itself, and
   `facets.teeth(mesh)`, which counts and names them before a render does.
4. **One form read from two photos.** Pixels of view 2 needed a camera of their own, a shift and a fold about the
   middle. Wished: `clay.read(form, {'side': cam1, 'front': cam2}, ('front', px), mirror='z')`, and
   `look.overlay(photo, cam, locks)`, which draws all the crests over either photo.
5. **Which lock makes the thin place.** The machine table gives a place in mm. Wished:
   `machines.table(...)['wall']['lock']`, or `clay.thin(form, under=.8)` before the hollow.
6. **An eye.** Wished: `clay.eye(form, cam, ball_px, upper_px, lower_px)`: a sunk ball, the upper lid over both corners.
7. **Punching on one form only.** Wished: `clay.punch(form, only=crown, apart, wide, deep, margin)`; `whole.punched` finds the
   crown's own skin by comparing two fields.
8. **A run of alike locks** (mane, petals). Wished: `clay.fan(centre, way, from_deg, to_deg, n, long, wide)`, which sets the widths from
   the spacing, so that the valleys stay open.
9. **A place on the form's own axis from a pixel.** Wished: `share_at(cam, px)`; the crown and fan were set by trial.
10. **A reading that says what it is.** The machine table's "wall" was the metal beside a pierced opening; a round was spent thickening the wrong part.
    Wished: `['wall']['kind']` (sheet, bar, edge) with a small section picture of the place.
11. **Walls where two parts meet.** Wished: `thickness.sections(metal, along=axis, every=.25)`, straight sections down a bore; it would have
    shown the 0.38 mm neck at once.

`clay.lock()` (branch claude/master-b-sculpting-surface) or `lock.py`: keep `lock.py`'s section as the one tool, because only it has
two different flanks and an edge that turns back under itself, and take from `clay.lock()` its place in the engine and its tests.
