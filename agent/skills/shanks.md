# Skill: shanks

Built by the planner, not listed elsewhere: cathedral shoulders `cad/shank_types.add_arches`; a flower-of-life or star
rosette `cad/rosette` (one design, fixed size). Measured wall by width, and what to hollow under a tall head: [back](back.md#under-a-tall-head-and-the-plain-shank-measured-on-designer-ring-files).
Ring too loose on a finished piece: `worn.ring_guard`, in `agent/skills/clasps.md`.

## Coiled and overlapping-segment bands (serpent, spiral, bypass): `bench.coil`

1. **One chart for everything** (`Coil`: theta round the finger, t across, h above the finger hole, falling `pitch` per
   turn). Segments, rails, openings, seats and beads are all placed on it, so no joint is left for a boolean to find.
2. **The camera and the coil are solved together** from segment corners, front and far side. Front corners alone give a
   camera that looks right and a coil with a turn too many; check `look.outline` before building detail.
3. **No necks:** one unbroken liner (1.0 mm or more) under all segments, segments joined to it with their full width.
4. **Weight out under a pavé plate with `Coil.window`**, never a straight extrusion: a straight cutter's floor is a chord
   and dips into the liner, which the flow check reads as a neck at every segment.
5. **Flow:** every mass at most about 1.3 x the liner's modulus. The plate over a window keeps one thickness, segment
   end walls stay short (0.3 to 0.4 mm), and solid tips are hollowed like the rest.

## Shanks and bands from a photo

Tools: `bench.camera`, `bench.plates`, `bench.wires`, `bench.look`. Worked example: `pieces/rg158/build.py`.

1. **Plain band**: `wires.RingBand`. **Split, crossed, pointed or swelling band**: `plates.Plates`, traced by its two
   EDGES (middle-line wires have round ends and one gauge; an outline has the photo's points and widths). Thickness
   from the rim seen on the photo, never under 1.0.
2. **Camera**: `camera.fit_ring` needs a finger hole. If arms cross the hole, check its overlay; when it is wrong, fit
   the circles yourself to band edges read on the far half and the sides (top/bottom, inner/outer), give each front arm
   its own drift along the finger, then `camera.refine` on a coarse build and build again.
3. **Read an edge at the radius it is seen at.** Looking down on the ring, a band's upper silhouette is near its inner
   face, its lower one its outer face. Unwrap (`trace.unwrap`) to read; convert the pixels per edge.
4. **One outline round the back.** A plate may run past half a turn. Plates that overlap with coinciding faces leave a
   ridge (the fillet doubles up there): join at a real junction, or make one outline.
5. **Sides**: silhouette points jitter. Give the far arms a smooth middle line and one width, not raw pixel edges.
6. **Stones on a ribbon**: the pixel is read at girdle height; seat cone 48 degrees so the pavilion does not bite;
   beads placed by rule from the two stones they share, and checked against the photo.

7. **Read the section off the lines of light BEFORE choosing one.** Across the band, the lines and the places where a tone
   fades divide it: an even tone between two sharp lines is a flat face, a tone that fades is a roll. Write each part down as
   a share of the width or the height: flat outside, outer roll (across and down), flat of the side, second roll in to the
   finger. rg193 read: roll over 0.22 of the width and 0.38 of the height, a third of the side flat, second roll 0.18 high.
   A thin dark line alone proves no edge: a mirror-round wire shows them too. The default is a soft roll outside and in; a
   square bar with bevels only where the photo shows hard flat faces.
8. **Build those shares, then check them on the silhouette**, upper and lower edge of every arm, a column each 60 to 75 px.
   `pieces/rg193/build.py` (`rolled`, `Metal.distance`) builds the shares; on a slim wire with no flat left, a superellipse
   does (`pieces/rg173/build.py`, `section`: exponent 2.3 outside, 6 at the finger). rg173, a bar with bevels before: outer
   half flatter than a 2 mm radius 66 % before, 3 % after; slim arm 97 to 100 px before, 88 to 91 after, photo 88 to 90,
   height kept at 0.87 mm. A roll shows slimmer in a slanted view than a bar of the same width: try the section before saying
   that casting forbids the width, and widen the band for what the rolls take off the outline.
9. **Traps of a soft roll.** The finger hole belongs to the form: cut afterwards, its shallow edge against the roll leaves a
   frayed seam. Space the points of a section by its bend: even angles left facets of 6 degrees at the finger (limit 5).
   `facets.thin` at 0.0004 passed rg193's standard ring and had the light one refused (5.16 degrees); 0.0002 gave 4.73.

Mistakes already made: `fit_ring` accepted a split band (overlap 0.58-0.79, wrong); camera numbers typed from memory
instead of copied from the fit; stone centres handed to `export.Stone` as girdle bottom (it takes the girdle middle);
upper edges read at the outer radius (ribbon 0.4 mm too tall); two band plates overlapping (ridge at the sides).

## Signet head and shoulders

- Build them as one skin: the band's section turns into ovals that widen on one smooth curve up to the rim, the curve
  fitted to the photo's outline. Head, shoulder and band as separate forms were judged not the same piece while the
  engraving already was. A soft worked lip is not a flat face with a chamfer: read which the photo shows.

## Ring size when something hangs into the opening (swivel bezel, box head, low culet)

Tool: `bench.ring_opening.measure([shank, bezel, pins])`, then `check(opening, ordered_mm)`.

1. **The ordered size is the largest round circle that passes straight through the finished ring**, over its full width,
   with every part in the pose it is worn in. For a swivel bezel: from the foot of the band to the bezel's underside, the
   bezel lying flat. It is not the shank's own bore, which has to be larger. Trade tolerance: an eighth
   of a size, 0.10 mm; `final_check` holds the file closer.
2. **Where that comes from.** Size is the largest circle over the full shank width (`analysis/CONVENTIONS.md` 2). It is
   read on a round stick where the ring first touches it (Stuller, "How to read a ring mandrel", the tolerance too). GIA
   ("Accurate Determination of Finger and Ring Sizes", www.gia.edu, the notes on its pictures, read 2026-12-22): whatever
   stands inside takes size away ("sizing beads ... take up about a half-size of space"); reading the size off the inside
   diameter needs a perfectly round inside; a stone's tip in the finger hole is "a design flaw".
   No page found speaks of swivel rings: that a hanging bezel counts like any other metal inside is our conclusion.
3. **Every pose it can rest in.** A two-faced bezel is worn on both faces: measure both and let the smaller be the size.
   Turned on edge it hangs lower and the finger does not pass; that is expected, the ring is turned off the finger. Say so
   in the remarks.
4. **Do not build in a fit allowance.** With open space beside the finger such a ring sits looser (GIA takes a quarter
   size or more off when the shank is open 3 to 5 mm at the top), a wide one tighter. That is advice for the order, never
   an offset in the file (`knowledge/expert/sizing_findings/README.md`, conflict 1). Tell the customer to try a sample.
5. **Sign-off.** Declare a swivel ring: `Order(.., bodies=2, swivel=True)`; its size check then uses this same circle.
   An undeclared one fails `band.closed` and `ring.size`, which expect a round hole with band all round.
