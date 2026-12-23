# What a good STL is

The designers' files are the measure: what each kind of work carries, in numbers. `python -m bench.standard` puts a
finished piece against them ([engine/bench/standard.py](../engine/bench/standard.py)). The numbers below are written from
[the table of every file](../analysis/standard/files.csv) (`--write`), one row a file of release `training-data-v1`; only
files marked `good` set a bar. Walls, gauges, stone seats and prongs are in
[CONVENTIONS](../analysis/CONVENTIONS.md) §3 and §4, casting floors and finish bars in [CHECKLIST](CHECKLIST.md): not repeated here.

## Every piece

- One closed solid a casting, clean on reading. A weak file leaves loose shells and holes (1 (154)), a head whose loops
  pass through one another with ends cut flat (02), or supports and sprues in the delivered file (122 with supports).
- The inside of a ring and the back of a flat piece are finished like the front, and opened or hollowed where they carry
  weight (CONVENTIONS §1): sculpted-A has an open back under its figure, Rg112Nf a hollow signet. A weak back is rough or blank.
- The designers' richness is the photo's, not a quota: a plain band stays plain. Less detail than the designers is a
  fault only where the photo shows detail the build lacks.
- Grams and triangles are told, not graded: the good files run 1.1 to 55 g and 12 to 890 triangles per mm2, and a
  coarse file (91, GLBR-0031) is faceted to the eye.

## Plain

Bands, rods, polished tables. Smooth, even, with its edges kept.

<!-- plain -->
- Good files of this kind: 1 (190).stl, 1 (230).stl, Five-Stone Bar Ring - Ready for printable - 3D Model.stl, 3alola-earning1.stl, 01.stl, Rg112Nf.stl.
- `crispness` at least 0.695 (Five-Stone Bar Ring - Ready for printable - 3D Model.stl); the highest is 1 (1 (230).stl): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.08 (Five-Stone Bar Ring - Ready for printable - 3D Model.stl); the highest is 0.88 (3alola-earning1.stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.32 (Five-Stone Bar Ring - Ready for printable - 3D Model.stl); the highest is 1.75 (01.stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 2.24 (1 (230).stl); the best is 0.06 (3alola-earning1.stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 1.57 (1 (230).stl); the best is 0.06 (3alola-earning1.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /plain -->

## Stones

Rings and settings whose interest is the stones: seats and claws are exact, the metal round them is quiet.

<!-- stones -->
- Good files of this kind: 91.stl, 1 (158).stl, 1 (168).stl, 1 (173).stl, 1 (180).stl, 1 (188).stl, GLBR-0013.stl, GLBR-0020.stl, GLBR-0031.stl, GPD-0006.stl, Ring008A1.stl, Ring021.stl, ADCAD-323.stl.
- `crispness` at least 0.145 (91.stl); the highest is 1 (Ring021.stl): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.1 (ADCAD-323.stl); the highest is 1.1 (Ring021.stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.09 (1 (158).stl); the highest is 1.11 (Ring021.stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 2.83 (91.stl); the best is 0.05 (GLBR-0031.stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 1.9 (91.stl); the best is 0 (GLBR-0013.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /stones -->

## Pave

Beads stand in even rows, all one size, close together. A weak pave has beads of mixed
size, bare patches, or a smooth face where the stones should be.

<!-- pave -->
- Good files of this kind: 20.stl, 50.stl, 51.stl, a1.stl.
- `beads_per_cm2` at least 15.63 (20.stl); the highest is 23.05 (51.stl): beads and claw tips per cm2 of metal surface.
- `bead_size_cv` no more than 0.187 (50.stl); the best is 0.079 (a1.stl): spread of bead size (standard deviation / mean).
- `detail` at least 0.664 (a1.stl); the highest is 0.827 (51.stl): share of the surface with detail within 0.4 mm.
- `crispness` at least 0.433 (51.stl); the highest is 0.67 (a1.stl): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.12 (50.stl); the highest is 0.32 (a1.stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.19 (20.stl); the highest is 0.4 (a1.stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 5.98 (20.stl); the best is 0.26 (a1.stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 1.24 (20.stl); the best is 0.17 (a1.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /pave -->

## Openwork

Light goes through: openings are many, and the sheet or wire between them is even. A weak file fills the openings in,
or draws only the outline.

<!-- openwork -->
- Good files of this kind: 5 (7).stl, EE1.stl, 1 (193).stl, 12#10010P.stl, 122.stl.
- `openings_per_cm2` at least 9.85 (12#10010P.stl); the highest is 56.35 (122.stl): openings right through, per cm2 of metal surface.
- `detail` at least 0.732 (12#10010P.stl); the highest is 0.963 (5 (7).stl): share of the surface with detail within 0.4 mm.
- `surface_per_envelope` at least 0.548 (1 (193).stl); the highest is 2.117 (5 (7).stl): metal surface per surface of its envelope (convex hull).
- `crispness` at least 0.226 (EE1.stl); the highest is 1 (1 (193).stl): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.16 (12#10010P.stl); the highest is 0.4 (1 (193).stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.11 (12#10010P.stl); the highest is 0.39 (1 (193).stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 3.43 (EE1.stl); the best is 2.66 (1 (193).stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 8.28 (EE1.stl); the best is 0.38 (12#10010P.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /openwork -->

## Filigree

Fine wire infill inside a stronger rim (gauges: CONVENTIONS §4), hundreds of openings, grain and rope on top. A weak file is
a plain band with a wire outline: it had 12 % and 33 % of the designer's surface and passed every other check
([designer_vs_ours](../analysis/designer_vs_ours/README.md)).

<!-- filigree -->
- Good files of this kind: 011.stl, 1 KOCANLi.stl, TAKIM 6 R.stl, TAKIM 6.stl, 1.stl.
- `openings_per_cm2` at least 23.19 (1 KOCANLi.stl); the highest is 83.96 (1.stl): openings right through, per cm2 of metal surface.
- `detail_fine` at least 0.616 (1 KOCANLi.stl); the highest is 0.905 (1.stl): share of the surface with detail within 0.15 mm (beads, grain, cut lines).
- `detail` at least 0.895 (TAKIM 6 R.stl); the highest is 1 (1.stl): share of the surface with detail within 0.4 mm.
- `surface_per_envelope` at least 0.729 (1 KOCANLi.stl); the highest is 2.305 (011.stl): metal surface per surface of its envelope (convex hull).
- `crispness` at least 0.039 (011.stl); the highest is 0.777 (1.stl): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.13 (1.stl); the highest is 0.29 (1 KOCANLi.stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.15 (1.stl); the highest is 0.29 (1 KOCANLi.stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 17.43 (1.stl); the best is 3.19 (1 KOCANLi.stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 4.94 (TAKIM 6.stl); the best is 1.27 (011.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /filigree -->

## Sculpted

Figures, reliefs, signets, textures. Forms turn into one another with crisp edges where one part lies over another; the
relief is deep enough to read. A weak file is a smooth lump, or a relief flattened to a scratch.

<!-- sculpted -->
- Good files of this kind: 20.stl, EE1.stl, sculpted-A, Rg112Nf.stl, Ring_StarkHouse_195.stl, sculpted-B.
- `detail` at least 0.301 (sculpted-A); the highest is 0.924 (EE1.stl): share of the surface with detail within 0.4 mm.
- `relief_mm` at least 0.295 (Ring_StarkHouse_195.stl); the highest is 0.734 (EE1.stl): relief depth within 1 mm, deepest tenth of places, mm.
- `crispness` at least 0.226 (EE1.stl); the highest is 1 (sculpted-B): edge crispness, 1 = a knife edge.
- `wall_wire_p1` at least 0.1 (sculpted-B); the highest is 0.25 (Ring_StarkHouse_195.stl): thinnest wire (1st percentile), mm.
- `wall_plate_p1` at least 0.13 (EE1.stl); the highest is 0.99 (Ring_StarkHouse_195.stl): thinnest plate (1st percentile), mm.
- `polish_um` no more than 5.98 (20.stl); the best is 0.24 (Ring_StarkHouse_195.stl): ripple of the surface away from edges, um.
- `back_polish_um` no more than 8.28 (EE1.stl); the best is 0.23 (Ring_StarkHouse_195.stl): the same on the hidden side (inside a ring, the plainer face of a flat piece), um.

<!-- /sculpted -->

## Read the report

`below` or `above` names what is poorer than every good designer file of the kind, and says what to do. It is told, never
a stop: a range is what the designers did, not a floor, and each good file that is the poorest of its kind falls outside
the others' range by its nature. The photo comes first: at 0.8 or more of the photo's lines found
(`bench.edges.compare`, `photo_found`), less detail than the designers is told as the photo's own. The 0.8 is not
calibrated against readers. Pass the stones to that comparison (`gems=`), and count bought chains as built: left out,
they read as missing lines. The ranges are of whole pieces: a piece with only some filigree or pave reads low per cm2.

## Left out of the ranges

- `122 with casting supports, printing supports`: supports and sprues are left in the file.
- `dragon`: its scale skin is open in places, with walls down to 0.07 mm.
- `02`: a head on its own, loops passing through one another, ends cut flat.
- `1 (154)`: a damaged surface, 95 loose shells and 19 holes.
- Second halves, other sizes and variants of a file already counted (marked `copy` in the table): one design, one vote.
- The mermaid: it came as a `.rar`, which nothing here unpacks, and no other file holds the model. Not measured.
