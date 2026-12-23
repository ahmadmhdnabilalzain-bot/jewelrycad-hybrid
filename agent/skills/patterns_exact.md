# Skill: exact patterns: knots, plaits, interlace, rope, star and strap geometry, meander, rosette, scroll, spiral, granules

A pattern that must close is **counted and calculated before it is built**, then counted again on the STL. A wrong
count reads as a fault at once, however fine the surface. The photo gives the counts; this page says which close.

Grades: **A** number theory or a textbook, checked here by computing or by a built test; **B** a maker's sheet;
**C** our judgement (a range). Build sizes of wire: [filigree](filigree.md) and `analysis/CONVENTIONS.md` section 4.

## Read the counts off the photo

1. **n, strands side by side:** cut the band with an imaginary line straight across and count the strands it passes (A).
2. **B, bights:** the outward loops along **one** edge. On a ring only part shows: measure the pitch `p` (mm between two
   neighbouring bights, on the part that faces the camera), then `B = round(C / p)` with `C` from the next section (A).
3. **Follow one cord** with a coloured line through five crossings and write over (o) or under (u): a true weave reads
   o u o u o. Two the same in a row is a knot's own feature or a misread: enlarge and read again (A).
4. **Family:** strands that leave the band and return at the other edge = plait; round strands lying at a slant, all
   one way = twisted rope; a flat ground with loops = interlace; straight bent lines = key or strapwork (C).

## Round a ring or bangle with no seam

- **When:** any repeat on a closed band, hoop or rim.
- **Do:** `C = π x (bore + 2 x h)`, h = height of the pattern's middle over the bore. `N = round(C / pitch)`, then
  `pitch = C / N`. Never cut a unit; never leave the remainder at the back.
- **Numbers (A):** US 7 (bore 17.35) with h 0.9 gives C 60.16 mm; a 62 mm bangle with h 2: C 207.35 mm. The outer face
  is longer than the inner by `2π x` wall, so draw the pattern at h, not at the bore.
- **Fit:** the pitch after rounding within 5% of the photo's (C). Further off, the bore or the pitch was misread.
- **Then redo the cord count**, since N changed.
- **Check it before building:** `wires.closes('plait' | 'rope' | 'star', strands, count, cords=1, around_mm=C)` refuses a
  count that does not close and names the nearest that do. Turk's head counts as a plait; a star is `closes('star', n, k)`.
- **Mistake:** pattern drawn flat and bent round, leaving half a unit. **Mend:** rebuild from the angle `360/N`.
- **Code:** `wires.Wire` on `trace.Finger(r)` (s mm round, v mm across); `bench.strands` and `bench.patterns` round the
  count by themselves on a closed line.

## Plaits and braids on a closed band

- **When:** 3 or more strands crossing, going from edge to edge (Celtic ring, braided bangle, basket band).
- **Which counts close (A, computed for n 2 to 8, built and counted for n 3):** the number of separate cords is
  **gcd(n, B)**. The band looks the same whatever it is; only the count of cords changes.

| strands n | one single cord when B is | splits into n separate cords when B is |
|---|---|---|
| 3 | not a multiple of 3: 8, 10, 11, 13 | 9, 12, 15 |
| 4 | odd: 9, 11, 13 | a multiple of 4: 8, 12, 16 (2 cords for 10, 14) |
| 5 | not a multiple of 5 | 10, 15, 20 |

- **Over and under (A):** along each cord they alternate, round the joint too. With bights counted on both edges equal,
  it works out by itself; a plait with a bight more on one edge than the other does not close.
- **Rise at a crossing:** the two middles differ in height by `d - overlap`, d = strand diameter, overlap 0.1 mm
  (`design_grammar/grammar.yaml` weld sink, A). Over all, the weave is about `2d - 0.1` high: the band needs that.
- **Three strands as paths (A, built):** across `v = 1.05d x sin(φ)`, up `a x sin(2φ)`, `a = (d - 0.1) / 1.732`,
  `φ = 2π x (B/3 x turn + c/3)`, turn 0 to 1 per lap; strand c = 0, 1, 2 (when 3 does not divide B, one path of 3 laps).
- **Gaps:** two neighbouring strands either **overlap 0.1 mm or more, or stand 0.4 mm or more apart**
  (`bench.patterns.HOLE_MIN`). Anything between fills unevenly in casting (B, the engine's own floor).
- **Mistake:** strands meeting in one flat ribbon with grooves (no over and under). **Mend:** build each strand as its
  own path with its own `lift`.

## Twisted rope and Turk's head

- **Rope on a closed line (A):** n strands whose section turns by `k/n` of a full turn once round give
  **gcd(n, k)** separate strands. Either way the join is invisible only for a whole k. `strands.Twisted` rounds to whole
  turns. Two strands, turns about one in 3 x the rope's diameter (`bench.strands.TWIST`); 2.5 to 4 by the photo (C).
- **Two ropes side by side (C):** twist them opposite ways when the photo shows a chevron; same way reads as slanting
  stripes. Count the slant on the photo, do not assume.
- **Turk's head (A):** a woven cylinder with `L` leads (strands across) and `B` bights is one cord only when
  **gcd(L, B) = 1** (3 leads 4 or 5 bights; 4 leads 3 or 5; 5 leads 4 or 6). Same rule as the plait above.
- **Mistake:** a rope modelled as a smooth tube with slanted grooves: the crest line stays a flat circle. **Mend:** two
  real strands, `Twisted`, at least 0.46 mm over all.

## Interlace in a panel (knotwork filling a plate, pendant, signet)

- **When:** a rectangle or a long border woven all round, no open ends.
- **Which counts close (A, computed to 8 x 8):** with `W` bights along the top and `H` along a side, the plain weave is
  **gcd(W, H)** cords: 2 x 2 is two linked rings, 2 x 3 one cord, 3 x 3 three, 4 x 6 two.
- **Breaks:** the gaps and pointed corners that make a knot are places where one crossing is replaced by two turns.
  Each changes the cord count by at most one. Recount by tracing after placing them; keep them mirrored as the photo does.
- **Meeting the border:** a cord turns with a round or pointed bight and runs alongside the frame, overlapping it
  0.1 mm, or stays 0.4 mm clear. A cord never stops at the frame.
- **Round a circle:** the same grid bent into a ring of B repeats; B from the photo, then gcd with the strand count.
- **Grid first:** draw the lattice of crossing points at equal pitch, then the cords at 45° through it (A). Free-hand
  curves drift and crossings bunch.
- **Mistake:** three cords through one point. It cannot be woven over and under. **Mend:** move them into three
  crossings (the photo shows them when enlarged).

## Star and strap geometry (Islamic, Mudéjar, Deco fans of lines)

- **One line or several (A):** the star `{n/k}` (join every k-th of n points) is one unbroken strap when
  **gcd(n, k) = 1**, else gcd(n, k) polygons laid over each other: 8/2 is two squares, 8/3 one line, 12/4 three
  triangles, 10/4 two pentagons.
- **What repeats in a flat field (A, crystallographic restriction):** a pattern that repeats by sliding can have only
  2, 3, 4 or 6-fold centres. 8-point stars sit on a square grid, 6 and 12 on a triangular grid. A 5 or 10-fold star
  can be a centre piece but not tile alone: give it its own frame.
- **Weave (A):** where every crossing is of two straps, the whole drawing can always be woven alternately over and
  under. Walk each strap once; a contradiction means a crossing was missed or three straps meet.
- **Sizes (C):** strap width 1/8 to 1/5 of the star's radius; a raised strap 0.3 to 0.6 high over its ground; openings
  0.4 mm at least, ground plate 0.8 mm (CONVENTIONS section 4 floors).
- **Build:** exact CAD from the construction circle: points at `360/n` degrees, lines extended to their meeting, then
  offset to the strap width (`bench.flat_plate`, `bench.pierced`). Never trace each line by eye.
- **Mistake:** star points of unequal angle, straps of changing width. **Mend:** build one sector of `360/n`, rotate.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Meander (Greek key) and other bent-line bands

- **Grid (C):** one module `m` = line width = gap; a simple key is 5 m high between its two rails, one unit 5 to 7 m
  long, all turns 90°. Read the units on the photo and count modules in one.
- **Cast floor:** m 0.4 mm or more (gap), line raised 0.3 to 0.6 mm (C). So the band is at least 2.0 mm wide inside
  its rails: under that, ask for a wider band or say the key will close up.
- **Round a ring:** N whole units (seam rule). The key faces one way all round; it does not mirror at the back.
- **Mistake:** rounded corners, unit cut at the join, gap narrower than line. **Mend:** draw on the module grid.

## Rosettes, scrolls, spirals, waves

- **Rosette (A):** n petals at exactly `360/n`; a petal's widest width at radius r is under `2 r sin(180/n)` or the
  neighbours overlap (say which lies on top, the same all round). Count the petals on the clearest half and mirror.
- **Six-circle rosette (A):** circles of one radius stepped round by that radius close after exactly six; five or seven
  do not. `bench.patterns` flower_of_life.
- **Scroll (C):** the curve tightens steadily to the end; turns 1 to 2; leaves its stem along the tangent; ends in a
  ball 1.3 to 1.8 x the wire or a taper no thinner than the wire floor. A mirrored pair is one curve reflected.
- **Spiral (A shape, C numbers):** equal gaps = `r = r0 + pitch x turns` (coiled wire); gaps that grow = a shell or a
  vine. Coil: pitch `d - 0.1` (fused) or `d + 0.4` (open), nothing between.
- **Running wave or spiral border:** N whole units, each the same curve, joined tangent to tangent.

## Granules in rows, rings, triangles

- **Sizes:** 0.4 mm at least, 0.6 the engine's default, each sunk 0.1 (`techniques.yaml` granulation, A: designers'
  files). Ancient grains of 0.14 to 0.25 do not cast: say the field is read coarser.
- **Ring of grains (A):** round a centre at radius R, at most `floor(π / asin(d / 2R))` grains of diameter d: 15 at
  R 1.5, d 0.6; 31 at R 3; 39 at R 5, d 0.8. Take the photo's count; if it is over this, d or R was misread.
- **Field:** hexagonal packing, pitch 1.05 d, rows offset half a pitch. **Triangle:** rows 1, 2, 3 ... = 3, 6, 10, 15
  grains; a **pyramid** of three grains with one on top is 4 (A). Keep every row count the photo shows.
- **Code:** `bench.strands.granules(name, places, on=height)`; a grain that misses metal is refused.
- **Mistake:** grains floating, merged into a paste, or of mixed size by accident.

## Count it again on the STL (the sign-off)

Cast a ray from outside towards the ring's axis (+Y) just beyond the strands' middle line at the edge, all round, and
count the runs that hit: that is B on each edge (run on a built 3-strand band it gave 10 for 10 and 9 for 9).

```python
def bights(mesh, v, r_out, rays=1440):        # v: mm along the finger, at amplitude + 0.3 d
    th = np.linspace(0, 2 * np.pi, rays, endpoint=False)
    d = np.stack([np.sin(th), np.zeros_like(th), np.cos(th)], 1)
    loc, i, _ = mesh.ray.intersects_location(d * r_out + [0, v, 0], -d, multiple_hits=True)
    hit = np.zeros(rays, bool)
    hit[i[np.sum(loc * d[i], 1) > 0]] = True   # this side of the axis only
    return int(np.sum(hit & ~np.roll(hit, 1)))
```

Flat panels and stars: render flat on (`bench.look`) and count bights, points and petals beside the photo; open holes
with `bench.patterns.check_openings`. Write n, B, gcd and both counts in the notes. Worked examples:
[world patterns](../examples/world_patterns.md).
