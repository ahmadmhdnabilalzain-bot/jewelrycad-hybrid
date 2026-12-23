# Skill: leaves, feathers and scrolls in layers (`bench.foliage`)

For shapes that are flat-backed blades lying over one another: scalloped feathers, leaves, S and C scrolls with a
rolled edge. Trace each blade's two edges on the photo, root first, and say which lies over which.

```python
from bench import foliage as F

feather = lambda x, layer: F.Blade(left=[(x, 30), (x + 20, 40), (x + 50, 30)],      # photo pixels, root first
                                   right=[(x, 30), (x + 20, 0), (x + 50, 30)], layer=layer, roll_mm=(.25, .25))
left, right = F.rails([(0, 60), (35, 48), (70, 62), (105, 50)], [8, 16, 14, 6])    # a scroll: middle line, widths in px
blades = [feather(0, 0), feather(30, 1), feather(60, 2), F.Blade(left, right, roll_mm=(.3, 0), layer=1)]

metal = F.build(blades, px_per_mm=10, origin_px=(55, 35), style=F.Style(tilt_mm=(0, .6)),
                plate=[(0, 20), (105, 20), (105, 56), (0, 56)])                    # joins what does not touch
print(F.outline_miss(metal, [(20, 0), (50, 0)], 10, (55, 35)))                     # mm from the traced points
```

The result lies in the photo's plane: x right, y up, z to the viewer, mm. Then run `bench.quick_check`, as for any piece.

| To get | Set |
|---|---|
| what lies over what | `Blade(layer=)`; `Style(layer_mm=)` is the step between layers |
| shingles: each tip over the next root | `tilt_mm=(0, .6)` |
| a leaf's section: thick midrib, thin edge, dished face | `cup_mm` below 0, `hollow_mm` |
| a midrib that dies out at the tip | `fade` (share of the length) |
| a pointed tip instead of a square end | `point_mm` (length of the taper), `tip_mm` |
| a round bud or drop | not a blade: `bench.forms.Limb`, then union |
| a sharp midrib; grooves beside it | `ridge_mm`; `flutes`, `flute_mm` |
| a rolled edge, or a wire rim | `Blade(roll_mm=(left, right))` |
| a shadow under an edge | `lip_mm` (the only undercut), `wall_mm` its thickness |

Traps:
- One blade cannot cross itself or curl tighter than it is wide: it is refused. Split it and give the upper part a higher layer.
- `outline_miss` compares the build with your trace, never the trace with the photo. Look at both side by side.
- Heights are your choice; the photo does not give them. Look at a side view.
- It makes flat-backed relief. It does not make domed volume (a head, a bead): use `bench.forms` for that.
- Many heavy masses on a thin back can fail the sign-off's casting-flow check. The test's small field passing
  `castability.analyse` does not mean a piece passes.
- Wrap onto a band by mapping the flat result: `trace.Finger(radius).place(x, y, z)`, with the trace read on
  `trace.unwrap` of the photo.

Tried once on a photo: one wing and one fleur of `scrollband`, wrapped on its band, passed `sign_off`
(`analysis/foliage/scrollband.py`, with round drops from `bench.forms`). Raised relief measured on designer files is
0.4 to 0.65 mm (`techniques.yaml`, `relief.repousse_style`): aim there. Judge depth under `bench.look.raking`, and look
at the polished picture too (`bench.live`):

- `flutes` and a large `roll_mm` read as stripes in polish. For a broad smooth leaf use `flutes=0` and a small roll.
- Trace each blade to its outer edges and build that width: no correction factor. Check with `F.drawn(photo, blades)`.
  A leaf that looks too thin is usually cut into stripes by `flutes` or a large rim, not traced too narrow.
- A shadow under the edge: `lip_mm` with a short `wall_mm` (0.1 and 0.22 on a carving 0.5 mm high).
- A narrow blade gets a shallower midrib and hollow by itself (at most 0.14 of its width).
- Union and merge afterwards with `simplify(1e-4)` at most, never `4e-4`; coarser merging fails the sign-off's facet-turn bar.
- No tool here makes the fine hatching a photo may show inside a leaf (0.05 to 0.1 mm, below the casting floor).

## Flower sprays and branches

- Jewellers build a spray from separate heads on stalks joined to one main stem, often taken apart: a
  [spray brooch 130 mm high with hinged drops](https://collections.vam.ac.uk/item/O115384/brooch-unknown/); roses and carnations,
  some [on springs so they tremble](https://collections.vam.ac.uk/item/O74518/spray-ornament-unknown/).
- Order: the main stem's line, the branches off it, the large heads, then leaves, then buds (judgement).
- A stem thins toward its tip and every join is a swelling, not two sticks crossing; each leaf or head touches metal in
  two places where it can (judgement). Cast springs do not tremble: join rigidly and say so.
