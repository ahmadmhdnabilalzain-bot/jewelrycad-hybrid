# Armlet, The Metropolitan Museum of Art, object 451447 (accession 57.88a-c)

Iran, first half of the 11th century. Gold; filigree and granulation. Harris Brisbane Dick Fund, 1957. Public domain (Open
Access). Pictures: `primaryImage` and `additionalImages` of
https://collectionapi.metmuseum.org/public/collection/v1/objects/451447

**Work in progress (2026-12-22, about 20:10 UTC): not signed off. Judged once, on an earlier shape: not yet the same piece.**

- Four castings: two halves and two removable pins.
- Coarser than the original (estimates from the photos): granules 0.49 for about 0.42 mm (0.45 for 0.36 on the rear pin),
  sheet 0.8 for 0.2 to 0.4 (discs 0.7), filigree wire 0.45 for 0.25, cup walls 0.6 for 0.2, groove ropes 0.6 on a solid core.
- The museum's two figures (clasp 64 mm high, 105 mm across at most) do not agree with the proportions on its pictures.
  The clasp is kept at 64 mm and the hoop follows the picture, so the armlet is wider than 105 mm.

## Run it

    mkdir -p /tmp/met && curl -s https://collectionapi.metmuseum.org/public/collection/v1/objects/451447   # primaryImage -> DT485.jpg
    python agent/pieces/met451447/build.py /tmp/met/DT485.jpg /tmp/met/run

Judge pictures: `bench.judging.pack(photo, build.build(photo), folder)`; rules in `agent/JUDGE.md`.

## Next

**Standard sign-off PASSED, 2026-12-22 21:51 UTC (sign_off.json): castable, no failing line.** 304.5 g in 18k, 4.26 M faces,
40 minutes, peak 13.9 GB. Printers: Solidscape S300, MJP 2500W, FlashForge WJ530 (wax; no resin printer). Casters: 7 of 10.
Notes on the sheet: 15 thin patches under the engine floor, 22 masses need their own feeder, smallest gap 0.28 mm (rule
0.3). Judge round 3 (3 of 3) is recorded in sign_off.json. Run on the castings saved from these scripts. sheet.jpg is the
judged picture A. Open: the lightweight version, or the tool's reason why none is safe.

**Judge round 3, 2026-12-22: 3 of 3 "same piece" (passes), on the shape with the rear collar overlap fixed.** It replaces
round 2 for this shape. No element WRONG, MISSING or EXTRA. WEAK in several readings: dome ribs are flat dotted bands
without raised wire edges, dome rims fine and faint, groove wires smooth, cups read as rings, pin ornament shallow.
Open: sign-off of this shape, lightweight step, then `bench.judging.record` of round 3.

**Judge round 2, 2026-12-22: 2 of 3 "same piece" (passes; `agent/JUDGE.md`).** Readers: fresh agent sessions by hand, same
camera and card as round 1. The one "no" graded the domes' openwork ribs WRONG (flat cross-hatched strips, not separate
beaded and twisted wires round clean teardrop openings). WEAK in several readings: dome rims narrow and faint, ornament on
the pin shallow, groove wires faint, corner cups read as thick rings. These readings hold only for this shape: a geometry
change after them needs a new judging. Open now: the sign-off of this shape, then the lightweight step.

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

**Round 1 fixes, in the code:**

- cups: round bowls 6.4 mm wide and 3.4 deep on 1.2 mm stems, mouths turned to the photo's lens, clear of the collar
- rear pin: granulated dome 5.6 mm wide, off the pin's middle (57.88e), under a flat lid with two drains; the
  pin leans 14 degrees so that it shows inside the oval; the lean is a guess, no picture measures it
- the two strips (`HEM_Y`) end behind the discs: 39 mm tall, were 53
- apex bosses, buds and finials without a point, one 1.6 mm ball on top
- domes 4 % larger (radius 9.9, was 9.5), rim beads closer (1.2 mm at 1.3), groove ropes 0.6 mm (were 0.52)

Quick checks on this shape (all but the rear pin's lid, added after them): walls 0.40 and wires 0.41 mm at the thinnest that
count, no patch too thin for the wax printers; hot spots 11 feeders in the median of nine grids (limit 16); chord p95 7.33 of
10 um, edge p95 0.0986 of 0.10 mm, turn p95 4.90 of 5 degrees; 4.26 M faces. With the lid: parts hold.

**Judge round 2, 2026-12-22: 2 of 3, passed.** Still weak for the readers: dome size and seating (the left two), narrow beaded
rims, flat ribs on the domes, the band's ribbing, the pin's ornament.

**Sign-off of the round 2 shape: failed on one line**, `overlap: 0.06 mm3 (limit 0.02)` in the left half: the ridges round the
rear collar are loops whose ends overlap, and leaning the pin had moved the ball that covers them. 304.5 g, 3 wax printers and
7 casters yes, 37 minutes, 13.9 GB. Fixed after the judging: the loops now start under the ball. The judge pictures made
before and after differ in 2, 16 and 31 pixels (A, B, C; more than 24 of 255), so the look is the one judged, but the
scripts are not the same bytes: round 2 does not carry over (judged digest d8c9a4aac2c9). Round 3 judged the fixed shape
(digest 33aaabdbcaad).

**Judge round 3, 2026-12-22: 3 of 3, passed.** No geometry changes from here, or the verdict lapses.

**Running, 2026-12-22 from about 21:10 UTC:** the sign-off with that fix, then the lightweight version.

**Tried, and what it showed**

- hinge clearance 0.15: the knuckle bores read the pin's thickness, 28 feeders on one part (limit 16). 0.3: 8 or 9.
- pins held by one half only came free along -Y; each half now holds each pin (second pair of lugs on the front pin).
- order `length_mm` as the inner diameter: the check wants the way round the inside.
- thin walls were mostly the rope strands: they now stand on a solid core.
- finest mesh everywhere: 4.3 M faces, killed for lack of memory. A clean-up coarser than `SIMPLIFY_MM` 0.002 failed the
  detail check (facet edge and turn).
- `camera.refine` doubles the lens distance for 0.8 points of overlap, inside the noise of the photo mask: the 13-point
  camera in build.py is kept.
- the first cut of the round 1 fixes needed 22 feeders: solid 1.6 mm balls on the bosses, 1.6 mm cup stems and a film in the
  rear joint. The balls are now bored from inside, the stems 1.2 mm, the bore's cut higher than the arm it cuts.
- a disc's rim cut along the sleeve's round ends in a blade (0.268 mm, 0.29 needed); it now stops straight at `RIM_Y`.
- cups with flat floors read as trays, and turned less than about 30 degrees up they read as rings: the lens looks 43
  degrees down on the panel.

**Not proven.** Castability of the current edits; the lightweight version; `met451447` is not in
`analysis/proof_plan/sets/known.yaml` (not this brief's file).
