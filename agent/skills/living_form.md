# Skill: read and carve ANY living thing: animal, bird, insect, face turned three quarters, flower

Words asked with: animal not in [animals](animals.md), bird, creature, running or walking pose, feather, insect wing,
three-quarter face, petals. Read this first, then the species page if one exists.
(judgement) = no source. Grades: A measured or computed by us; B maker's or caster's sheet; C search excerpt, forum,
shop, judgement. Every line on this page is C except the metal floors it points to. "excerpt" = a number read in a search excerpt, not opened: check it before leaning on it.

## 1. Read the photo in this order, and write each answer down before building
1. **Big masses:** skull, muzzle or beak, neck, chest, hips, tail: one egg or block each, with its long axis.
2. **Widest place of each mass**, as a share of its length, and where the section turns from round to flat.
3. **What overlies what:** brow over eye, lid over ball, lip over jaw, mane over neck, row over row. List front to back.
4. **Eye:** its size against the head's length, how far along the head from the nose, how high from the jaw to the crown.
   Measure all three; never draw the eye you know.
5. **Count** folds, locks, feathers, toes, petals. The count is the design: four broad folds stay four broad folds.
6. **Flow:** draw the one or two long lines that run from mass to mass (brow into mane, neck into wing). Every ridge
   and groove starts in one and dies into another.
7. **Ratios from the photo** (lengths in head lengths), checked against section 2. A large mismatch means a turned head,
   a lens, or a wrong species.

## Simplify for gold, 5 to 40 mm
Order, always: **silhouette, big masses, overlaps, the two or three lines of expression, unit rows, finest lines.** Stop at
the first step the size cannot hold.
- **Count what fits.** A raised unit needs 0.3 mm of width and 0.3 mm of valley ([relief](relief.md), step 8), so along a
  run of L mm at most L / 0.6 units (computed): 8 on 5 mm, 16 on 10 mm, 33 on 20 mm. Below that limit still take the
  photo's count; above it, merge neighbours and keep the outer ones.
- **Depth:** heights, groove depths and "no deeper than wide" are in the same table. Spend the deepest step on the one
  overlap that names the creature (brow, jaw, wing over body); inner lines shallower (judgement).
- **Compact:** legs, tails, beaks and petals that stick out snag and break; fold them to the body or join them where
  they touch. Carvers of small worn objects avoided sharp protrusions
  ([V&A netsuke](https://collections.vam.ac.uk/item/O76816/netsuke-masayuki/), excerpt).
- **Mistake:** every part of nature copied at one depth, a grey texture. **Mend:** delete the finest level, deepen the first.

## Depth per creature
Depth of the whole jewel as a share of the shorter side of its outline (**A**, computed from the recorded sizes of 52 museum
pieces: `knowledge/expert/design_vocabulary/animal_depth.yaml`). **The pin or bail is included, so the body alone is
less**; it could be taken off none of them (no side picture was measured). It tells a flat plate from a full body, no more.

| Kind | Pieces | Depth share |
|---|---|---|
| Butterfly, moth, flat wings | 6 | median 0.27, 0.15 to 0.54 |
| Bee, beetles (full body) | 3 | by piece: bee 1.07, beetle on a leaf 0.47, stag beetle 0.14 |
| Bird, spread wings | 4 | by piece: 0.19, 0.22, 0.44, 0.47 |
| Bird, pose not in the record | 10 | median 0.41, 0.19 to 0.54; one round owl 1.31 |
| Fish | 9 | median 0.53, 0.30 to 0.83 |
| Frog | 5 | median 0.50, 0.25 to 0.54; one crouching in the round 2.14 |
| Lion, head or body in the round | 5 | median 0.63, 0.43 to 1.50 |
| Lion, flat pendant | 1 | 0.21 |
| Crocodile, double pendant | 5 | median 0.50, 0.20 to 0.75 |
| Snake | 2 | 0.38, 0.46 |
| Lizard | 1 | 0.16 |
| Shell (a gold cowrie) | 1 | 0.56 |

Not 5 found with a recorded depth for snake, lizard, shell or crab (none): measure the photo. Far under the range is a
flat plate.

## How deep things are carved
**A**, sections across height maps of designer practice meshes (one model per row; 10th to 90th percentile; pixel 0.045 mm;
script and section lines: `analysis/pairs/scripts_figurative/grooves.py`). Adds grooves, eyes and edges to the relief
heights in `analysis/pairs/GROUP_figurative.md`, section 4. Share = depth / the element's own width (crest to crest).

| Feature | Places | Depth mm | Width mm | Share | V angle | Crest radius mm |
|---|---|---|---|---|---|---|
| Groove between toes (cat paw) | 9 | 0.12 (0.06 to 0.39) | 0.92 | 0.19 | 139° | 0.24 |
| Between and along petals | 101 | 0.29 (0.06 to 1.18) | 0.74 | 0.33 | 113° | 0.12 |
| Between seed granules | 13 | 0.12 (0.04 to 0.34) | 0.58 | 0.19 | 139° | 0.28 |
| Scale over its neighbour | 25 | 0.19 (0.05 to 0.73) | 0.80 | 0.29 | 120° | 0.06 |
| Grooves of a low-relief scroll | 25 | 0.22 (0.19 to 0.34) | 1.00 | 0.28 | 122° | 0.10 |
| Between hair strands (figure head about 4 mm wide) | 18 | 0.21 (0.11 to 0.31) | 1.05 | 0.21 | not taken | not taken |

Scales lie on a curved flank measured from above, so their depth may read high.

Eyes (one big cat head 5 mm wide, 2 eyes, 3 sections each): the eye is 1.3 mm, 0.26 of the head; the brow stands 0.52 mm
(0.38 to 0.58) over the lid groove, 0.40 of the eye's width; the eyeball rises only 0.08 mm (0.01 to 0.12), 0.06 of it.
So cut the socket under a strong brow; do not set a ball on the face.

Not measured: feathers (no practice model), a second animal for any row. The hair row is one mermaid, sections with the dome
removed, script not kept.

## Measured proportions
**A**, measured on the picture; pixels, errors and object numbers in `knowledge/expert/design_vocabulary/animal_measures.yaml`.
Few pieces each, several stylised: a check on a model, the photo wins.

| Family | Pieces | Reading |
|---|---|---|
| Fish, side | 2 (3 fish) | head 0.35 to 0.40 of length to the tail root, depth 0.45 to 0.50, tail 0.28 to 0.38 |
| Bee, top | 1 | abdomen 1.56 thorax lengths, head as wide as thorax, abdomen 0.89 of thorax width, wingspan 1.16 body lengths |
| Lion head, front | 1 | eye 0.21 of face width, eye centres 0.53 apart, muzzle pads 0.65, eyes 0.27 down from the brow top |
| Human-like face, front | 1 (a gorgon) | eye 0.18 of face width, the gap between eyes 1.1 eyes |
| Rosette flower | 2 | 10 petals each, petal 0.36 of the radius and 1.7 to 1.8 times as long as wide, centre 0.16 to 0.23 of the disc |
| Sheet leaf | 1 (4 leaves) | 3.3 to 4.1 times as long as wide, widest near the middle |
| Frog, top | 2 | nose to rump 2.9 to 3.2 body widths |

Horse, snake, hand, scroll: no usable front view among the pieces found; measure the photo.

## Heads: what stands in front of what
**A**, one piece each, so an example and not a rule; the photo wins. Sizes are scaled to the head's width W from the
measured head, not measured at 8, 15 or 25 mm.

**Big cat, face on** (designer practice mesh, W 5 mm; 0 = the lid groove, plus = towards the viewer):

| Part | Share of W | W 8 mm | W 15 mm | W 25 mm |
|---|---|---|---|---|
| Nose tip | +0.40 | +3.2 | +6.0 | +10.0 |
| Nose bridge | +0.28 | +2.2 | +4.2 | +7.0 |
| Forehead | +0.13 | +1.0 | +2.0 | +3.3 |
| Brow ledge | +0.08 to +0.10 | +0.7 | +1.3 | +2.2 |
| Cheek, lid groove | 0 | 0 | 0 | 0 |
| Ear tip | -0.22 | -1.8 | -3.3 | -5.5 |

**Ram** (Met 547771; F = face width at the eyes): muzzle 0.53 F wide, ears 0.69 F long, horns are separate coils with air
between them and the face, each standing 0.5 F out beyond the cheek; horn tube 0.23 of the head length at the root,
0.07 near the tip.

**Griffin** (Met 324171; W 20.6, length 25.4, height 19.1 mm): beak tip 0.37 W ahead of the eye, upper beak 0.23 W thick,
lower 0.05 W, mouth open 0.63 W wide, eye centres 0.38 W apart.

Five volume faults to check on a model (which are commonest is judgement):
1. Flat face: the nose tip stands less than 0.25 W ahead of the eyes (cat 0.40, griffin beak 0.37).
2. Ball eyes: the eyeball rises more than 0.1 of the eye's width over its lid (measured 0.06).
3. No brow: the brow stands less than 0.05 W over the lid groove.
4. Horns or ears pasted on: no air between horn and cheek, ears no further back than the eyes.
5. Plate body: depth / shorter outline side far under the family's range in the depth table.

**Undercut** (**A**, the same big cat head only; one animal per feature): 0.22 of the surface in its front 4 mm turns away
from a face-on view (chin, jaw, cheek sides), median 31° past upright (nine tenths under 63°), lying a median 2.0 mm
(0.39 W) behind what covers it. A head whose every face looks forward is a low relief, not a head.

**Wall behind a relief** (**A**, one practice band with a low-relief scroll, the only single-shell mesh of four; radial
thickness within 3 mm of the middle line): 0.70 mm under the deepest channel (5th percentile 0.71), 0.96 mm median, 1.42 mm
through the relief (95th). Cuts go down into the relief, not into the wall. The casting minimum is not set by this; take it
from the casting rules.

Not measured: undercut of scales and hair, feathers.

## Measure on the model
- **Ratios:** render from the photo's camera and from the side (`bench.look`), measure the same two points on photo and
  render, divide by head or body length. A turned part: `figure.landmark_table(cam, built, pixels)` gives mm per point.
- **Lines:** `figure.compare_lines` (build's lines against traced ones; read `mean_mm` against `chance_mm`).
- **Outline:** `fit_photo.outline`. **Depth:** `look.raking`; a relief's levels with `relief.depths`.

## 2. Proportions by family (a check on the photo, never a replacement for it)
| Family | What to check |
|---|---|
| Big cats | skull width is about 0.64 (leopard) to 0.72 (lion, tiger) of its length ([Indian skulls](https://www.researchgate.net/publication/354452671_Cranio-dental_signature_of_three_big_cats_of_India_implications_in_wildlife_forensics), excerpt, computed; "breadth" undefined there) |
| Dogs, wolves | skull width / length: under 0.51 long-headed, 0.51 to 0.59 medium, over 0.59 short ([study cut-offs](https://en.wikipedia.org/wiki/Cephalic_index_in_cats_and_dogs), excerpt; other sources differ, so take the breed from the photo) |
| Horses | height at the withers about 2.5 head lengths, body point of shoulder to buttock about 2.5 ([Cuyer](https://www.gutenberg.org/files/38315/38315-h/38315-h.htm), excerpt; real horses often longer); the inner eye corner lies about midway from the nape to the corner of the lips (same) |
| Birds | bill against head length names the bird: about half in a small woodpecker, equal in its larger twin, twice in a dowitcher ([Cornell](https://www.allaboutbirds.org/news/build-your-bird-id-skills-size-shape/), [Audubon](https://www.audubon.org/magazine/how-tell-hairy-woodpecker-downy-woodpecker)) |
| Reptiles, fish, insects, anything else | no ratio found: measure the photo |

## 3. Legs and a true gait
- Name the pose first. **Walk:** four separate beats, two or three feet down, mostly hind then fore of the same side.
  **Trot:** diagonal pairs move together. **Canter:** three beats. **Gallop:** the fastest, up to four
  ([horse gaits](https://en.wikipedia.org/wiki/Horse_gait)).
- So a walking or trotting animal never has both legs of one side lifted forward alike, unless the photo shows it
  (an ambling breed). Copy the photo; use this to complete the hidden side.
- **Weight:** the mass must stand over the feet that are down: drop a vertical from the chest-and-hip middle and it
  falls inside them (statics). A standing dog carries about 60 % on the forelegs
  ([552 dogs](https://www.pubmed.gov/32363786/), excerpt), so the chest is deep and the forelegs near upright.
  **Mistake:** a walking animal with all paws flat in one row, or floating. **Mend:** plant the support feet on one
  ground line, lift only the swinging paw, tilt the raised hip.
- Cats and dogs stand on their toes, bears and people on the whole foot, horses on the hoof: the joint that looks like a
  backward knee on a hind leg is the heel (general anatomy, not confirmed here). Weight needs a foot under the body.
- Build the spine line, then shoulder and hip blocks, then limbs as tapering forms (`forms.Limb`) with real joints.

## 4. A turned head, and where the rest is
**Three quarters:** features sit on a centre line that bows toward the turned side; the far eye is compressed, the nose
may cross its inner corner, one ear shows ([drawing guide](https://mymodernmet.com/how-to-draw-a-face/3)). A width lying
flat on the face shrinks to about its cosine (0.71 at 45 degrees, geometry). Model the whole head in the round and turn
the camera; never draw the turned view into a flat relief.
Birds, reptiles, fish, sea life, insects: [creatures](living_creatures.md). Leaves, flowers, seed heads, spirals:
[plants](living_plants.md). Faces, hands, figure: [human figure](human_figure.md). Mammals: [animals](animals.md).

## 5. Typical faults of a carved creature
- **A human eye on an animal:** an almond with a white and a corner. An animal eye is a round dome filling a socket,
  held by thick lids that wrap the ball.
- **Many thin strands** where the photo has a few broad folds or locks: count, then build each with a ridge and a valley.
- **A brow laid on like a dish:** the brow is the edge of the forehead's own mass and dies into the skull and the muzzle.
- **Bare flats between parts:** neighbouring forms meet in a valley or one runs under the other; no leftover plate.
- **Pits for scales or feathers:** each is a raised unit with a free edge lying over the next one.
- **Loose balls:** where the piece has the rolled END or a SWELLING of a larger form. Ask of every round thing what it
  grows out of; draw it as a stroke that starts inside that form. Traced lines can all be right and the volume wrong
  (seen on a head with about seven balls of one size, lines within 0.10 mm at the median).
- **Every unit the same:** size grows or shrinks along the flow.

## 6. Check
`bench.look` from the photo's camera, front, side and three quarters; `fit_photo.outline` on the silhouette; then a
fresh reader, shown the bare form: "what is it, and what is it doing?"
