# Skill: building in parts and in series: what is cast apart, order of work, how parts find their place, solder and laser joints, two-tone, sprues and trees, rubber mould, thirty equal castings, polish access

## Ask before modelling: one casting or parts?
More than one casting where: something moves and would stand under 0.3 from its neighbour in one file; two gold colours
(`Order.second_colour`, `second_colour_of` an element of `element_metal`); a closed hollow or no 2 mm way out; more
feeders than a sprue tree carries; a setter cannot reach unless stones go in first (`Stone.extra['set_before']`); larger
than printer or flask. Rubber mould: nothing threaded through another is injected in one.
- Model such parts as bodies, give `sign_off(parts=..)` with `Order.joint` (`soldered`, `laser welded`, `assembled`).
- Cast otherwise than it lies (links curled open, halves apart): `Piece.castings`, (name, mesh as cast[, times[, ((what
  was added or left out for the bench, its solid where the casting lies), ..)]]). Each must have its body's shape.
  Parts already cast as they lie: `castings='as built'`. Lighter castings: return them from `build(photo, light=True)`.
  Name `Order.style` (locket, lever back, omega) and declare what moves; a hinge pin, a snap or bodies under 0.4 mm
  apart with no solder are refused without castings, a style or the assembly.
- Remarks name only files the sign-off writes (`<design> PART n OF m ..`), and talk of parts or joining needs castings.
- On a finished model: `bench.split.needed(piece)`, then `split.propose` (a cut with peg and seat) and `split.write`.
  It does not see what moves inside one solid, nor what no buff reaches: you decide those.

## What is cast apart
- Two colours of gold, a part that must be polished or set where no tool reaches ([finish_plan](finish_plan.md)), a part
  that moves ([moving_parts](moving_parts.md)), and a thick mass beyond a thin neck, which the thin part cannot feed
  (`casting_design` CD-020). One casting otherwise (judgement).
- **Each part is its own body with its own place:** a peg or boss under the upper part and a seat in the lower one, shaped
  so it goes in one way only. A jeweller cast a two-tone flower ring this way, the top seating like a claw head, tacked
  by laser to hold it true, then soldered ([Ganoksin](https://www.ganoksin.com/article/tony-snodgrass-flower-ring/)).
- **Fit:** no sourced clearance. Model peg and hole at nominal size, leave the peg long, and write that the workshop
  fits it and trims the peg.
- Say on the spec sheet: the parts, their metals, the order of polishing, setting and joining.

## Order of work
- **When:** more than one part, or a stone, enamel or a spring.
- **Do:** 1 cast; 2 clean sprues, fit dry; 3 pre-polish what the joint hides ([finish_plan](finish_plan.md)); 4 solder or
  laser, highest-melting solder first, each later joint with an easier one [C, trade practice]; 5 enamel; 6 polish; 7 set;
  8 bought springs and pins last.
- **Check on the STL:** each part its own shell with its peg or seat; the tool can reach each joint.
- **Wrong:** a joint hidden under an earlier part (no torch or laser sees it): reorder or add an opening.

## Solder and laser joints
- **When:** parts meet on a face, a peg, or a butt seam.
- **Do:** model the faces touching ("light tight"): solder does not fill holes [B-C
  [Ganoksin](https://www.ganoksin.com/article/tips-how-to-master-soldering/), [GIA](https://www.gia.edu/articles/bench-tip-how-to-use-the-conduction-soldering-technique)].
  Laser reaches only what it sees; filler wire fills a gap, at more time [B
  [Stuller](https://stuller.com/benchjeweler/resources/bencharticles/view/solder-vs-laser-wire)].
- **Number:** solder joint 0.1 mm or less (general brazing clearance 0.025 to 0.20, C); laser alone bridged about 0.25 mm
  (one forum, C). Contact face 1.5 mm2 or more. [C]
- **Check on the STL:** put the parts in their places and measure the closest distance between the two faces.
- **Wrong:** a 0.3 mm gap filled with solder: porous, grey seam. Model the peg longer and fit it at the bench.

## Two-tone joints
- **When:** white and yellow or rose on one piece.
- **Do:** make each colour its own casting with a shoulder or groove between, so plating can be masked
  ([finish_plan](finish_plan.md)); give the solder's colour to the side that shows; say the karat of both.
- **Check on the STL:** a step or groove 0.2 to 0.4 mm at the colour border [C]. **Wrong:** a flush seam that shows a yellow
  line under rhodium.

## Sprues and the casting tree
- **When:** always for your own parts; the caster decides the final tree.
- **Do:** leave a pad on a hidden heavy face for the sprue (`casting_rules` `cast.sprue.*`, `rules_casting_design`), never on
  a polished face; say its place on the sheet. Resin patterns need more space between them than wax.
- **Number:** at least 6 mm of investment round the pattern to the flask wall; tree 13 to 19 mm under the fill line
  [B-C [Ganoksin](https://www.ganoksin.com/article/five-steps-for-successful-investing/)].
- **Check on the STL:** piece plus margin fits the flask (`machines.table`).

## Master to rubber mould to thirty equal castings
- **When:** the order is a series, or a set that must match (30 rings, a pair, links of a bracelet).
- **Do:** one finished master (highest polish, no flaw: every mark is copied); scale by the mould maker's shrinkage
  ([metal](metal_choice.md)); parting line on an edge or back; vents at high points; sprue inside a ring shank; no
  closed loops or deep undercuts that trap the rubber, or cast those parts apart
  [C [Orchid](https://orchid.ganoksin.com/t/making-good-molds/26635), [GIA](https://www.gia.edu/bench-tip-how-to-make-spiral-cut-rubber-molds)].
- **Number:** thirty from one mould: weigh every casting, set aside any more than 3 % off the middle one [C judgement].
- **Check on the STL:** can each surface be pulled from a two-part mould? wall thinner than 0.5 injects badly: ask [C].
- **Wrong:** a mould made from a rough master: thirty rough pieces. Stones set in the wax need a mould that holds them:
  `stones.md`.

## Large hollow pieces
- Walls, outlets and their sizes: [weight](weight.md), `casting_rules` `cast.hollow.core_bridge`; [sculpting](sculpting.md).
- **Closing an outlet:** solder a cast plug or the cut-out piece back, or cover it with a part or a stone
  ([Orchid](https://orchid.ganoksin.com/t/making-hollow-designs-for-casting/9707)). Cast the plug with the piece.
- **Never heat a sealed hollow:** the air can burst it. Leave a pin hole where it will not show until the last
  soldering is done ([Orchid](https://orchid.ganoksin.com/t/exploding-hollow-bodies/7657)).
- **Two shells or two lengths** (a bangle, a bead): a sleeve or lip on one half that enters the other locates them and
  backs the seam; model it, let the workshop fit it (judgement; no sourced length).
- Heavy solid or hollow: find the grams first ([weight](weight.md)).

## Polish access before assembly
- See [finish_plan](finish_plan.md): what a buff cannot reach after joining is polished first or left matte.

## Worked example: a two-tone flower ring, white petals on a yellow shank
1. **Look:** flower head, five petals, stone centre, shank split under it. Two castings: head (white), shank (yellow).
2. **Place:** a 1.6 mm peg under the head into a blind seat in the shank, flat on one side so it cannot turn.
3. **Joint:** faces touching, 2 mm2; easy solder for the last join; no stone before soldering.
4. **Order:** polish inside the petals, solder, rhodium on the head with the shank masked at the groove, set, final polish.
5. **Series of 30:** make the head and shank masters, two moulds; weigh the castings.

