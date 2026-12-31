# Heads: clusters, grilles and what sits under them

Read with `wires.md`. Exact CAD for prongs and seats comes from `engine/seats.py`; this page is about reading a head.

## A flower of rounds (1 + 6)
Read the stone centres (middle first, four or more round it, equally spaced) and call `bench/cluster.fit_flower(cam, centre_px, petal_px)`; on a pendant or earring add `ring=False`. It gives the place, pitch,
turn and how far the middle stone stands above the six. Do not assume one plane: on rg193 the flat fit was out by
22 px, the flat fit with a free height by 8 px, and with the raised middle by 2 px.

`seats.cluster_head` at its default 50 degree cone leaves a sliver of metal along each pavilion (the cone matches the
pavilion and the faceting does the rest), and the gate fails the culets. `cone_half_angle_deg=47` clears them.

`export.Stone` places a stone by its girdle's middle: girdle bottom + 0.01 x D.

## Exact builders (`engine/cad/heads.py`)
`claw_head(shape, L, W, karat=)`, `bezel_head(shape, L, W, karat=)`, `halo_head(shape, L, W, karat=)`,
`cluster_head([{shape, W, x, y}, ...], karat=)`, `pave_field(width, length, stone_d, karat=)`,
`pave_band(id_mm, thickness, width, arc_deg, stone_d, karat=)`; `karat` is the order's (a softer gold needs thicker claws). Each returns a `Part`:
metal, cutters (the seats) and stone placements, the seat plane at z = 0 (`pave_band`: the ring's own frame).

    from cad import heads as H, quality as Q
    from cad.types import Assembly
    asm = Assembly()
    asm.add(H.claw_head('round', 6.5, 6.5, karat=18), H.halo_head('round', 6.5, 6.5, count=24, karat=18))
    metal = asm.union()
    said = [p.meta['said'] for p in asm.parts if 'said' in p.meta]     # an asked count that did not fit
    assert Q.stone_checks(metal, asm.stones())['pass']

`karat` is the order's (18, 21, 22) and every head asks for it: soft gold takes heavier claws and walls.
A size that cannot be made raises `PlanGap` and names it. A wedge is bezel-held: no claw head. A large pave is slow:
30 x 30 mm took 9 GB of memory.

## Prongs where the photo has them (`engine/cad/free_prongs.py`)
`claw_head` places prongs by a rule per cut. When the photo shows them elsewhere, give their bearings seen from the table
(0 = the stone's length axis or point, counter-clockwise): `free_prongs.head('pear', 6.0, 4.0, [(0, 'v'), 120, 240], karat=18)`.
3 or more prongs, stones 1.2-10 mm wide, no side open over 145 deg; a refusal says which prong to add or move. Then
`cad.setting_proof.problems(head)` must be empty: it checks the stone and the casting on the exported STL.

## A gallery under a bezel (`engine/cad/under_bezel.py`)
When the photo shows light or a slot under a bezel, not one solid collet: `under_bezel.build(shape, L, W, gap=0.8)`
is the shallow bezel, an open window, a lower wall below the culet and posts joining them. Stones 2 to 10 mm, window
at least 0.4. It stands on the band like any head; on a deep stone over a narrow band the band fills the middle of
the window, so look at the side view.

## Cornered fancy cuts: hexagon, kite, trapezoid, half-moon
`heads.claw_head` and `heads.bezel_head` take these names. Length along x and never under the width, 1.2 to 10 mm wide.
A kite's long point is at +x, a trapezoid's wide end at -x, a half-moon's flat side at -y. Depths are not published
for these cuts (grade C): measure the real stone and ask the caster. Briolettes are
not built.

**Switched off until the lead has seen it (`cad/heads.py` FOLDED_V):** `claw_head` of a kite, a trapezoid, a half-moon or a six-claw hexagon is refused; hold the stone by `bezel_head`. A hexagon's four claws on its flats are built. When on, a corner of these cuts gets a folded V claw: a slim wall 0.45 mm past the girdle, two lips about 0.4 mm over the crown (grade C: ask the setter). A hexagon gets four claws on its slanted flats, or six on its corners with `claw_head(n_claws=6)`: give the count the photo shows. `claw_head(saddle_r=)`: the band's outer radius, so the foot of a cornered fancy cut sits on the round band (the planner passes it when the stone's length runs round the finger). `claw_head(band_w=)`: give the band's width and the light hole keeps 0.8 mm of band each side of it, or is left out **Seen by the lead on 30 December: stays off.** Open: from the side it is a solid folded plate over the whole height of the head; a goldsmith's V claw is a slim wedge, only as wide as its tip needs, narrowing downward (sizes the pool gives: HANDOVER section 8, lips 0.3 to 0.5 mm, rounded corner 0.2 to 0.3 mm; do not cut the seat deeper than a third of the claw, knowledge/expert/gems_settings/settings_prong_bezel.csv SPB-011).
(the planner passes it for a ring's centre head).

## A pierced head
A sheet with windows and a frame of wires look alike in a small picture. Enlarge first (`trace.zoom`). Rounded windows
with filleted corners mean a sheet; round wires crossing mean wires. On rg193 two judges refused thin wires and then
bars for a head that is a sheet.

Windows seen through a head are smaller than the windows themselves: walls, stones and the band hide parts. Outlines
copied from what shows through give a plate that is far too solid.

## Under the head
`final_check`'s under-head band width is read at half the metal's depth. A post's tapering edge, or a prong foot just
outside the post, reads as a band thinner than 0.6 mm. Make the post a square-cornered block wide enough to carry
whatever comes down to the band.

## Two heads on a bypass band (toi et moi, `cad.end_heads`)
Each end of the band finishes in its own head: `claw`, `bezel` (a tube) or `disc` (a cluster in a rim). The two share a
wall, so the ring is one body. The band must be swept with `plan._tube` as here: with `shanks.sweep_path` the heads
come out detached.

```python
from cad import end_heads as EH, plan as P, quality as Q
from cad.types import Assembly, Part

lay = EH.layout(EH.HeadSpec('claw', 'round', 5.0, 5.0), EH.HeadSpec('bezel', 'round', 4.0, 4.0), id_mm=17.32, karat=18)
band = P._tube(EH.strand(lay, {'w': [1.8], 't': [1.5]}), 'd', 0.15)[0]      # band width and thickness at the bottom
asm = Assembly(meta={'intent': {'id_mm': 17.32}})
asm.add(Part('shank', 'shank', band), EH.build('end_a', lay, 0, 18), EH.build('end_b', lay, 1, 18))
metal = P.union(asm)
report = Q.stone_checks(metal, asm.stones(), expected=2)                    # report['pass'], report['problems']
mesh = P.to_mesh(asm)                                                       # Piece.metal
stones = [s.to_export() for s in asm.stones()]                              # Piece.stones
```
