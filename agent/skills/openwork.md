# Skill: openwork: pierced fields, bars, azures

Pierced plates, galleries, lace, trellis. How to build: [filigree](filigree.md) (wire work, panels),
[flat and layered](flat_layered.md) (first measured plate), [patterns](patterns_exact.md) (counts that close).
The smallest opening and wire are floors, not choices: `agent/CHECKLIST.md`, Metal.
Whether the finished file is rich enough against the designers' own: `agent/STANDARD.md`, Openwork.

Grades as on the other workshop pages: **A** measured (designers' training files, museum pieces) or plain geometry,
**B** a maker's sheet, **C** our judgement. Designer widths are read off a straight projection of the STL (about ±0.05);
museum widths off a straight-on photo scaled by the record's size (about ±10 %).

## Divide the field

- **When:** any field to be pierced.
- **Do:** first the border rail; then the parts that stay solid; then the main ties from rail to centre on the
  symmetry axes; then the infill, one module repeated. Count the fold and the module on the photo, never invent one.
- **Number:** open share of the finished field: 0.3 for a two-layer star disc (1 file), 0.4 for a looped gallery (1 file) [A]; a relief subject in a frame may open only 0.1 (Avar belt mount, 54 x 39 mm,
  [Met 464094](https://www.metmuseum.org/art/collection/search/464094)). The photo decides.
- **Check on the STL:** `bench.openings` from the photo's camera: same count of openings, same order of sizes.
- **Wrong:** holes punched at random into a finished solid; ties that stop short of the rail; a half module at the edge.

## Bar width, by span and load

- **When:** every bar, strut and wire of the field.
- **Do:** three ranks: rail, main ties, infill. A bar that carries a stone, a claw or a joint takes the rank above.
- **Number:** [A, training files] infill 0.3 to 0.5 (1 lattice hoop 20.7 across); plate work of a head 0.5 to 0.75 in a
  plate about 1 thick (2 files); a looped wire gallery under a large pear stone about 0.9 (1); rim of a 9 mm pierced disc
  0.6 wall (1). Bars of the first measured plate: [flat and layered](flat_layered.md).
  Gauge ladder of wire work: `techniques.yaml#techniques.filigree`. Longer free run than about 6 bar widths: add a tie
  or widen [C].
- **Check on the STL:** section each rank; rail wider than tie, tie wider than infill (unless the photo shows one gauge).
- **Wrong:** one gauge everywhere; a hair of infill left to hold a stone; bars thickened "to be safe" until the holes close.

## Where bars meet

- **When:** every node of a lattice.
- **Do:** 3 or 4 bars at a node. Where more arrive, end them on a ring, boss or bead, never on a point. Round each inside
  corner (fillet: [wires](wires.md) step 7).
- **Number:** training files: honeycomb 3 to a node (1 file); an 8-fold star ends its 8 struts on a centre ring, with 0.5
  beads on the lattice (1 file) [A].
- **Check on the STL:** close render of each node kind: no slit, no pinhole, no sharp notch.
- **Wrong:** a star of spikes meeting in one point (a lump that casts porous); mirrored curves that only kiss and leave a
  pinhole.

## Spacing of the holes

- **When:** repeats of openings.
- **Do:** equal where the photo is equal, stepped evenly where it grows; the last hole before the rail is a designed
  shape (mirrored half, leaf, triangle), not a leftover sliver.
- **Number:** training files, opening width: 0.4 to 1.2 (star disc, 1 file), about 0.64 (honeycomb head, 1), 0.4 to 0.7 (looped
  gallery, 1) [A]. A cast radial plaque: openings 4.5 to 9.5 mm between spokes of about 1.8
  (1 piece, [Met 465213](https://www.metmuseum.org/art/collection/search/465213), 73 x 55 mm) [A]. Small jewels, small holes:
  do not scale a plaque down.
- **Check on the STL:** list opening areas; like ones within 10 % [C]; symmetric ones match across the axis.
- **Wrong:** slivers at the rim; holes that shrink toward one side only because the chart was stretched.

## Border rail and what stays solid

- **When:** every pierced field.
- **Do:** a continuous rail all round, a step heavier and often a step higher than the field. Keep solid: under a stone
  seat and claw foot, round a bail or hinge, a lettered or modelled subject, the sizing segment of a shank.
- **Number:** a framed plaque's rim about 1/8 of its short side (1 piece, Met 464094, by eye) [C]; a disc pendant rim 0.6 running
  the full depth (1 training file) [A].
- **Check on the STL:** walk the outline: no break in the rail; every seat and joint sits on a solid patch.
- **Wrong:** openings that bite into the rail; a bail rooted on one thin bar.

## Inner walls

- **When:** always: the walls of holes show in three-quarter view and catch dirt.
- **Do:** walls straight through, or opening toward the back; corners rounded; nothing blind behind a hole. What no tool
  reaches after assembly is polished before it, or left matte on purpose ([finish plan](finish_plan.md)).
- **Number:** depth at most about 2.5 times the opening's width (1 file, the star disc) [C]; between stacked layers either join
  or clear: [flat and layered](flat_layered.md) step 4.
- **Check on the STL:** `bench.quick_check`; render the back matt: every wall continuous.
- **Wrong:** a deep cell with a floor, a knife edge between two holes, stair-stepped walls from a voxel field.

## Azures behind stones

- **When:** every stone on a plate, in pave or in a head.
- **Do:** one hole centred under each stone, open to the back; under a centre stone one large opening, often the bore of
  its collet. A back gallery repeats the front's order: one opening to one stone or cell.
- **Number:** training files, pave and halo stones on a disc: hole 0.41 to 0.55 of the stone's diameter (5 rings); a centre
  seat through a disc up to 0.9 (1 ring) [A]. Light hole of a basket or bezel pendant 0.35 to 0.55 of the stone (2) [A]. Never under the
  hole floor.
- **Check on the STL:** a ray down each stone's axis leaves the metal at the back.
- **Wrong:** a seat on a blind plate (dark stone, packed investment); azures off centre or breaking into each other.

## Lattice on a dome or curve

- **When:** a pierced dome, bombé head, curved band or hoop.
- **Do:** lay the pattern on the surface's own chart (`patterns.Dome`, `trace.Finger`, `bench.pierced.Pillow`), so cells
  keep their shape; cut through along the surface normal; keep a rail at the foot of the dome.
- **Number:** a sheet pressed by moving points in Z thins by the cosine of the slope: 45 degrees leaves 0.71 of the wall
  [A geometry]; thicken the sheet for it (`Pillow.slope_deg`).
- **Check on the STL:** section the wall where the slope is steepest; holes there still over the floor.
- **Wrong:** a flat lattice projected straight down, stretched into slots on the sides.

## How light goes through

- **When:** the photo shows background, shadow or a second layer through the holes.
- **Do:** read it first: background colour through a hole = open right through; a bright or soft surface behind = a
  back plate or second layer; dark with no floor = deep or closed ([back](back.md)). Two layers: the back one has its own
  larger or offset openings so sight lines survive (one training disc: front star 1 thick, spacers, open back).
- **Check on the STL:** project along the photo's camera: the see-through places match the photo's.
- **Wrong:** a solid plate behind an openwork front that the photo shows as open, or the reverse.
