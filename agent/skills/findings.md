# Skill: findings beyond rings: cufflinks, tie bar (tie clip), brooch pin, collar (torque), ear wire, omega and lever back, bracelet clasp and safety, how links move

Words asked with: back fitting, fastening, closure, pin stem and catch, hinge, French hook, leverback, omega clip,
figure-eight safety, safety chain, articulation. Joint calls and clasps: [clasps](clasps.md). "judgement" has no source:
never build a number from it.

**Which parts are bought and not cast:** chain and the clasps on it, jump and split rings, ear posts, backs, ear wires,
lever backs, hinge tube and pin, wire, sheet, solder. Never in the STL (`sizing_findings/cast_vs_bought.csv`): cast their seats.

## A cast head or pendant on a bought chain
- **What carries it:** the first link and ring each side hold the whole piece: their wire no thinner than the chain's own, 0.3 mm at
  least, whatever the photo's look asks (judgement; if the two clash, strength wins and the sheet says so).
- **Drawn ring in a groove:** a ring too thin to cast is a separate part of drawn wire. Draw its groove 0.02 mm wider all round;
  casting shrink takes about as much, so the note says: open the groove with a round bur until the ring drops in by itself,
  never thin the ring; solder fills 0.1 mm at most ([assembly](assembly.md)). The ring's own seam lies down in the groove.
- **End ring:** measure what the chain's link opens across: a usual 0.8 mm ring does not enter a fine cable link.
- **Wearable, in the parts list:** the chain order sheet of [hang](hang.md) in full; what the photo does not show is ASKED BEFORE PAYING.
  Clasp with karat and real spring; every joint soldered shut, hard solder first, before the stone; a pull at each. Cast part,
  chain, rings and clasp must add up to what was offered.
- **Thin places:** name every neck between two parts to `bench.neck.check` and put the measured one in the remarks: the wall figure on
  the sheet is an estimate and does not see it.

## Cufflinks (cuff links, sleeve buttons)
- **Photo:** face, stem, and the back that goes through the two buttonholes: swivel bar (T-bar), whale tail, or a chain
  with a second face. Both faces seen means chain link. Sizes and pairing: `design_craft.yaml#cufflink_construction`.
- **Build:** the face as a small closed pendant-like body (hollow back, [pendants](pendants.md)); then the stem; the swivel
  is bought and riveted, so cast only its two ears. Chain link: two faces and oval links, each link a separate body
  interlocked, or one soldered jump ring per end (`links.figure_eight`, `joints.jump_ring`).
- **Sizes:** swivel or chain about 12.7 mm long, swivel 12.7 to 16 mm (one bench forum, low confidence:
  <https://orchid.ganoksin.com/t/bar-and-chain-cufflinks-dimensions/30764>).
- **Measured on real pairs:** faces 10 to 19 mm, front to back 16 to 26 mm over all (V&A O378224 to O378228, O322130,
  O322132, gold, <https://collections.vam.ac.uk/>, grade A). A shirt cuff is four layers: ask its thickness, leave the
  stem that plus 2 mm clear (C).
- **Which back:** swivel (torpedo) or whale tail to pass one-handed, fixed back most secure and hardest to put in (C).
- **Check:** the back turns in line with the stem to pass a buttonhole (no wider than the stem in that pose), then turns
  across; the face clears the cloth. Make two, mirrored if the face has a direction. **Wrong:** a fixed T that cannot
  pass, a stem that bends, one cufflink not mirrored. **No tool** builds the swivel: say it, give the bought size.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Tie bar (tie clip, tie slide)
- A face bar with a clip or slide behind it gripping tie and shirt placket. Length: `design_craft.yaml#tie_bar_construction`
  (never wider than the tie). **Build:** the bar with `straps` or `bench.words` on it; two pads behind for a bought sprung
  clip (the spring is never cast). **Wrong:** a cast spring, a sharp back edge that cuts silk, a bar that sags. No tool
  builds the clip.

## Brooch pin (pin back, joint and catch, trombone catch)
- **Photo:** the pin is never seen from the front: decide where the top is from how the motif stands, then plan the back.
- **Where:** joint and catch across the **top third** of the brooch, seen from behind; lower, and it tips forward (a long narrow brooch carries its pin along its length, judgement)
  ([pinback placement](https://nancylthamilton.com/techniques/pin-or-brooch-backs/),
  [Ganoksin](https://www.ganoksin.com/article/pinback-placement-hints/)).
- **Which way the catch opens:** downward, so gravity keeps the stem in; catch on the left seen from behind for a
  right-handed wearer (same source). Do not set the joint so close to the catch that fingers cannot work the stem.
- **Two stems (double pin):** when one stem lets it rotate nose down: brooches wider than about 1.25 in (32 mm, a buying
  guide, low confidence: <https://knowmyitems.com/jewelry-watches/brooches-lapel-pins/>), or long ones that swing. Each stem
  at least three times the gap between the two (first source).
- **Mechanism:** the stem presses lightly **up into** the catch (the joint sets it, a stop under the stem) and never
  sticks out past the piece's outline; a long stem holds better, a short one misses the catch; safety (rollover) catch on
  anything valuable (C, [skyjems](https://skyjems.ca/pages/encyclopedia-pin-stem), [Ganoksin](https://www.ganoksin.com/article/pinback-placement-hints/)).
- **Build:** `bench.pin_catch.closure(host)` casts two pads for one stem, `failures` checks it swings
  ([pendants](pendants.md)). **No tool** places two stems: cast two pads pairs by calling it twice with `at`, and check
  clearance yourself. **Wrong:** pin at mid height or lower, catch opening up, no room to swing, stem through the front.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Collar (rigid necklace, torque, neck ring)
- It does not drape: it must be the **shape of the neck**, an oval wider than deep, the front dipping to the collarbone and
  the back rising (judgement: copy the photo's worn view). A flat circle stands off at the front and digs at the back.
- Listed rigid collars run about 125 to 150 mm across inside (<https://www.rocklove.com/products/star-wars-x-rocklove-ahsoka-tano-collar>);
  get the wearer's neck or a known length (14 in fits close, <https://www.joancee.com/size-guide.htm>) before building.
- **Build:** the outline as a path, the section round or flat (`cad/necklaces.py`, `straps`), a hinge at one side and clasp at
  the back (`joints.hinge`, `joints.box_clasp`) or an open torque whose ends pass the neck. **Wrong:** ends that
  scratch, a gap too small to get on, a flat circle, no hinge and no flex.
- **Not built yet:** nobody has built this recipe; treat its numbers as a start and check them on the piece.

## Ear wires, lever back, omega back, studs
- **French hook / fish hook** (bought): about 20 tall, wire 0.76 (20 to 22 ga, `earring_findings.csv` hook_gauge);
  `findings.french_hook`. Light drops only: a heavy drop slides it forward.
- **Lever back** (bought lever, cast eye on the drop): 16 mm tall, `joints.lever_back`. Closes behind the lobe; safer
  than a hook, adds little support.
- **Omega back** (post plus sprung clip): the one for wide or heavy earrings; `joints.omega_back(size=...)` with a post
  (`joints/earwire.py`). Clip and post are bought; the seat is cast on the flat of the back.
- **Stud:** `findings.ear_post`, friction or screw back; post above the centre of weight (`bench.hanging`); an ear climber instead near its lower end (`cad/earring_hoop.climber`). Weight an ear
  carries: [wearing](wearing.md). **Wrong:** a heavy earring on a hook, post low so it tips, a clip hitting stones.

## Bracelet and necklace clasp with safety; links that move
- Box clasp with tongue: `joints.box_clasp(width, safety=True)`, the bought figure-8 lever closes over a button on the other
  half ([safety catches](https://www.ross-simons.com/education/buying-guides/types-of-safety-clasps.html) (UNCONFIRMED: search preview)). Fold-over:
  `joints.fold_clasp`. Lobster: `joints.clasp_loops`. **Safety** (figure-8, or a safety chain bridging both ends) on every
  valuable, heavy or hinged piece: there is no sourced gram limit, so default to a safety when stones are set or the
  piece would be missed (judgement).
- Toggle and magnets: `design_craft.yaml#toggle_clasp_proportion`, `#magnetic_clasp_limit`.
- **Links must move both ways they need to:** a bracelet bends round the wrist and twists a little; a necklace also turns in
  its plane. Rigid runs of several links welded by an overlap make a line that stands off the arm. Each joint: a gap that
  stays open after casting (`CHECKLIST.md` Metal), a hinge pin or ring that cannot slip out, a stop so links do not fold
  onto stones. Build whole bracelets with `cad.bracelets` ([clasps](clasps.md)); check with `failures` and swing each joint.
  **Wrong:** links fused into one body, joints that fall apart, a line that will not lie round a wrist.
