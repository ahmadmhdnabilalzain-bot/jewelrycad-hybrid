# Skill: human figure: proportions, stance, face, hands, how cloth folds and shows the body, the skull

For a figure, head or skull in gold. Tools: [figures](figures.md), [sculpting](sculpting.md), [relief](relief.md).
The photo is the order; a canon only fills what the photo hides or blurs. Lines marked (judgement) have no source.

## Proportions

- An adult is about 7.5 head lengths tall; 8 is an idealised figure, with the added length in the legs (torso 3, legs 4)
  ([Loomis as reported](https://en.wikipedia.org/wiki/Artistic_canons_of_body_proportions)). Classical sculpture ran from
  7 (Polykleitos) to 8 (Lysippos) (same).
- Face, hairline to chin: a tenth of the height; top of head to chin: an eighth; shoulders: a quarter at their widest
  (Vitruvius, same page). The face divides into three: forehead, nose, chin (same page).
- **Check:** count head lengths on the photo and on the build from the same camera; the counts must agree.

- Widest part of a woman's figure: two head lengths (Loomis). A toddler is about 4 heads tall
  ([guide, weak](https://gridmakerpro.com/grids/artist-guides/figure-proportion/)); other ages: count on the photo.

## What our readers faulted (read this before building a figure or face)

- **Face:** smoother and more drawn than the chased original, eye too open, lips a slit (`agent/pieces/CB15`, `CB08`).
  What passed on a profile: a small wedge lid hung from an overhanging brow by the nose bridge, one nose, a lip line, a
  cheekbone over a hollow. What failed: a frontal almond eye on a profile face; relief taken from the photo's light and
  dark (a hard face).
- **Hands and arms:** a hand left as a blunt stump; an arm as a pointed stump with no elbow (`CB08`). Give every visible
  arm an elbow and every hand its thumb mass.
- **Hair:** strands missing, hair smoother and more orderly than the original, a hollow round the face (`CB08`). Build
  it as one solid mass, then comb strands into it.
- **Skull:** flat teeth, soft planes, a bare rim round the jaw (`agent/pieces/CB06`).

## Children, and checks in thirds and fifths

- **Face, front:** hairline to brow, brow to nose base and nose base to chin are about equal; eyes near half the height of
  the whole head; the face is about five eye widths across, one eye width between the eyes
  ([drawing guide](https://www.thedrawingsource.com/figure-drawing-proportions.html), excerpt). Use to check a model, the
  photo's face wins. **Mistake:** eyes set high, a small skull. **Mend:** drop the eyes, grow the cranium.
- **Child:** larger head on the body, high forehead, small low face; the brows, not the eyes, sit near half the head
  ([children's proportions](https://www.oreilly.com/library/view/drawing-people-with/9781560101567/xhtml/ch13.html), excerpt).
  **Mistake:** a small adult. **Mend:** shrink the face under a bigger skull.
- **Hand:** from the wrist crease to the middle fingertip the palm is about 0.57 and the middle finger about 0.43
  (computed from the means of [a firefighter survey](https://pmc.ncbi.nlm.nih.gov/articles/PMC4681492/), excerpt).
  **Mistake:** a mitten with short stubs, or claw fingers. **Mend:** measure palm and finger on the render and reset.

## Hand and face sheets
Grades: A measured by us; C search excerpt or judgement. All lines below are C; the numbers are in the section above.

| | Hand | Face |
|---|---|---|
| Side | wrist, palm slab, fingers curling more toward the little finger | brow, nose wedge, lips, chin on one profile line; ear behind the middle of the head |
| Front | knuckles on an arc, not a straight line | thirds and eye fifths |
| Top | thumb leaves the side of the palm on its own plane | the face wraps a curve: features sit on it, not on a flat |
| Three masses | back-of-hand slab, thumb wedge, finger group | egg of the skull, jaw, nose wedge |
| Line that reads | the gesture's outline and the thumb's angle | the brow line and the profile |
| Mistake and mend | a mitten or a fork: shallow partings, unequal lengths, a knuckle step | a mask with stuck-on features: build sockets and the curve of the teeth first |

## Stance

- Weight on one leg: that hip rises, the shoulders tilt the other way, the free knee bends
  ([contrapposto](https://theartnewbie.com/art-history/ancient-greece/polykleitos-the-canon/)).
- Build the line of the spine first, then the tilted chest and pelvis, then limbs as tapering forms (`forms.Limb`,
  `forms.Ball`); a stiff symmetrical figure where the photo sways is the commonest miss (judgement).

## Face

Carve in this order: the egg of the head; the brow line and the plane under it; the nose wedge; the eye sockets, then
balls, then upper lids; the mouth on the curve of the teeth; chin and jaw; ears last. Check it with `bench.face`
([figures](figures.md), "A face that must be the photo's face"). Wrong: eyes too high (they sit near the middle of the
head), a flat face with features stuck on, lips as two tubes (judgement).

## Hands

- The hand is about as long as the face (judgement). Build the back of the hand as one plane, the thumb mass, then fingers
  as a group with shallow partings; separate only the fingers the photo separates.
- A finger that stands free is a casting risk: join fingers to each other, to the body or to what they hold, and keep them
  at the floors of `agent/CHECKLIST.md`.

## Gestures of deities and saints

A wrong hand changes who the figure is: read it on the photo and name it. South Asian images
([Met essay](https://www.metmuseum.org/essays/recognizing-the-gods),
[Smithsonian](https://asia.si.edu/glossary/abhaya-mudra/)): *abhaya*, open palm raised facing out (protection);
*varada*, hand lowered, fingers down (giving); *dhyana*, both palms up in the lap (meditation). No sourced list for
Christian gestures yet: copy the photo's fingers exactly.

## Cloth: folds that show the body

- Cloth follows the form under it: it lies smooth and close where the body pushes it (breast, hip, knee) and breaks into
  folds between those points; clinging drapery follows the planes of the body and shows its twist
  ([Drapery](https://en.wikipedia.org/wiki/Drapery), after Kenneth Clark).
- Build the body first, then the cloth as a skin over it, then folds as cuts and ridges that start at a point of pull
  (shoulder, hip, gathered hand) and fade out: `clay.trace_line`, then `clay.carve`; for locks of hair see
  [animals](animals.md), "Mane in large locks".
- Few deep folds of unequal width beat many equal ones (judgement). Wrong: parallel grooves like a comb, folds that ignore
  the knee, cloth that hides where the body is.

## Skull

- From the front the eye sockets and nose opening dominate; each socket is a cone, wider at the front; the cheek arch
  runs from the cheek back to above the ear hole; only the lower jaw moves, with a corner where its body turns up
  ([OpenStax](https://openstax.org/books/anatomy-and-physiology-2e/pages/7-2-the-skull)).
- Order: cranium, then the sockets cut deep, nose opening, cheek arches, upper teeth as one band with cut partings, jaw.
- **Wrong:** shallow round dots for sockets (a mask), no cheek arch (a ball), teeth as separate pegs (judgement).

## Small sizes

Keep the silhouette, the stance, the brow shadow and the hands' gesture; drop lids, lips' line, finger partings and fine
folds before they fall under the floors ([relief](relief.md), step 8). Whole figures are worn very small: a gold
repoussé pendant with a figure is 3.8 x 2.1 x 0.2 cm ([Met](https://www.metmuseum.org/art/collection/search/256925)).
