# Skill: which metal and how heavy: 14k, 18k, 21k, 22k, 24k, platinum 950, sterling silver 925: wall, claw (prong), bezel, shrinkage, weight, print supports

Minimums in mm (`knowledge/expert/gold_production/karat_min_dimensions.csv`, walls: rows `min.*.derived`; gold claws and
bezels: the designer floors `engine/karat.py` enforces; platinum and silver rows from casting_rules):

| Metal | Wall, sheet | Claw | Bezel wall | Density g/cm³ (engine/export.py) | Also |
|---|---|---|---|---|---|
| 14k, 18k gold | 0.50 | 0.55 | 0.45 | engine_defaults `metals` | tension only in a hardened alloy |
| 21k gold | 0.62 | 0.65 | 0.60 | engine_defaults `metals` | no tension setting, no cast spring |
| 22k gold | 0.68 | 0.70 | 0.65 | engine_defaults `metals` | no tension setting, no cast spring |
| Platinum 950 | 0.8 (`cast.wall.shapeways_pt`, one caster) | 0.5 or more (note below) | as 18k (judgement) | 20.7 | 7 mm from wax to flask wall |
| Silver 925 | 0.6 matte, 0.8 high polish (`cast.wall.mat_ag`) | 0.5 or more (note below) | over 0.45 (judgement) | 10.36 | hinge knuckle wall 0.75 |

- **Claws and bezels, one number**: the table's gold figures are the ones to build to. The lower trade figures in
  `karat_min_dimensions.csv` (claw 0.45, 0.52, 0.55; bezel 0.56, 0.61 at 21k, 22k) are not built at.
- **Claws in platinum or silver**: one caster asks 0.5 for claws and small bezels and 0.8 for walls
  (<https://www.cooksongold.com/precious-metal-casting/design-guidelines>, search excerpt, UNCONFIRMED). For platinum one jeweller on a
  forum asks 0.8 to 0.9 (<https://www.pricescope.com/community/threads/platinum-prongs-costs-and-minimum-size-for-security.250877>):
  build 0.5 at least, and thicker where the look allows (UNCONFIRMED: one jeweller).
- **Weight** of the same model goes with density: platinum 950 is 2.0 x silver. Quote each metal from `weights_g`.
- No opened page gives a platinum or silver claw or bezel size: write yours on the spec sheet as ours, for the caster
  and setter to confirm.
- **Weight before design:** `python -m bench.grams` gives grams of a band, hoop, tube or plate from the sizes alone;
  run it when the order names a weight or a price, and change width, thickness or hollow before any modelling.
- **One model for two metals**: build to the thicker floor of the two (judgement).
- **Too heavy or too light:** what to change, in order: [weight](weight.md).
- **Shrinkage**: files go out at true size, scale 1.000; the factory compensates. Scale only when the factory asks, by its figure; typical
  1 % gold and silver (1.01), 2 % platinum (`vs.shrink_comp`). Printed resin cast direct shrinks 2 to 3 %, a rubber-mould master runs 6 to 12 % over (Stuller, `ffr.stuller.master_shrink`; some forum figures are higher or lower):
  never scale for it unasked, ask the mould maker's figure and use theirs
  (SPB-120, SPB-121).
- **Polish** takes about 0.1, up to 0.2 (`allow.finish.stuller`), but designer gauges are final: do not thicken them
  (`vs.finishing`). Optional +0.1 on plain broad polished faces only, never on wire or filigree.
- **Print supports** go on the back and inside, never on a polished face or in a seat; touch point about 0.35
  (`resin.supports.touch_form3`).
