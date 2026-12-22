# Track J: relief, piercing, textures and the oval dome head

The founder's directive (ledger #65): the engine builds what the designer STLs show, at designer quality or better.
The reference is **TAKIM 6 R** (A2 designer set, a training file), with the same tools run on the designer's file
and on the engine's. Everything here is built by code, deterministically: no Tripo, no Replicate, no sketch.

## What the designer file shows (read on sections, not from the brief)

The brief described an oval bombé plate with a petal relief and pebbled sides. The sections show something else,
and the engine builds what they show:

| | brief | TAKIM 6 R on sections |
|---|---|---|
| plate | bombé, raised petal relief | a **saddle** (z = 11.14 + 0.0134 x y, fitted), a **pierced** 0.30 mm sheet: a flower-of-life lattice (circles R 2.52 on a triangular lattice; the holes repeat every R √3 = **4.39 mm**), crescents and curved triangles open (26 % of the field), the whole petals' outlines engraved **0.066 mm** deep |
| rosette | 10-petal ribbed flower, centre seat | 10 petals as **ribbed wire cages** over a pillow (tips at r 8.0, rising 2.05 mm), an 8-point folded star cone and a centre **bead** (no stone) |
| sides | pebbled / bubble texture | **openwork fans**: the same lattice pierced through a 0.30 sheet, flaring from the shoulders (z 1, ± 2.7) to the plate's rim |
| shank | plain, tapered | tapered (W 4.4 bottom, 5.4 shoulders), **hollowed into a U channel** from the finger side (skin ~0.3-0.45, lips ~0.6), a solid sizing bar ± 20° at the bottom; ID 18.6 |
| set mate | "TAKIM 6.stl, pendant or earrings?" | a **62 mm openwork cuff bracelet**: the same lattice and 10-petal flower; its side leaves carry the pebble texture |

Both readings are recorded (`analysis/track_j/readings.json`): `TAKIM6R` (the file) and `TAKIM6R_brief` (the
brief's words: "oval dome, relief pattern, rosette, pebbled sides"). Both build.

## What was built

| module | what |
|---|---|
| `engine/cad/relief.py` | **Relief on curved surfaces.** A chart (plane, saddle / bombé graph, band round the finger, gallery-fan graph x = f(y, z), curve strip) gives (u, v) in mm on the surface and w along its normal. A solid is a field in chart space (negative inside), meshed by marching cubes strip by strip and mapped to 3-D: one closed manifold body, periodic charts close bands without a seam. Motifs: `FlowerOfLife` (pierced pinwheel crescents + triangles, slits, petals, outlines), scales, hex / diamond / square grids; `pierced_plate` (openwork sheet, rounded edges, engraved outlines), `relief_plate` (raised / sunk relief or texture), `decorated_band`, `decorated_plate`, `tube_loop` (an exact rim wire). Textures as true geometry: **pebble** (close-packed domed bubbles, smooth valleys), **hammered**, **bark** (texture.py's fields), each deterministic in its seed, scaled by `scale`, softened so no facet pair creases. `depth_check` flags depths outside the castable ranges. |
| `engine/cad/rosette.py` | **The ribbed rosette**: n petals, each a frame, a spine and ribs (arches over a pillow, pitch ≥ wire + 0.1), an n-point folded star cone, a bead or a **seat** (collet, culet hole, a bezel StonePlacement). One body; wires ≥ the 0.25 floor. |
| `engine/cad/dome.py` | **The oval dome head** (`head.dome_plate`): saddle or bombé plate (pierced, relief, texture or plain), rim wire, two gallery fans (openwork or pebble / hammered / bark / plain) whose feet carry on from the shank, the U-channel tapered shank, the rosette. `dome_intent` turns a reading into the complete intent; `build_from_intent` is the plan's builder; `finish_mesh` refines facets beside turning edges to the printer's 0.1 mm and pulls touching sheets 0.2 µm apart, so the STL stays watertight when a reader welds it. |
| `engine/cad/intent.py`, `plan.py` | `design_intent` hands a dome reading to `cad.dome` (head.dome_plate, or a dome / signet piece with the dome's motifs); `plan.build` builds it; `plan.to_mesh` runs a builder's named `mesh_post`. |
| vocabulary | `head.dome_plate`, `motif.flower_of_life`, `motif.ribbed_rosette`, `openwork.pierced_sheet`, `texture.pebble`, `texture.bark`, source `repo.takim6`. |
| `tools/track_j_bar.py` | J1-J5 on any two meshes, the same code on both (`bar`), the judge sheet (`sheet`, `record`). |
| `tools/track_j_proofs.py` | J6: the relief and the textures on a plain band and on a pendant plate. |
| tests | `engine/cad/test_relief.py` (lattice period and webs, closed charts, seamless bands, textures), `engine/cad/test_dome.py` (rosette, reading → intent, plan → one closed body, the STL round-trip). |

<!-- TABLE -->
