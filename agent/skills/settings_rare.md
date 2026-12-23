# Skill: less common settings: fanned tapered baguettes, woven (trellis) head, scalloped halo, large cabochon, invisible (mystery) setting, tension, kite, trillion (trilliant), half moon, briolette

Common heads: [heads](heads.md), [stones](stones.md), [prongs](prongs_and_studs.md). Soft or brittle stones:
`bench_setting/engine_defaults.yaml#soft_gems`. Each row: what to see, what to build, what to check. "judgement" = no
source; never build a number from it. Where "no tool", say it in the remarks and ask for one.

## Fanned or tapered baguettes (ballerina, fan, sunburst)
- **See:** each stone narrows toward one end; the long axes meet at one point; metal lines between them or none.
- **Build:** find that point, then give each stone its own frame turned about it, pitch even by angle. Straight baguette:
  `seats.fancy_seat('baguette', L, W, frame, ..)` inside a channel wall or between bars
  (`bench_setting/rules_bezel_channel_flush.csv` BZ-046, about 0.2 between stones). A **tapered** baguette (trapezoid) has
  no cut in the seats: trace its outline for the seat, or it is **no tool**.
- **Check:** every stone touches its two bars or walls, none touches another; gaps even all round the fan. **Wrong:** all
  stones parallel, gaps opening like a wedge between equal rectangles, wall missing at the narrow end.

## Woven or trellis head (crossed claws)
- **See:** from the side the claws cross as an X; two or more levels of weave.
- **Build:** each claw is a swept wire (`bench.wires`) from foot to tip that goes over one and under the next; where two
  cross, let them overlap deeply enough to fuse (`CHECKLIST.md` Metal floors), never touch at a point. Tips and seat from
  `seats.prong_head` / `cad/heads.claw_head`. **Check:** `final_check` thin parts and voids; the culet clear of the
  crossings. **Wrong:** a plain basket with a rail, wires that only kiss, pinholes sealed inside the weave.

## Scalloped halo (flower halo, cut-down, shared-claw halo)
- **See:** the halo's outer edge is wavy, one lobe per small stone, often a claw or two between stones.
- **Build:** `seats.halo_head` makes a smooth ring: for scallops, trace the outer edge and make the plate yourself (a lobe
  centred on each stone, `bench.prism`), then seat the melee and add beads at the notches ([stones](stones.md)).
- **Check:** lobes as many as stones, equal; the wall round each girdle stays at the floor. **Wrong:** a round halo where
  the photo waves, a lobe count that differs from the stone count.

## Large cabochon (bombé, sugarloaf)
- **See:** dome height against width (a low dome under about half the width, a high one near it; gem-education sites
  disagree on cut-offs, low confidence: <https://naturalgemstones.com/education/cabochon-setting-techniques/>), flat or
  domed back, bezel, claws, or both.
- **Build:** `seats.cabochon_seat(L, W, ..)` then `seats.stone_rim` for the bezel: about a third of the stone's height
  inside it (BZ-015), more when the sides are near vertical, so the lip leans over and holds. A big one in claws takes
  four to six (V claws at points), never claws alone on a near-vertical side (judgement). Open the back under a
  translucent stone; keep it closed under foil. **Check:** wall all round, lip above the girdle edge. **Wrong:** a faceted
  seat under a flat back, a lip so low the stone lifts out, so high it hides the dome.

## Invisible (mystery) setting: WARN FIRST
- Stones sit edge to edge with no metal seen: each needs a **groove cut under its girdle**, made only for this
  ([Ganoksin](https://frontend.ganoksin.com/article/invisible-setting-process)); ordinary stones cannot be set this way,
  and a broken one is very hard to replace.
- **No tool** builds it. Say so to the customer and offer: a channel setting, or a tight pavé with very small beads
  (looks close, ordinary stones), [stones](stones.md). Never deliver grooved rails for ungrooved stones. The rail rules,
  if the customer supplies grooved stones: BZ-043 to BZ-045.

## Tension (and tension look)
- **See:** stone held between two ends of the band, no head, open below. **Only** Mohs 9 or more without flaws
  (diamond, sapphire, ruby, moissanite; `stone_types/rules.csv` ST-090 to ST-095), 18k or 14k in a work-hardened alloy,
  never 21k or 22k (`gold_production/engine_defaults.yaml` tension_setting). A cast band does not spring back like forged
  metal ([bench forum](https://orchid.ganoksin.com/t/making-a-tension-ring-help/12064)): warn, and offer the **look** with
  a hidden bar or two claws under the stone.
- **Build:** `seats.tension_head` with `shank`. **Check:** the girdle notch on both ends. **Wrong:** a CZ or emerald in it.

## Points and odd outlines
| Cut | See | Hold it with | Tool |
|---|---|---|---|
| Trillion | three sides, often bowed | a V claw on each of the three points (BZ-061), or a bezel | `fancy_seat('trillion')`, `claw_head(v_tips=True)` |
| Kite | four sides, two short and two long | V claws on the points, the long point most exposed | `fancy_seat('lozenge')` if symmetric; a true kite has **no cut** |
| Half moon | one straight edge, one half round; often a pair at the sides | claws at the two corners (V), one or two on the curve, or a bezel | **no tool**: bezel from the traced outline |
| Briolette | faceted drop, no table, drilled at the top | a cap or a wire through the hole, hung free, never claws | **no tool**; cast a cap with an eye, or buy a pinch bail |

Check that the girdle rests all round, every point is covered and the culet is free. Wrong: a bare sharp point, a round
claw at a corner, a briolette drawn as a pear held in claws.
