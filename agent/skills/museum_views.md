# Skill: a museum piece from several views (no cut-out, no known finger size)

Tools: `bench.views` (cameras and sizes solved together), `bench.prism` (a traced sheet with openings), `bench.forms`,
`bench.trace.unwrap`. Worked example: `pieces/met450957/build.py`. Tests: `engine/test_bench_prism_views.py`.

1. **Catalogue sizes are a box, rounded.** Read them in inches when the page gives them (1 1/8 in is 28.6 mm, not 28).
   They are priors with a doubt of 0.5 mm, never the build's numbers.
2. **Name the same places on every view** (knob tops, corners, nose, band's lowest edge) and solve all cameras and the
   unknown dimensions at once: `fit_views(places, start, views, priors)`. `camera.fit_ring` cannot read such a photo (dark
   cloth, no round hole, seen at a slant). 5 places a view; 8 to 10 is better. Misses of 0.5 mm are normal on a hand-made
   piece; over 2 mm is a wrong click or a wrong name (left and right swap when the view is from behind).
3. **Flatten the face** (`trace.unwrap` with the camera and `Flat(height)`) and trace the layout straight on it, in
   millimetres. It is the fastest way to a pierced or engraved table.
4. **A table with openings** is a `Prism` (outline, holes, under and top face); what lies on it is strokes of
   `bench.forms` at their own heights. Over and under at a crossing is a height per point of the line, not one number.
5. **Volume before chasing.** A head is balls (skull, jaw, cap, crest), a limb a tapering spline, lines come last. Set a
   face a little tilted when a high view shows more of it than a level head would.
6. **Look beside every view after each layer**, not only the one the build was traced on: on met450957 the front view
   showed the cap hiding the face, the side view the shoulders 2 mm too wide.
7. **A hole that is not round** (a D-shaped or squared antique hoop) does not pass `band.closed`: metal is missing in the
   corners. Carry the hoop round with a liner where something already hides it (behind a head), and say so in NOTES.
8. **Detail:** hand the fine field over as it is (`forms.mesh`, then `simplify(0.0004)`); decimating to a few hundred
   thousand faces fails the detail bar. A groove under 0.2 mm wide is refused by the coarser printers: say which.
   Where the field's skin must become lighter, `bench.even_skin.even` thins it and keeps the detail bar; run it before
   any exact seat or bore is cut.
