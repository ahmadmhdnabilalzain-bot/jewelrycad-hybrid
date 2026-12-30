# Skill: a shank drawn freely

Tool: `bench.rail` (a CAD seat's ring rail and profile placer with a two-rail sweep). One call gives one closed band.

Use it when the photo's shank changes its profile, width, height or line round the finger in ways the fixed families of
`engine/cad/shanks.py` do not have. A plain, split, bypass or coiled shank is theirs; a signet is `bench.signet`.

```python
from bench import rail

# degrees round the finger: 0 the head (+Z), 90 towards +X, 180 the palm
metal = rail.ring(18.1, {
    0: rail.section('knife', 5.0, 2.8),                       # flat, d, knife, comfort, flat_court: width, thickness
    60: rail.section('d', 3.4, 2.0, shift=0.8),               # shift: the rail runs 0.8 mm along the finger here
    180: rail.section('comfort', 2.4, 1.6),
    300: rail.section('d', 3.4, 2.0, shift=-0.8),
})
metal.export('shank.stl')

# a section of your own: points (y along the finger, h up from the finger hole), h = 0 on the finger
grooved = [(-2, 0), (2, 0), (2.2, 1.0), (.8, 1.8), (0, 1.2), (-.8, 1.8), (-2.2, 1.0)]
rail.ring(18.1, {0: grooved, 180: rail.section('d', 2.0, 1.3)}).export('grooved.stl')
```

- **The finger hole is exact** at every angle: h = 0 is the ID, and nothing goes under it.
- **A section given is cut exactly there**; between two, every point moves from one to the other with no overshoot.
  Put a section wherever the photo's outline turns; where it must stay the same, give the same section at both ends.
- Read widths and the line along the finger off the top view, thickness off the side view.
- Sizes: ID 15.7 to 22.2 mm, sections 1 to 15 wide and 1 to 6 thick, at least 1 degree apart. Refused, with the angle:
  a section that crosses itself or leaves the finger, a rail that slants until the band is under 1 mm across.
- It checks no more than that: a deep groove of your own can leave metal under the floor. `quick_check`, then the
  sign-off, as for every part. Head, stones and seats go on after.
