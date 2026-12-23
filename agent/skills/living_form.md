# Skill: read and carve ANY living thing: animal, bird, insect, face turned three quarters, flower

Words asked with: animal not in [animals](animals.md), bird, creature, running or walking pose, feather, insect wing,
three-quarter face, petals. Read this first, then the species page if one exists.
(judgement) = no source. "excerpt" = a number read in a search excerpt, not opened: check it before leaning on it.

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
- Cats and dogs stand on their toes, bears and people on the whole foot, horses on the hoof: the joint that looks like a
  backward knee on a hind leg is the heel (general anatomy, not confirmed here). Weight needs a foot under the body.
- Build the spine line, then shoulder and hip blocks, then limbs as tapering forms (`forms.Limb`) with real joints.

## 4. Feathers, insect wings, a turned face, flowers
- **One flight feather:** a shaft off centre; the front vane narrow and stiff, the rear vane wide
  ([flight feather](https://en.wikipedia.org/wiki/Remex)). Some outer feathers are notched
  ([glossary](https://www.fws.gov/lab/featheratlas/glossary.html)). Build it as a `foliage.Blade` with unequal edges,
  shaft as the ridge. Coverts lie over the roots of the flight feathers.
- **Insect wing:** the veins run from the root toward the tip and margin; the front edge is one stiff unbranched vein,
  the strong ones lie near it ([venation](https://en.wikipedia.org/wiki/Insect_wing), excerpt). The forewing and
  hindwing differ. Draw the photo's cells as they are: ribs thickest at the root, never a square net.
- **Three quarters:** features sit on a centre line that bows toward the turned side; the far eye is compressed, the
  nose may cross its inner corner, one ear shows
  ([drawing guide](https://mymodernmet.com/how-to-draw-a-face/3)). A width lying flat on the face shrinks to about its
  cosine (0.71 at 45 degrees, geometry). Model the whole head in the round and turn the camera; never draw the turned
  view into a flat relief.
- **Flowers:** count in threes on lily-like plants, fours or fives on most others
  ([floral whorls](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1004145), excerpt). An inner
  row sits in the gaps of the row outside it; a rose's petals wind round, each turned on from the last (judgement).
  No two petals alike: vary length, turn, curl and tilt as the photo does.

## 5. Typical faults of a carved creature
- **A human eye on an animal:** an almond with a white and a corner. An animal eye is a round dome filling a socket,
  held by thick lids that wrap the ball.
- **Many thin strands** where the photo has a few broad folds or locks: count, then build each with a ridge and a valley.
- **A brow laid on like a dish:** the brow is the edge of the forehead's own mass and dies into the skull and the muzzle.
- **Bare flats between parts:** neighbouring forms meet in a valley or one runs under the other; no leftover plate.
- **Pits for scales or feathers:** each is a raised unit with a free edge lying over the next one.
- **Loose balls:** where the piece has the rolled END or a SWELLING of a larger form. Measured on Met 15.95.33: a head with about seven
  balls of one size had its traced lines right to 0.10 mm at the median and was still refused, because a ball lies on its line.
  Ask of every round thing what it grows out of; draw it as a stroke that starts inside that form. Line misses say nothing about volume.
- **Every unit the same:** size grows or shrinks along the flow.

## 6. Check
`bench.look` from the photo's camera, front, side and three quarters; `fit_photo.outline` on the silhouette; then a
fresh reader, shown the bare form: "what is it, and what is it doing?"
