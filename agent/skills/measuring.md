# Skill: measuring a photo

Tools: `bench.camera`, `bench.flat_camera`, `bench.link_cameras`, `bench.twin_depth`, `bench.snap`, `bench.measure`, `bench.edges`, `bench.lens`. Fit the camera once, on the
cut-out photo (with alpha), save it, and measure everything through it. A number from a photo has no depth of its own:
1 % error in the distance of the chart is 1 % error in the size.

## 1. Camera of a ring

1. `camera.fit_ring` with `ignore` boxes round everything that is not plain band.
2. No finger hole in the outline, or a head or object over part of it: click the band's edges on a zoom.
   `inner_px`: 6 to 15 points on the near rim of the hole (never the far rim seen through it). `outer_px`: points on the
   band's outside against the background, never on a head or ornament. Spread them as far round as the band is seen.
3. Seen nearly side-on (over 86 degrees): give `thickness_mm` too, or ask for another photo. Without it the size can be
   7 % wrong at an overlap of 0.995.
4. Accept only with `overlap` >= 0.95, a small `head_lean_deg` and `click_miss_mm` under about 0.3, then look at
   `camera.band_over(photo, cam, bore)`. A first reading under 0.95 raises; `accept_low=True` returns it to look at.
5. Flared shanks and signets usually fail. Do not trace through such a camera.
6. **Then `camera.refine` on the first coarse build** (or the clay): it turns, shifts and also finds how far away the lens
   was, in seconds. It is needed for every piece with a tall head: from a lens taken too far away a head looks up to 14 % too
   small on its band, and a true build is read as "wrong proportions". Trace again through the result, or measure what moved.
7. The fitted band width reads low (8 to 13 % on two photos). It is not the width to build.

## 2. Camera of a flat piece

1. Pick the largest, least covered round stone or rim whose diameter is ordered or known.
2. Lens first: `f = flat_camera.lens_from_photo(original)` reads the file's EXIF (before any cut-out or crop; None: the
   file does not say). Pass `focal_px=f` always. Without it depth is read wrong by about 0.7 % per mm (phone at 150 mm).
3. `flat_camera.camera_from_stone(photo.size, clicks, stone_mm, focal_px=f, nearer_px=...)`. The edge whose side wall you
   can see is the nearer one. Both tilt readings come back: overlay them.
4. No round stone of known size: `camera_from_length(photo.size, [a, b], mm, focal_px=f, tilt_deg=...)`. The tilt comes
   from `tilts_from_round(photo.size, clicks, f)[0]`, clicks round anything round that lies in the face (a seat, a jump
   ring), of any size. Left out, the piece is read square on: 30 degrees of tip then costs 13 % down the tip.
5. Always pass `check=([c, d], mm2)`, a second known length in another direction, where there is one.
6. **Read the error**: `cam.band['scale_error_pct']`, `flat_camera.mm_error(cam, length)`, `band['check_mm']`. Over 3 %,
   find a larger reference or a second photo before building to those millimetres. A flexible piece (chain, bracelet)
   that does not lie flat needs one camera per link (`bench.link_cameras`, below): the error says nothing of that. The sign-off prints the error
   (`Piece.camera`) and warns over 3 % where no second length bore it out.

## Camera of a chain or bracelet that does not lie flat

(worn, piled or draped; one that lies flat is a flat piece, section 2.) `bench.link_cameras.fit_links`: one lens, a pose
per link, neighbours meeting at their pins. It returns `camera` and `poses` for `Piece`.

1. Per link, in order along the chain, none left out: 4 or more points of its shape (its casting's own coordinates), its
   two pins (`closed=True` where the last link meets the first: a bangle's halves, a fastened bracelet), and the same points clicked on the photo. Not all points in one plane: take one off the link's face (a piece that lies flat as
   a whole is read with `camera_from_length`, section 2).
2. **No scale in the photo: use the order's length** (`length_mm=`, `count=` links in that length), **never a guess.**
   One known stone does where there is no length (`stone=`). A wrong length scales the whole piece and nothing here sees it.
3. `focal_px=flat_camera.lens_from_photo(original)`. Without it, synthetic chains came out up to 10 deg and 2.5 mm off;
   with it and 6 clicks of 2 px error, under 6 deg and 1.3 mm.
   Where the order's length and count disagree by over 5 % with the links as drawn (mm), a stated stone or the links
   seen, `fit.questions` holds the question for the customer, and the sign-off prints it. Ask it.
4. A joint open, or a link's clicks missed, by over 0.5 mm raises: fix the order, the shape or the clicks. Look over the
   photo at every link named in `unsure`.
5. Poses are per casting, in the order `Piece.poses` says (by the casting's middle), not the chain's.

## Depth from one photo of a piece that repeats itself

A mirror-symmetric piece photographed from the side of its middle, or equal parts round an axis, shows itself from
several directions: `bench.twin_depth.solve` gives each marked place in mm with its own error. Do not write "one photo
does not show depth" before trying it.

1. The lens must be known (`lens_from_photo`, a camera from `camera_from_stone` or `camera_from_length`).
2. Mark 10 places or more and their twins, spread wide: `solve(cam, marks, mirror=True)` (marks n x 2 x 2), or
   `turns=6` for six repeats (n x 6 x 2, NaN where hidden).
3. A round stone in the face gives its tilt: pass that camera and `face=True`. On small pieces this is what makes it work.
4. **Use it for large forms only (100 mm and up, flat parts with sharp corners). It does not measure a 20 to 50 mm piece
   from picks by eye.** Read `error_mm`, per place; straight on, it refuses.

| measured on renders of designer files, two angles each | picks by eye | depth error | after `twin_match` |
|---|---|---|---|
| leaf set, 126 mm (twins across the set) | right, 0.4 to 0.8 mm apart | 1.4 and 2.8 mm | 0.37 and 0.45 mm (still refused at 0.5) |
| lattice ring 27 mm, filigree bangle 62 mm, swirl flower 42 mm (repeats) | wrong partner, 2 to 9 mm apart | 6 to 11 mm, refused | nearly every pair dropped, no result |

   With points computed from the 3D shape instead (no picking) it reads 0.1 to 0.6 mm: the geometry is sound, the picking
   is not. No run on a real photo.
5. `bench.twin_match.refine(photo, marks, mirror=True)` moves the second pick onto the place of the first and drops poor
   pairs (`kept`). Trust its dropping more than its moving: given the right twin and a pick 4 px off, it lands within 2 px
   on flat leaves and a swirl about half the time, and on a ring or bangle hardly ever. On a repeating lattice it can
   keep a wrong neighbour (it kept one, 14 mm out, in each bangle view).
6. It cannot see an asymmetry that moves a twin along the line it is already seen on (mostly sideways): it reads as
   depth. Check two places whose depth you know to be equal.

**Warning: a wrong twin can pass unnoticed.** A mismatch or a real asymmetry along the line a twin is seen on (mostly
sideways) is read as depth: the clicks still fit (misses 0.16 mm in the run above, with picks 1 mm apart on the metal) and
`error_mm` does not include it. To notice: mark two places you know stand equally high and compare them; give a known
length (`known=`) between two places and see that a third agrees; drop one pair at a time and look for a height that
jumps; best, a second photo from another angle. Pick corners and stone centres, not soft tips.

Into a build: `depth:` in `elements.yaml` (`bench.twin_form`, [start](start.md)).

## 3. Wire widths

1. `snap.snap_all(photo, cam, chart, {'A': pixels, ...})`, then `snap.picture(photo, result)`: red marks on the edges.
2. Trace every wire that runs within 0.6 mm of another, on the photo the camera was fitted on.
3. Only edges against background are read. Metal on metal (joints, crossings, wire on band) comes back unread, not zero:
   take the width from the read stretches.
4. A pixel trace is taken as a round wire; pass `height_ratio` (height / width) for another section.

## 4. Stones

1. Click 8 points evenly round the girdle (5 at least, over more than half of it).
2. `measure.measure_stone(cam, clicks, on=trace.Finger(r))` or `on=trace.Flat(z)`, at the girdle's height.
   `colourless=False` for coloured stones; `shape=` and clicks on corners and tips for fancy cuts.
3. Clicks on a bezel's outer rim: pass `wall_mm`. An inner lip hides the girdle, so that reading is small.
4. Draw the seat direction (`best.normal`) on the photo. If it is wrong or `ambiguous` is set, take `readings[1]`.
5. Write `raw_mm` beside the snapped `size_mm`.

## 5. What the build still misses

1. `edges.compare(photo, cam, metal, gems)`, then look at the picture. Red: in the photo, not in the build. Blue: in the
   build, not in the photo.
2. Check every line on a zoom of the photo: a missing wire or hole, a misplaced trace, or only a reflection.
3. Red and blue side by side: the element is there but placed or sized wrong. Move it, do not add one.
4. No red does not prove nothing is missing: gold lying on gold is too faint to be asked for. Also look at the render.
5. Compare before and after a change: which lines appeared or went says more than the score.

## 6. Memory of a run

Measure the whole process tree while it runs (add up `/proc/<pid>/smaps_rollup` Pss of the run and its children):
`ru_maxrss` of the script leaves out Blender and other child processes. On hand-built signets sign-off and pictures each
took about 3 to 4 GB; on a brooch of 1.5 million faces the sign-off took 7.8 GB and the pictures 3.3. Run one heavy stage
at a time, each in a process of its own.

## 7. How sure a size is from one front photo

- **Only ratios are sure** (opening to outside, stone to band), and only across the picture. Say ±5 % at best, and nothing about depth or the back.
- **Millimetres need one known size:** an ordered inner diameter, ring size, chain or stone. Without one, every size is a guess; say so in the plan.
- **Never read the opening or the width by eye or off a grey-background picture.** Cut the piece out, fit it (§1, §2), draw the fitted circle back on the photo and look. Readers who skipped this differed by 13 % on one bangle (brief 23 trial, 2026-12-22).
- **A given size is only as good as its rounding:** a museum's or customer's .75 x .81 x 1 inch is in sixteenths, so each may be off 0.8 mm either way. Match the proportions first; ask before forcing a piece to a rounded number.
- **Check a second ratio** that did not set the scale (tube width to opening, stone to band). If the two disagree by over 5 %, measure again before building.
- **Ask the customer:** the inner diameter or ring size, the outside width or height, one thickness, and the weight they expect; ask for a side photo when depth matters.

## 8. A photo that still has its background

`uv run python engine/bench/cutout.py photo.jpg cut.png` (seconds, no model). Then **look at `cut_overlay.png`, zoomed**,
before fitting anything: green line on the photo, what was cut on magenta. A clean run can still be wrong.

- Plain background (paper, cloth, sweep, black): soft shadows go, the finger hole stays open. A frame that is not plain,
  or an outline that runs over smooth picture, is refused.
- Hard cast shadow or glare, gold on grey or white: add `--coloured`. It loses white or banded stones, silver and black
  patina on the outline; small dark wedges of shadow can still stay between wires.
- A glow or reflection came along: raise `--level`. Dim parts missing: lower it, or `--shadow off`.
- Also check: highlights bitten out of the metal, pale stones gone, out-of-focus parts, a second object.
- Refused or still wrong: `engine/preprocess.py photo.jpg cut.png` (a matting model; downloads about 1 GB once).

## 9. The lens of a photo that gets softer with depth

Only for a photo whose far side is plainly softer than its near side (a bracelet, a ring close up). Everything else stays sharp.

1. Finish the camera and a first build first: the fit takes the depth of every edge from the build, so a wrong camera or a
   build turned to the wrong side gives a wrong lens.
2. `found = look.fit_lens(photo, piece, out_dir)`, then `print(found)`: the distance in focus and the opening in mm with their
   errors, how many px the fit is off, and the blur read and fitted at each depth. For the judge's pictures use
   `judging.pack(.., fit_lens=True)`, which does this itself.
3. How it reads: at each of 10 depths it compares the photo's edges with the bench's own sharp picture, softened step by step.
   Only places beside an edge of the build's metal count; reflections, stones, the cut-out's outline and jumps in depth do not.
4. How good it is: on test photos with a known lens, in another light, the opening came back within 16 % and the focus within
   3 mm of 55 mm depth. The test allows 25 % and 8 % of the depth. The mm hold only with the camera they were fitted with.
5. `NoLens` says why: sharp, soft all over, too flat, too few edges, or depths that do not agree on one lens. The last is
   often the build's fault: relief it lacks reads as blur (copies of a filigree ring melted 0.08 and 0.12 mm asked for twice the
   true opening and are refused). A smooth band shows too little even when it is blurred
   (a signet with 9 px of blur at the back was refused). Keep the sharp picture then; never choose a lens by eye.
6. Look at the photo and the picture side by side. "Even softness" is what the photo has at every depth (a small or enlarged
   file). It is reported and not drawn. A shop's cut-out keeps a hard outline where the picture's is soft: that is scissors.
