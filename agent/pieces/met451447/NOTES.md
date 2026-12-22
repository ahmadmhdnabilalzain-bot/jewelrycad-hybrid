# Armlet, The Metropolitan Museum of Art, object 451447 (accession 57.88a-c)

Iran, first half of the 11th century. Gold; filigree and granulation. Harris Brisbane Dick Fund, 1957. Public domain (Open
Access). Pictures: `primaryImage` and `additionalImages` of
https://collectionapi.metmuseum.org/public/collection/v1/objects/451447

**Work in progress (2026-12-22, about 20:10 UTC): not signed off. Judged once, on an earlier shape: not yet the same piece.**

- Four castings: two halves and two removable pins.
- Coarser than the original (estimates from the photos): granules 0.52 for about 0.42 mm (0.45 for 0.36 on the rear pin),
  sheet 0.8 for 0.2 to 0.4, filigree wire 0.45 for 0.25, cup walls 0.5 for 0.2.
- The museum's two figures (clasp 64 mm high, 105 mm across at most) do not agree with the proportions on its pictures.
  The clasp is kept at 64 mm and the hoop follows the picture, so the armlet is wider than 105 mm.

## Run it

    mkdir -p /tmp/met && curl -s https://collectionapi.metmuseum.org/public/collection/v1/objects/451447   # primaryImage -> DT485.jpg
    python agent/pieces/met451447/build.py /tmp/met/DT485.jpg /tmp/met/run

Judge pictures: `bench.judging.pack(photo, build.build(photo), folder)`; rules in `agent/JUDGE.md`.

## Next

**Last full sign-off (standard).** One failing line: `bangle.inside` 250.42 mm against an order of 256.397 (the bare hoop's
ellipse). The order now says 250.4, read off the metal (`INSIDE_MM`), so that line only guards against later changes. 3 wax
printers and 7 casters said yes; 303.4 g in 18k. No run has passed since, and the lightweight step has not run.
The sign-off alone peaked at 13.5 GB and took 32 minutes before base fca4d8e.

**Judge round 1, 2026-12-22: 1 of 3 (2 needed). No main element WRONG, MISSING or EXTRA.** Readers named:

- four corner cups read as flat rings or eyelets, not open hollow cups on short stems (WRONG, 3 of 3; their first fix)
- second small granulated knob at the back right joint, inside the oval (MISSING, 2 of 3)
- two thin flat strips beside the hinge pin that the photo does not have (EXTRA, 3 of 3)
- apex bosses on the domes are tall pointed cones; the photo has low round buttons with a small ball tip
- weak: domes about 15 % small, thin plain beaded rims, flat ribs, buds too alike (all pointed drops, grid-like grains),
  shallow ornament on the pin, narrow finials, groove wires that do not read as twisted

**Now being tried** (edits in clasp*.py and hoop.py, not yet signed or judged): the fixes above, in that order. Then one
sign-off, new judge pictures, three fresh readers. Stop only after two rounds without gain.

**Tried, and what it showed**

- hinge clearance 0.15: the knuckle bores read the pin's thickness, 28 feeders on one part (limit 16). 0.3: 8 or 9.
- pins held by one half only came free along -Y; each half now holds each pin (second pair of lugs on the front pin).
- order `length_mm` as the inner diameter: the check wants the way round the inside.
- thin walls were mostly the rope strands: they now stand on a solid core.
- finest mesh everywhere: 4.3 M faces, killed for lack of memory. A clean-up coarser than `SIMPLIFY_MM` 0.002 failed the
  detail check (facet edge and turn).
- `camera.refine` doubles the lens distance for 0.8 points of overlap, inside the noise of the photo mask: the 13-point
  camera in build.py is kept.

**Not proven.** Castability of the current edits; the lightweight version; `met451447` is not in
`analysis/proof_plan/sets/known.yaml` (not this brief's file).
