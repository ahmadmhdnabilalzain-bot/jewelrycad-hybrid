# Heads and settings library (full-CAD track B, issue #289)

Written 2026-10-21 by the stone-seats agent. Contract: `analysis/FULL_CAD.md` (founder ledger #59–#60); shared types:
`cad.types` (track A, #288). Until that lands, `heads.py` imports a verbatim copy, `engine/cad/_contract.py`. It is
not named `types.py`, because a `types.py` in `engine/cad` shadows the standard library's `types` for every script CI
runs from that folder. Code: `engine/cad/heads.py`; self-check: `engine/cad/test_heads.py`; catalogue:
`analysis/cad_heads/catalogue.py`.

## What the library builds

Every builder returns a `cad.types.Part`. Each part carries:
- an exact CadQuery solid (the metal);
- its `cutters`, which are the seats;
- its `StonePlacement`s, the stones in those seats.

`place(part, frame)` puts a head into the ring frame (finger axis Y, head +Z). `Assembly.union()` makes one metal
solid: the shapes are added and every seat is cut.

| builder | what | standards |
|---|---|---|
| `outline_wire` | exact girdle outline per cut (see below), grown by `offset2D` | — |
| `gem_solid` | the stone: pavilion lofted to a culet, girdle band, crown lofted to the table | `export.CUTS` (the renderer's and the 3DM's stone; Tolkowsky round) |
| `seat_cutter` | the seat: the stone grown by the setter's fit (0.03), plus a light hole (0.45 × outline) | CONVENTIONS §3 |
| `claw_head` | claws for every cut, a basket of 1–2 rails, a gallery rail at the foot | seats.RULES / CONVENTIONS §3 claw Ø (karat floor) |
| `bezel_head` | a wall following the cut (karat floor), a lip of 0.25 above the girdle, a ledge, an open back | CONVENTIONS §3 |
| `halo_head` | melee around ANY outline (the centre's, offset); 1–2 rows; shared beads or shared claws; a halo plate | seats halo rules (bead overlap 0.2 × bead) |
| `cluster_head` | packed stones of any cuts; a SHARED claw where two girdles come within 0.45, single claws on the outer edge, one gallery plate | — |
| `pave_field` | hex-packed melee on a plate: each stone in a seat (cone + hole), beads at the lattice's triangle centres and on the border | pitch = stone + 0.05, bead 0.5 × stone (0.43–0.65) |
| `pave_band` | pavé on a band (pavé shank, half or full eternity): melee hex-packed in (arc, y) on the outer surface, each seat on its RADIAL normal with a light hole through to the finger side, beads on stems | as `pave_field`; a full eternity spaces the stones evenly round the ring |
| `cathedral` | two arched shoulders from the shank top to the basket foot | — |

The exact outlines per cut are:
- round: a circle;
- oval: an ellipse;
- marquise: two arcs;
- pear: an arc and two tangent splines meeting at the point;
- cushion: a periodic spline;
- princess, radiant, emerald and asscher: straight sides with chamfered corners.

The claw layouts per cut are:
- round: 4 or 6 claws;
- oval: 4 on the diagonals, or 6;
- cushion: 4 on the corners, or 8 as double claws;
- pear: a V claw on the point and 4 on the round end;
- marquise: 2 V claws on the points and 4 on the sides;
- emerald, radiant and asscher: corner tabs;
- princess: V corners.

**The seat is the stone's negative.** Claws, beads and bezel walls are modelled in their set position, the way a
designer's file holds them. Each seat is the stone itself, grown by the fit, so:
- claw and bead tips keep hugging the crown;
- the pavilion bears on every claw and wall it touches;
- nothing overlaps the stone.

The first version cut a vertical drop-in column above the girdle. That column removed every claw tip over the crown,
and the self-check caught it. Beads and shared claws stand on stems down into their plate, so none can float.

## Measured (engine/cad/test_heads.py, all PASS)

- **All 9 cuts:** the gem and the seat are valid solids, and the gem's height is crown + girdle + pavilion of
  `export.CUTS`.
- **Every claw head, the 6-claw, 2-rail and double variants, every bezel, the halos (round, pear, cushion 2-row),
  the W2-style cluster (10 ovals, ≥ 8 shared claws), the pavé field, a 3-row pavé band and a full eternity:**
  - one watertight body;
  - every stone overlaps the metal by < 1 % of its volume (the real seat);
  - metal holds every stone from ≥ 3 of 8 sides within 0.15 mm of its girdle;
  - metal bears on every pavilion from ≥ 3 sides.
- **Gauges:** claw Ø ≥ 0.53 and the karat floor; bead Ø ≥ 0.43.

## Catalogue

`analysis/cad_heads/catalogue.jpg`: 27 variants, each mounted on a plain US 7 band, 18k yellow, Blender (preview
preset, one hero view). The last two are a 3-row pavé band of 56 stones and a 41-stone eternity, which are rings in
themselves. `catalogue_close.jpg`: the heads alone, filling the frame. Every variant is one watertight body; their face
counts are in `report.json` and `report_close.json`. The catalogue resumes after a container restart, because a
variant that already has its render is skipped.

## Honest notes (what is not at the bar yet)

- **The stones look dull** in the preview preset. A full Matrix Gold-level look needs the final preset and track R's
  render library.
- **Close-up pose:** a round head's height and width are nearly equal, so the automatic upright pose can show it
  side-on.
- **Cathedral:** the arches are a first form. They barely read on the hero view and need shaping into the basket
  (a designer's sweep with a fillet).
- **Pavé:** `pave_field` is flat. `pave_band` covers bands; pavé on any other surface is the existing
  `surface_pave` (freeform fields).
- **Not yet built:** under-bezel galleries with windows (`seats.open_gallery` exists for Tripo heads), milgrain on
  bezels (track E), heart and trillion cuts, and three-stone or trilogy heads. A trilogy is three `claw_head`s
  placed with `place`, but no builder composes it yet.
- **Calibration** against the designer files' measured heads (`analysis/pairs/`, SEATS_RESULTS) is the next step.
  The gauges follow CONVENTIONS, but the per-cut claw positions are the trade's standard layouts, not yet measured
  file by file.
