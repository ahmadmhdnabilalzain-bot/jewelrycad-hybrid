# Skill: filigree and borders laid on a tube or bombé

Wire, twisted wire and grain lines soldered on a curved skin. Tools: `bench.skin`, `bench.soldered`, `bench.look`.
Openwork with no skin under it is `scrolls_vines` work (`wires.md`), not this.

![A tube section with twisted-wire edges, grain lines and S-scrolls](pictures/soldered_wire.png)

## Steps from the photo
1. **Fit the camera and the skin first** (`tube(bore_r, section_r)`, or `Skin(profile)` for a bombé). Lines are traced on
   the skin's surface: a wrong skin bends every scroll.
2. **List the lines** on an enlarged photo, outermost first: edges, grain rows, then each scroll. Note each one's kind and
   thickness (measure across the wire; count the turns of a rope, the grains in 5 mm).
3. **Trace** each with `skin.traced(cam, pixels)`: the line's middle, points every 0.3 to 0.7 mm, closer in curls. Behind
   the outline give `skin.line([(s, v), ...])` instead. A repeated scroll is traced once, then shifted and mirrored in (s, v).
4. **Lay and join:**
   ```python
   from bench.soldered import join, lay
   edges = [lay(skin.line([(-10.6, v), (0, v), (10.6, v)]), 0.8, 'twist', run_out_mm=1.2) for v in (-2.85, 2.85)]
   grain = [lay(skin.line([(-10.2, v), (0, v), (10.2, v)]), 0.55, 'grain') for v in (-2.0, 2.0)]
   curls = [lay(skin.traced(cam, px), 0.45) for px in scrolls_px]
   metal = join(skin.section(-11.3, 11.3), [*edges, *grain, *curls])          # manifold3d.Manifold, one body
   ```
5. **Look** with `look.render` from the photo's camera, and `look.raking` for the heights.

## Sizes
| kind | `wire_mm` is | floor | `sink` (default 0.35) | usual |
|---|---|---|---|---|
| `plain` | the wire | 0.25 | 0.2 to 0.6 | scrolls 0.4 to 0.6 |
| `twist` | the pair over all | 0.46 | 0.3 to 0.6 | edges 0.7 to 1.2 |
| `grain` | one bead | 0.4 | 0.2 to 0.6 | rows 0.5 to 0.8 |

The line stands `(1 - sink) x wire_mm` over the skin. A tall, rounded wire in the photo: small sink. Rolled flat: large.
The floor suits wire carried by the body all along; a free-standing scroll is 0.5 (`CHECKLIST` Metal).

## Traps
- A wire end standing proud catches: `run_out_mm` dives it into the skin, or end it against its neighbour.
- Two lines that nearly touch leave a slit under 0.1 mm: overlap them by 0.1 mm or keep 0.4 mm between. `join` refuses a
  sealed hollow, not an open slit: run `bench.crevices` on the result.
- A line running off the section's cut end stays joined and passes `join`. End lines inside the section.
- Heights are along the skin's normal; on a curl tighter than the wire itself the wire folds into itself: open the curl.
- On clay, `lay` takes the line from `clay.trace_line`; `join` then needs the clay as a `manifold3d.Manifold`.
