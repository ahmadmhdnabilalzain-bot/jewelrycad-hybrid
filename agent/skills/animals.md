# Skill: animals: lion, tiger, panther, leopard, horse, snake, eagle, bee (face, muzzle, eyelids, ears, paws, mane, feathers, scales)

What the animal must show, in what order to carve it, and what to leave out. Tools: [figures](figures.md); ready heads:
[animal_heads](animal_heads.md).
Lines marked (judgement) have no source; sizes come from the photo and the casting floors.

## Which animal is it? Read the photo first

Name the species from marks, not from the pose. One wrong mark turns a tiger into a lion.

| On the photo | Then it is | Source |
|---|---|---|
| A mane (males only), short round head, round ears, tail ending in a tuft, plain coat | lion | [ADW](https://animaldiversity.org/accounts/Panthera_leo/), [Wikipedia](https://en.wikipedia.org/wiki/Category:Lions) |
| Upright stripes on flanks and shoulders, white above the eyes and on cheeks and muzzle, a white spot on the back of each ear, ringed tail; short broad skull with wide cheek arches | tiger | [ADW](https://animaldiversity.org/accounts/Panthera_tigris/) |
| Rosettes, no dot inside | leopard | [Jaguar](https://en.wikipedia.org/wiki/Jaguar) |
| Larger, fewer, thick-lined rosettes with a dot inside, stockier, squarer head | jaguar | same |
| All black (spots still there, hidden) | black panther: a leopard or a jaguar | [Wikipedia](https://en.wikipedia.org/wiki/Black_panther) |
| Long head, eyes on the sides, mane and a forelock between the ears | horse | [equine anatomy](https://en.wikipedia.org/wiki/Equine_anatomy) |
| Heavy hooked beak with a soft patch (cere) at its root, big head | eagle | [Wikipedia](https://en.wikipedia.org/wiki/Bald_eagle), [Cornell](https://www.allaboutbirds.org/guide/Bald_Eagle/id) |
| Three body parts, two pairs of wings (front larger), six legs, two antennae | bee | [MSU](https://bees.msu.edu/honey-bee-anatomy/) |

**Pupils** (an enamel or stone eye with a slit changes the animal): lions and tigers have **round** pupils, small cats
upright slits, horses and other grazers level bars ([Berkeley](https://news.berkeley.edu/2015/08/07/pupil-shape-and-ecological-niche/)).
Snakes: day species mostly round, many night species slit ([Wikipedia](https://en.wikipedia.org/wiki/Snake)).

## How makers simplify an animal head

Carvers of small lion heads put the modelling on the forehead, round the eyes and on top of the snout; the eyeballs are
raised domes with the upper lids undercut; muzzle wrinkles are a few engraved lines; the mane is a raised collar of long
feather-shaped hanks with shorter triangular fillers between them, flatter at the sides and not detailed underneath
(Getty amber lion heads, [no. 33](https://www.getty.edu/publications/ambers/objects/33/) and
[no. 34](https://www.getty.edu/publications/ambers/objects/34/)). So: exaggerate the brow until it throws a shadow line,
spend the detail where the eye goes, and let the far and hidden sides go quiet.

Relief and scale-skin sizes measured on our figurative pairs: `analysis/pairs/GROUP_figurative.md`, section 4. No mane
lock or height step has been measured: take them from the photo.

## Order of carving a head at jewelry size

Look after each step from the photo's camera and from front and side (`bench.look`). Do not start a step while the one
before reads as another animal.

1. **Profile and axis.** Trace the side outline: forehead, stop (the dip before the muzzle), bridge, nose, chin. This line
   names the species more than any detail. `figure.place` turns the pixels into mm.
2. **Big planes:** skull, muzzle block, lower jaw, cheek, as `forms.Facets` (`Facets.around` from corner points), not balls.
3. **Brow and eye sockets:** the brow is the lower edge of the forehead, one form; the socket a flat-floored almond cut
   into it; the eyeball a round dome held by thick lids, never a human almond with a white showing
   ([living form](living_form.md), section 5). A cheek, brow or lip that is a body of its own is a
   `clay.masses` part (not approved for locks or blossoms), not a stroke.
4. **Muzzle:** two whisker pads as low swellings either side of a shallow middle groove; the nose leather a flat triangle
   plane on top; nostrils at its **sides**, under its edge; the mouth line one crisp cut running back under the eye.
5. **Upper lid:** a narrow ridge over the eyeball, carried past both corners; the lower lid only on a large head (table
   below). Cut creases with `clay.carve` along a line from `clay.trace_line`; never thin tubes.
6. **Ears:** a thick cup with a rim, its root wider than its opening, set back behind the eyes. Ears are a species mark:
   do them before any fur.
7. **Mane or feathers or scales**, then the finest lines last. After polish-risk fixes look at the bare form again.

## What to leave out at small size

A raised or cut line has a smallest width, height and spacing: the table of [relief](relief.md), step 8. A detail that
cannot be that large on this head is left out, not shrunk. Exaggerate the few that stay (deeper brow, wider mouth line).
Drop in this order, first to go first (judgement): whiskers and single barbs, teeth, lower lid, ear hollow, fur grooves,
scale rows, upper lid, muzzle pads. Last to go: outline, ears, brow, eye, mouth line.

A 4 mm head has no room for soft lids ([figures](figures.md), "Not solved"): there, the brow overhang carries the look.

## Species, one line each on what makes it read

- **Lion:** broad flat bridge, deep square muzzle, small eyes under a heavy brow, round ears half sunk in the mane. The
  mane frames the face and runs to the chest; `heads.lion.lion(mouth=, mane=(lion.Row(...),))` counts it row by row.
- **Tiger:** like the lion's skull without the mane, wider at the cheeks, with a cheek ruff. Stripes are engraved or
  enamelled lines that wrap the form and fork, never parallel hoops; the two sides of the face need not match.
- **Leopard, jaguar (black ones too):** smooth skull, small round ears, long supple neck. Spots are set stones or dark enamel laid
  in groups; a jaguar's head is squarer.
- **Horse:** long wedge, large round jaw angle, a flat straight or slightly dished face line, eye high on the side, ears
  pointed and upright, nostrils large and comma-shaped at the end of a soft narrow muzzle. The neck crest is an arch.
- **Snake:** one flat wedge head on a body that never changes section suddenly. Eyes on the sides, a row of larger plates
  round the lip and on top of the head ([snake scales](https://en.wikipedia.org/wiki/Snake_scale)), body scales
  overlapping toward the tail, smaller at neck and tail tip. Belly scales are wide single bands. `heads.species('snake')`,
  `bench.scales`, `heights.scales`.
- **Eagle:** a straight ridge over each eye (the frown), the beak's upper half longer and hooked over the lower, a level
  cut mouth line reaching back under the eye, the cere a smooth step, head feathers long and pointed flowing back.
- **Bee:** head with two big eyes, round thorax, abdomen longer than the thorax in bands (alternate polished and matte, or
  enamel), four wings as openwork or enamel with a few veins, legs only as many as can be cast thick (often a decision).

## Mane in large locks

- **Raised strokes do not make a mane:** `clay.raise_` along lines reads as strips stuck on a pebble. `clay.masses` gave
  sausages and is not approved for locks or blossoms. Use `lion.Row` for a lion and `bench.foliage` for other locks and
  large feathers, and judge the render against the photo before going on.
- A lock is a broad S or C shaped form with a pointed end, a midrib groove and a clear valley to its neighbour. Big first:
  decide the number of locks and rows from the photo, shortest at the face, longer toward neck and chest.
- Each row lies over the roots of the next. Vary length and curl; never a comb of equal stripes, never noise texture.
- On a small head use few large locks: each wide enough for its midrib groove and a valley to its neighbour, both at the
  groove sizes of [relief](relief.md), step 8.
- Tool: `lion.Row` for the ready lion head; `bench.foliage`; `clay.carve` for the midrib grooves.

## Feathers and wings

- Groups from the front edge back: small covert rows like roof tiles, larger coverts, then the long flight feathers
  (secondaries along the forearm, primaries at the tip, the longest). Draw the boundary of each group first.
- Build from the long bottom layer up, each long feather with a midrib and a rounded or pointed end as on the photo.
  `bench.foliage` (`Blade` from traced edges, layers one over another); `feathering.chase` cuts enamel cells in feathers.
- At small size merge the covert rows into one smooth field and keep the flight feathers.
- The underside is seen on a wing that stands free: a smooth hollowed back with the main feather lines, not a flat slab.

## A whole bird or insect

- What makers keep: one clear silhouette with the head in profile and the tail or wing as the big shape: a
  [peacock standing on a pearl, tail raised in a V, 135 x 60 mm](https://collections.vam.ac.uk/item/O107784/brooch-ashbee-charles-robert/);
  a [dove with an olive branch, 26 x 58 x 14 mm](https://collections.vam.ac.uk/item/O112995/brooch-unknown), diamonds as feathers, emerald leaves, a ruby eye; a
  [gold-sheet bird only 20 x 32 x 7 mm](https://www.metmuseum.org/art/collection/search/464858), filigree and grains on
  a plain outline.
- Under 30 mm: beak, eye, wing edge and tail; feathers only as a few groups (judgement).
- Thin parts (legs, beak, antennae): merge legs into the branch or perch; never free wire under the casting floor.

## Paws, talons, claws

- A paw is a broad pad, narrower at the wrist, with toes as separate rounded knuckles fanned a little, valleys between
  them cut to the floor; claws only if the photo shows them ([figures](figures.md), step 8, for their sizes).
- Talons of an eagle: three toes forward and one back, each ending in a hooked claw that dives into what it grips.
- A limb continues through a joint: build shoulder to paw as one form with a real elbow or knee.

## Check, and what wrong looks like

1. Show the bare head, without enamel and stones, to a fresh reader: "what animal is this?" Another answer: go back to the
   profile and the ears, not to the fur.
2. Look from front, side and three quarters; a head that only works from the photo's side is a relief, not a head.

- Reads as a soft toy: balls instead of planes, no brow overhang. As a pig: nostrils in front. As a bear: muzzle too
  short and ears too big. As a dog: muzzle too long and narrow for a cat.
- Coffee-bean eyes: eyeball fills the socket. Torn rings: lids as thin tubes.
- A mane of equal ribs, scales of one size, feathers as parallel scratches: texture with no groups.
