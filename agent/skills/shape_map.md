# Skill: the shape read from the photo (a guide for depth and form)

A surface normal map and a relative depth map of the visible side, read from the photo by an image model, 1:1 with the
photo's pixels. Use it where the photo hides depth from your eye: animals, faces, figures, petals, domes, leaves,
which part lies over which. Not for plain bands, settings or wires, which you construct.

**Only if the tool `shape_map` is in your tools** (or, in a work session, `JEWELLER_SHAPE_MAP=1` is set). No tool, no
map: shape from the photo and say nothing is missing. Never ask for another view or a new picture.

1. Call `shape_map` once, early (a second call is free). Work session, from the job folder, outside the sandbox:
   `python -m bench.shape_map get photo.png`. Two maps, one to three minutes, about $0.20 to $0.50.
2. **Read the report first.** `normals.use` false: no map at all. `unmirrored`: already turned back, nothing to do.
   `regions`: where it says `not to be used`, the depth there is wrong or unchecked (white in `unusable.png`); the
   normals there are kept but nothing confirms them. There, shape by direction (the colours, the angle in `compare`),
   not by depth.
3. `look` at `shape_map/normal.png`. Light blue faces the camera, pink leans left, teal right, light green up, purple
   down. A sudden change of colour is an edge; a slow one is a round surface. In `depth.png` lighter is nearer.
4. Sculpting with `bench.clay` (if it has `Mass`): trace a mass on the photo and read its height and crest from the map,
   in `build.py`: `m = shape_map.mass_of(shape_map.load('shape_map'), cam, outline_px)`, then
   `clay.Mass(m['outline'], m['height'], m['crest'], m['flank'])`. One dome at a time (a lock, a cheek, a haunch),
   not a whole limb that crosses a gap. "a hollow" or "not enough" means: judge that one from the photo.
5. After building, measure: `run` script `bench.shape_map`, arguments `compare`, `build.py`, `photo.png`. Then `look` at
   `shape_map/compare.png`: your build beside the map, the three worst regions boxed. A correct build still scores a
   median of 8 to 14 degrees (three designer files measured as builds); a region over 30 is worth a hard look. Depth
   error is in mm after the best straight line from map brightness to your depth, so a build stretched evenly in depth
   shows in the angles only.
6. Change what the photo also shows. Where map and photo disagree, the photo wins.

## What it gives

**Direction, and rise or hollow. Never a depth in mm of its own:** the depth picture has no unit, and every millimetre
comes from your camera (`mass_of`) or your build (`compare`). `mass_of` on seven masses traced on real photos: 3 gave a
rise, within 0.3 mm of the designer's file; 3 were called a hollow, as the file itself was; 1 disagreed.

## What it cannot know

- Anything nobody sees: backs, insides, far sides. Those stay your decision, marked as assumed.
- Millimetres. Sizes come from your camera and the order (`measuring.md`).
- Counts, stones, openings and the outline: from the photo only. A map may lose fine beads or an engraved line, or
  turn a line into a hole.
- It is no proof. It can be wrong with every check passed, and a low error does not make the piece right. Where parts
  overlap (a paw over a body) the depth check often flags depth that is in fact right: then go by the normals.
- Thin engraved lines and tiny detail score high angle errors even on a correct build. It never replaces `coarse_look`, `bench_look` or the sign-off.

## Stored maps (for tests, no call to Google)

rg193 and rg230 only, as they came: `analysis/audit_2026-12-23/nano_banana/normal_<piece>.png` and `depth_<piece>.png`.
`maps = shape_map.check(Image.open(normal), Image.open(depth), mask)`, `mask` being the cut photo's alpha; the result
goes into `mass_of` and `compare` as it is (rg193's mirrored map is turned back there). Maps of other pieces are not in
git: the repository is public.
