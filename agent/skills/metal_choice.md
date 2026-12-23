# Skill: which metal and how heavy: 14k, 18k, 21k, 22k, 24k, platinum 950, sterling silver 925: wall, claw (prong), bezel, shrinkage, weight, print supports

Minimums in mm (`knowledge/expert/gold_production/karat_min_dimensions.csv`, rows `min.*.derived`; platinum and silver
rows from casting_rules):

| Metal | Wall, sheet | Claw | Bezel wall | Density g/cm³ (engine/export.py) | Also |
|---|---|---|---|---|---|
| 14k, 18k gold | 0.50 | 0.45 | 0.45 | engine_defaults `metals` | tension only in a hardened alloy |
| 21k gold | 0.62 | 0.52 | 0.56 | engine_defaults `metals` | no tension setting, no cast spring |
| 22k gold | 0.68 | 0.55 | 0.61 | engine_defaults `metals` | no tension setting, no cast spring |
| Platinum 950 | 0.8 (`cast.wall.shapeways_pt`, one caster) | as 18k or over (judgement) | as 18k (judgement) | 20.7 | 7 mm from wax to flask wall |
| Silver 925 | 0.6 matte, 0.8 high polish (`cast.wall.mat_ag`) | over the gold claw (judgement) | over 0.45 (judgement) | 10.36 | hinge knuckle wall 0.75 |

- **Weight** of the same model goes with density: platinum 950 is 2.0 x silver. Quote each metal from `weights_g`.
- **Claw or bezel in platinum or silver: no sourced size is known.** A bench forum says platinum alloys are much softer
  than gold and must be substantially thicker ([Orchid](https://orchid.ganoksin.com/t/platinum-engagement-ring/8350), one
  jeweller). No source: design heavier than the gold claw, write the size on the spec sheet as ours for the caster and setter to confirm.
- **One model for two metals**: build to the thicker floor of the two (judgement).
- **Too heavy**, in this order: hollow from behind (`bench.hollow`, `lighten`), pierce the hidden back, then thin walls
  down to the floor. Never take it from claws, shank bottom or hinges (judgement).
- **Shrinkage**: files go out at true size, scale 1.000; the factory compensates. Scale only when asked (gold 1.02,
  bench_setting `casting_design.shrinkage`). Printed resin cast direct shrinks 2 to 3 %, rubber-mould copies 6 to 12 %
  (SPB-120, SPB-121).
- **Polish** takes up to 0.2 (`allow.finish.stuller`): a polished part drawn at its floor ends under it, so give it that
  much more where the look allows.
- **Print supports** go on the back and inside, never on a polished face or in a seat; touch point about 0.35
  (`resin.supports.touch_form3`).
