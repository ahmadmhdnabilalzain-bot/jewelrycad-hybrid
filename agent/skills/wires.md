# Skill: scrolls, vines and openwork from a photo

Tools: `bench.trace`, `bench.wires`, `bench.look`. Worked example: `agent/examples/wires_ring.py`
(band and scrolls, both weights, signed by its test).

1. **List the wires** on an enlarged photo and give each a letter. A wire runs from joint to tip; a new wire starts where
   a line leaves another. Note which passes over which.
2. **Find the radius (or height) of the wires' middle.** Look where a wire crosses the band: on top of it, level with it,
   or below? The outline hardly changes with this number, so the crossing decides it. Metal riding on a band has its
   middle at band thickness + 0.4 to 0.5 of the wire's height.
3. **Trace the middle line** of each wire, points every 0.3 to 0.7 mm, closer in tight curls. Where the surface turns away
   from the lens, trace on the photo's own pixels (`trace.zoom`), not on the unwrapped picture: a thin highlight there is
   an edge, not a middle. Joined wires share the exact joint point.
4. **Check with `look.wires_over`.** Both red lines must run on the wire's real edges, all the way. A trace that only
   follows the general direction gives a lookalike.
5. **Ends.** A free end closes in a round tip or a ball, tied to its own coil if the gap is under 0.4 mm. An end that joins
   the band starts inside the band and rises out of it over 1 to 2 mm (`lift`), it does not stop on the surface.
6. **Section.** Round wire looks round because of its highlight: `width` close to `height`. Flat rolled wire: height about
   0.6 of the width. Tapering tendrils: one width per point, never under the casting floor at the tip.
7. **Fillet** 0.10 to 0.15 mm at joints for wires of 0.6 to 0.9 mm. More looks melted, less leaves a crack line.
8. **Carving is not wire.** Where the photo shows a sharp line along a leaf (midrib, spine), lay `wires.crest(name,
   points, width, height, lift)` on the blade, take the solid's `fillet` down to 0.04 and build at `step=.04`. On
   scrollband that took edge crispness from 0.65 to 0.88 with the sign-off green. Under 0.04 the surface check fails, and
   so does a ridge on a coarser grid. One wire that must join more sharply than the rest: `Wire(.., fillet=..)`.
   A hard edge on sculpted clay: `clay.raise_` (profile 'v'), `carve` 'step' or `sharpen` along the traced line.

Mistakes already made: scroll sunk into the band after "improving" the outline (step 2), a vine's end stuck out in front of
the band (step 5), a wire traced on its edge at the far side (step 3), scrolls cut off by the grid (now automatic).

## A tapered round wire through points in space (`bench.links.tapered_wire`)
`tapered_wire(points, (d0, d1))`, or one diameter per point; `closed=True` for a loop. It is one `rods.Rod` on its own,
with the 0.5 mm floor checked (`floor=.25` for filigree). Where it joins other bars, give them all to one `rods.solid`;
where it flows into carved metal, use `forms.Limb`. Test: `engine/bench/test_links.py`.
