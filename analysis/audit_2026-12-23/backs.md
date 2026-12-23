# How the designer treats the finger side of a ring (2026-12-23)

Measured from the designer's files that are not reserved for the test. Method: the finger side of each ring unrolled
into a depth map over the bore (bins of 0.12 mm; "hollow" is more than 0.25 mm above the bore), then read by eye.
Two files tied to a running pilot are left out of the numbers here. Lengths in mm, as the designer's file says.

**No ring file has a honeycomb on the finger side.** Three treatments are seen:

| treatment | files | depth over the hollow | metal left over it (median; thinnest 5 %) |
|---|---|---|---|
| one open channel under a wide head, shank bottom solid | 3: a signet and two engraved or figural signets | 1.37 to 1.75 | 1.25 to 2.46; 0.15 to 1.21 |
| openwork all round (the back is part of the pierced design) | 2: a filigree ring, a lattice hoop | 2.1 to 3.2 | 0.2 to 0.3; about 0.1 |
| nothing hollowed: wire, open-shank and narrow bands | the rest of the ring files | none | none |

- Solid arc at the bottom of the channel files: 95, 102 and 219 degrees.
- A plain flat band is not hollowed. Its finger face is domed (comfort fit): proud of the bore by a few tenths at the
  edges, which also takes weight out.
- Not measured reliably, so not stated: the rim left beside the channel.
- Not measured: pendants, bracelets, earrings without a bore; cell size and web (there are no cells to measure).

What this says for a rule: hollow only a mass thicker than about 2 mm (one channel from the finger side, at least
1.2 mm left over it, a solid sizing segment); pierce the back only when the design is openwork; give a plain band a
comfort fit and no more thickness than it needs. `engine/lighten.py` `open_back` already cuts the channel.
