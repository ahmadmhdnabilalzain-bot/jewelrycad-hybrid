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
Depth of a whole jewel as a share of the shorter side of its outline (**A**, computed from the recorded sizes of 43 museum
pieces: `knowledge/expert/design_vocabulary/animal_depth.yaml`; a brooch's depth includes its pin).

| Family | Pieces | Usual (median) | Range |
|---|---|---|---|
| Bird | 14 | 0.41 | 0.19 to 0.54; one round owl 1.31 |
| Fish | 9 | 0.53 | 0.30 to 0.83 |
| Insect | 9 | 0.36 | 0.14 to 1.07; flat butterflies low, a solid bee high |
| Frog | 5 | 0.50 | 0.25 to 0.54; one crouching in the round 2.14 |
| Big cat | 3 | 0.63 | 0.21 flat pendant, 1.5 head in the round |
| Snake, lizard, crocodile, crab, shell, flower, leaf | under 3 | measure the photo | |

Use it to check a model: depth (mesh extent along the view) / shorter outline side. Far under the range is a flat plate.
Groove depth and undercut cannot be read from one museum picture: take them from the photo, within [relief](relief.md).
Relief heights and steps measured on our figurative practice pairs: `analysis/pairs/GROUP_figurative.md`, section 4.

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
