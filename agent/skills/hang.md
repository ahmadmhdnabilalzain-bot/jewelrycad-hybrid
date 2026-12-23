# Skill: how long pieces hang and move: necklace, chain, bracelet: links that flip or turn over, neck curve, several rows, graduated rows, clasp and safety, slider, chain order sheet

Grades on this page and the other workshop pages ([other pieces](other_pieces.md), [weight](weight.md),
[wear and repair](wear_repair.md), [assembly](assembly.md)): **A** measured (our designers' files, museum pieces),
standard, textbook, gem laboratory, or plain geometry; **B** a maker's or caster's own sheet; **C** forum, shop, search
excerpt or our judgement: a range, **ask the workshop or measure**. Every page read through search is "UNCONFIRMED"
unless opened.

## A link that must not turn over
- **When:** flat or figured links, a bar, a station, a small centre piece on a fine chain.
- **Do:** a link rolls about the line through its two joints. Put that line in the **front half** of the thickness, so the
  weight lies behind it, against the body, and make the link wider than thick. [A geometry]
- **Number:** width at least 1.5 times thickness; centre of mass at least 0.3 mm behind the joint line. [C judgement]
- **Check on the STL:** load one link; with +Z to the front, `z of the two joint centres - mesh.center_mass[2]` must be
  positive and `extents` across over thickness at least 1.5.
- **Wrong:** joints on the back face (the link flips and shows its back): move the eyes forward or thicken the back rim.
  A narrow link nothing stops from twisting: hang a centre piece from **two points**, one each side. [C,
  [Orchid](https://orchid.ganoksin.com/t/necklace-engineering/36529)] Rigid runs soldered out of one plane set off a
  flip [C, [Orchid](https://orchid.ganoksin.com/t/necklace-that-flips/44160)]; end links that turn up: joint lower or more
  weight low [C, [Orchid](https://orchid.ganoksin.com/t/necklace-links-flipping/58008)].

## Joints and bails as designers built them (measured, A)
Practice files, mm (`analysis/pairs/GROUP_nonring.md`); each row is one place, so a figure to start from, not a limit.
- **Flat-bar hinge** (light stone line, 1 file): eye block 2.6 x 2.3 x 1.2, bar 0.70 x 0.65, pitch about 6.5 to 7.3.
- **Tab-through-eye** (heavy box line, 1 file): tab 1.00 x 0.80, blocks 2.13 x 2.03 x 0.96, pitch 5.3.
- **Rivet pivot** (station bracelet, 1 file): pin 0.80 in an hourglass hole 0.90 at the waist, 1.10 to 1.16 at the mouths.
- **Bails** (4 files): round wire 1.0 with 2.0 inside; two splayed wires 1.1 x 0.9 with a 2.8 x 3.6 loop (chains to about
  2); flat ring 2.2 outside, 1.0 inside, 0.7 thick with a loose jump ring.
- Designers ship joints **line to line** and leave fitting to the bench. Cast already assembled: open every joint to 0.3
  or more (`engine/castability.py` clearance).

## The curve of the neck and the wrist
- **When:** any necklace, collar or bracelet of cast links.
- **Do:** count the bend each joint must give: `360 x pitch / circumference` degrees [A geometry]; a 10 mm pitch round a
  380 mm neckline is 9.5 degrees, round a 170 mm wrist 21 degrees. A necklace must also bend in its own plane and
  twist a little (`design_craft.yaml#necklace_drape`).
- **Number:** free swing each way at least twice that angle; no rigid run longer than 2 links at the sides of the neck.
  [C judgement] Stiff collar: [findings](findings.md).
- **Check on the STL:** rotate the neighbour about the joint until `bench.links` or a boolean shows contact; read the angle.
- **Wrong:** a joint that only bends one way, or a pitch so long that the line stands off as a polygon: shorten the pitch
  or add a jump ring between units.

## Several rows
- **When:** two or more strands seen on the photo.
- **Do:** an end bar with **one ring for each row** and one ring to the clasp. Each row longer than the one above; take the
  steps from the photo. A bar of n rows needs its rings spaced more than one row's widest link. [C]
- **Number:** where the photo cannot say, 25 to 50 mm between rows' lengths, ask the order. [C]
- **Check on the STL:** ring centre distance on the end bar against the row's widest part; bar straight, rings in one plane.
- **Wrong:** rows of one length that cross and tangle; all rows on one jump ring.
- Source: [stringing guide](https://blog.landofodds.com/2023/02/18/basics-of-bead-stringing-and-attaching-clasps-how-to-design-take-measurements-forand-finish-off-multi-strand-pieces/) (C).

## Graduated rows
- **When:** links, stones or beads that grow towards the middle.
- **Do:** largest at the centre front, the same steps mirrored on both sides, no jump between neighbours
  (`design_craft.yaml#rhythm_and_graduation`). Back run of one small size, so the clasp sits flat at the nape.
- **Number:** each step at most 8 % of the size of its neighbour. [C judgement]
- **Check on the STL:** list the sizes of the units in order; ratios of neighbours; left list equals right list reversed.
- **Wrong:** one unit that jumps (spread the difference over the run); pitch kept while the unit grows, so units collide:
  grow the pitch with the unit.
- **Measured:** not measured by us (no graded row in the practice files) and no opened source gives a step size:
  the 8 % is our judgement. Judge it on the render.

## Clasp and safety: where it sits and what holds if it opens
- **When:** every necklace and bracelet. Types and sizes: [clasps](clasps.md), [findings](findings.md).
- **Do:** clasp at the back (nape, under the wrist), lighter than the front so the weight does not drag it round; a safety
  (figure-8, or a small chain across the opening) on every heavy, stone-set or hinged piece.
- **Number:** the safety chain's loop with the clasp open must stay smaller than the hand it would slip over. [A geometry]
  Slack 10 to 20 mm. [C]
- **Check on the STL:** `center_mass` of the clasp against the whole piece; eyes for the safety on **both** halves.
- **Wrong:** heavy clasp on a light chain (it walks to the front): smaller clasp or heavier back run; a safety eye on one
  side only.

## Slider: a pendant that runs on the chain
- **When:** the photo shows the chain passing through a tube or loop, no jump ring.
- **Do:** the bore passes the chain; say whether it must also pass the clasp end (bail clearance:
  `findings.csv#FCW-042`). If not, the workshop fits the clasp **after** threading: write that on the sheet. One that must
  stay put needs a bought slider with a grip insert. [C]
- **Number:** bore = the largest part that must pass + 0.5 mm or more. [C, FCW-042]
- **Check on the STL:** a cylinder of that diameter fits through the bore without touching (`bench.bail`).
- **Wrong:** a bore the chain passes but the clasp does not, found after casting; a long tube that stops the chain bending:
  keep it under 10 mm or curve it. [C]

## Chain order sheet (the chain is bought, never in the STL)
- **When:** every piece that goes on a chain.
- **Do:** write: pattern; wire diameter and link width (mm); length **with or without** the clasp; karat and colour; solid
  or hollow; clasp type and size; end rings (soldered closed); extender; weight wanted; how many.
- **Number:** lengths: `other_sizes.csv` necklace and bracelet rows; chain wire and eyes: `cast_vs_bought.csv#CVB-06`.
- **Check on the STL:** every eye on the casting takes the end ring of that wire.
- **Wrong:** "gold chain 45 cm": the shop guesses wire and clasp, and the pendant's bail no longer passes.

## Worked example: a three-row graduated necklace of cast oval links, from one photo
1. **Look:** three strands, ovals growing to the middle, an end bar each side, box clasp. Ask neck length; take 420 mm
   for the top row (`other_sizes.csv`), rows 460 and 500 from the photo. [C]
2. **Unit:** middle oval 12 x 9 x 3, ends 7 x 5.5 x 2; width over thickness 3 and 2.75, joint line 0.8 mm in front of
   mid-thickness. Sizes step 12, 11.2, 10.4, 9.7 (7 % each).
3. **Bend:** pitch 12 round 420 mm is 10 degrees; build the joint to give 25.
4. **End bar:** three rings 10 mm apart (widest link 9), one ring to the clasp; safety eyes both halves.
5. **Weigh** one link of each size in the mesh, times the count; if over the order, hollow the backs ([weight](weight.md)).
6. **Hand over:** STL of links and bars, order sheet for clasp and safety, note: close every jump ring by solder or laser.
