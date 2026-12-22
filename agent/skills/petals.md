# Skill: petals and leaves with a polished rim round a pavé field

Tools: `bench.trays`, `bench.camera`, `bench.look`. Worked example: the plain petal in `engine/bench/test_trays.py`.

For petals with edges as crisp as a cut line. A grid (`clay`, `forms`) rounds them; a tray is an exact skin. Soft or ruffled
petals stay with [sculpting](sculpting.md).

1. **Count the petals on the enlarged photo** and letter them, front layer first. Do not take the count from the order's words.
2. **Trace each rim's crest**, both sides from base to tip, on the photo's own pixels. The visible outer wall is not the crest.
3. **Lay.** One plane per petal (from the clay, or from which wall the photo shows), then carry the traced pixels onto it along
   the camera's rays. A petal moved along the line of sight must be read again at its new depth.
4. **One petal first**, rendered large beside the photo: rim width, depth of the field, height of the wall, tip in one ridge.
   A petal is a bowl, not a slab: `dome` below 0 dishes the field, `belly` lowers the underside under it, so the wall at the
   rim stays low and stones in the middle still have metal behind them. `bend` arches the whole blade. Look at it from the side.
5. **The family**, then every pair: `min_gap` and shared volume. Two layers touch only where they are joined on purpose.
6. **Whatever passes behind a petal** (stem, leaf, hub) is cut with `tray.room(gap, height)`; whatever joins it from below is
   cut with `tray.above(height, over)`, so that nothing comes through the field.
7. **Prove the field is clean**: `tray.above(0.3) ^ metal` is empty outside the hidden base. `tray.field(along, across)` gives
   the place and normal for each stone.

8. **Pavé in a tray**: the region is the tray's own sunk floor (inside the rim's foot, level with the field), not a `clay.Patch`,
   which takes in the rim's flank and sets stones on it. Pick the clicks on that one part's clay: on the whole piece a click
   near a rim lands on the petal in front. Where the tool finds too little metal behind a seat, raise `wall` and `belly`; the
   rim keeps the photo's width.
9. **A midrib grows, it is not laid on.** Loft it along the leaf's arched field (`tray._lift`), a round ridge with a shallow
   flute each side, its edge a small clear step over the field: a grazing edge tears. The stalk sinks into the ridge it
   becomes; ended on top of the leaf it is a stump. Keep the stone-free strip beside it as narrow as the photo's: judges name
   bare metal there first.

Mistakes already made: a curved stem bowed up through two petals and the front view hid it (step 5 with every stem in the
list, not only the petals); a flared wall cut square at the tip (now mitred); pins running 0.02 mm beside a rounded hub: root
them in a flat top.
