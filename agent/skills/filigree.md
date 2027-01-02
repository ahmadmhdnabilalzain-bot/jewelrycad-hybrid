# Skill: filigree, lattices, rope and bead wire, granules

Tools: `bench.patterns` (panels, lattices, openings), `bench.strands` (twisted, beaded, granules), `bench.wires.solid`.
Traced scrolls inside a frame stay `wires.Wire` (`skills/wires.md`); this page is for what repeats.

1. **Choose the chart.** Bangle or band wall: `trace.Finger(radius of the wire's middle)`. Flat plate: `trace.Flat()`.
   Domed earring or bead half: `patterns.Dome(radius)`; s and v are mm of arc from its top.
2. **Read the frame first.** The outline and each hole are the metal's outer edges; the frame wire is laid inside them.
   A wall that goes all the way round is `round_wall`, never a rectangle: only then are the ends one place.
3. **Count the repeats on the photo**, do not measure one cell: `cell` = the length of ten cells / 10. On a whole turn the
   cell is changed a little so that the count is whole; compare the count again after building.
4. **Gauges** (CONVENTIONS §4, in `engine/lattice.py`): infill 0.28, frame 0.62, heavy rim 1.2 to 1.7. Infill from 0.25.
   Do not thicken it to be safe: that closes the openings and loses the design.
5. **Build**
   ```python
   panel = Panel('plate', Flat(), outline, (drain(0, 0, 3),))
   metal = wires.solid(panel.chart, [*panel.frame_wires(), *lattice(panel, 2.8, 'flower_of_life')], step=.05)
   check_openings(metal, panel.chart)
   ```
   Patterns: flower_of_life, hex, diamond, grid, scales.
6. **Small openings.** Slivers at the frame are closed with a web on purpose; say so in the notes. When the pattern's own
   openings come out under 0.4 mm it is refused: the cell or the wire was read wrong. Flower of life needs 2.8 mm at 0.28.
7. **Rope or beads as the frame:** put `Twisted` or `Beaded` on `panel.rings` with `smooth=None` in place of
   `frame_wires()`, as wide as `panel.frame`. Round the corners of the outline first. Rope from 0.46 mm over all (its
   strands are 0.25), beads from 0.4 mm; finer beads are rolled by hand after casting.
8. **Granules** sit on metal: `granules(name, places, on=height of that metal)` sinks them 0.1 mm. One that misses its
   wire is refused as a loose body, with its place.
9. **Hollows.** A sealed one is refused with its place: open a `drain` (0.8 mm, the least a vent may be) in the panel that closes it. A closed cavity printed in resin takes 2.0 mm vents, two of them, where the face allows (metals_casting vs.hollow_link_vents).
10. **Look** at both sides, at the back where a wall closes, and along the frame. Then `checklist.sign_off`.

What the opening check does not see: a plate close behind an opening, and openings that do not cross the chart's surface.

## Mistakes already made (scrollband)

- Carved acanthus is not wire work. Traced wires give the layout and the scrolls, not veined, cupped, pointed leaves:
  plan such leaves as sculpted relief (`figures.md`, `relief`) and say so before building.
- Mirrored wires that meet tangentially leave sealed pinholes. Under `wires.PINHOLE` they are filled; over it, look for
  the element of the photo that fills the place (there it was the fleur's centre stem).
- A blade tip under 0.45 mm fails the finish check.
- Exact bands and rails are CAD (`manifold3d` revolve) joined to the field's wires, never a distance field: its rails
  came out faceted.

## Pierced sheet (CB19)

- A honeycomb cut through a sheet is `bench.pierced` (exact CAD), not a distance field: its plates alone failed the
  finish check from the field. Press it into a `Pillow` when the rim turns dark on the photo.
- A collet needs a solid disc wider than the collet itself, or its wall crosses the cell walls at shallow angles.
- Read `machines` in `sign_off.json`, not only `castable`: CB19 is castable with a 0.15 mm spot at the rim.
- A judge read the plain cut sheet as laser-cut. Hand-textured lace (tulle) needs relief on the webs: not built yet.

## Diamond-cut openwork (CB11: 3 of 3 judges "same piece" in the sixth round)

What judges read first on a cut lattice is the cut itself, after the arms and the outline.

- Strands: two crossing families that pass over and under, not a flat sheet pierced with holes.
- Cuts that failed: long straight flutes (read as horizontal stripes), short flat polygons (read as chips or rubble),
  random facets (read as crumpled foil).
- Cuts that passed: long lenses tapering at both ends, hollow ground so each shades as a gradient, laid as rows that
  turn one way and then the other from strut to strut. Measure about a dozen cuts on the photo (width, length, angle to
  the row, scatter) and lay them with those numbers; do not trace them one by one.
- A pointed end keeps its thick polished point. Notching the rim with the cuts blunted it.
- Judges vary: ask three fresh ones each round and keep the earlier round's files, so a round that goes backwards can
  be dropped.
