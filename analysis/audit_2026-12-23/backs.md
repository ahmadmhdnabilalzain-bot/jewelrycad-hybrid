# How the designer treats the finger side of a ring (2026-12-23)

Measured from the designer's files that are not reserved for the test. Method: the finger side of each ring unrolled
into a depth map over the bore (bins of 0.12 mm; "hollow" is more than 0.25 mm above the bore), then read by eye.
Two files tied to a running pilot are left out of the numbers here. Lengths in mm, as the designer's file says.

**No ring file has a honeycomb on the finger side.** Three treatments are seen:

| treatment | files | what a section shows | metal left |
|---|---|---|---|
| one open channel under a tall head, shank bottom solid | 3: a signet and two engraved or figural signets | heads 4.6 to 7.2 over the finger, scooped to within 0.5 to 1.7 of the top | walls at the sides 0.4 to 1.5 |
| openwork all round (the back is part of the pierced design) | 2: a filigree ring, a lattice hoop | pierced, not a hidden hollow | about 0.1 to 0.3 |
| nothing hollowed: wire, open-shank and narrow bands | the rest of the ring files | solid | none |

The section pictures show the designer's geometry, so they are not in git.

## The rule, with the number of files under each part

1. **Hollow** only a tall head: one channel from the finger side (`engine/lighten.py` `open_back`), solid sizing
   segment (solid arc in the three files: 95, 102, 219 degrees), 1.2 or more over the channel as our own floor. Seen
   at 4.6 and taller (3 files). Sections up to 2.1 are left solid (shanks, the files below). Between 2.1 and 4.6 there
   is no file either way.
2. **Thickness of a plain shank**, away from the head, by its width:
   | width | wall at mid-width | files |
   |---|---|---|
   | 1.0 to 1.8 | 0.8 to 1.1 (median 1.0) | 11 |
   | 2.1 to 4.4 | 1.4 to 2.1 | 4 |
3. **Comfort fit** is not the designer's general habit: all 15 shanks in that table have a flat finger face (0.09 or
   less proud at the edges). A dome of a few tenths was seen only on a wide band (too few files to give numbers here).
   Use it on wide bands as a good jeweller's choice, not as a measured rule.

Not measured: pendants, bracelets, earrings without a bore; cell size and web (there are no cells to measure); the
files tied to the running pilot are left out of every number above.
