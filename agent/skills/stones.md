# Stones: set before or after casting

Owner of the rules: `engine/stone_policy.py` (rows in `knowledge/expert/stone_types/rules.csv`). A finished piece is
checked by `engine/bench/stone_plan.py`, which `checklist.sign_off` runs from the order:

    Order('ring', '18k', 'rose', inner_diameter_mm=17.35, stone='cz', before_casting=False)
    rep['stone_plan']   # stone, way, steps, notes, problems (a problem makes the piece not castable)

## Which way
- **After casting (the default).** The setter cuts the bearings. Works for every stone, size and setting. Seats are
  `seats.*` with `cast_in_place=False`: nominal cone rim 0.74 x D, through-hole, straight prongs left long.
- **Before casting** (pressed into the printed resin): only heat-safe stones, up to the size limit (CZ 8 mm, moissanite
  6, lab corundum and spinel 5, diamond, ruby, sapphire and garnet 3; ST-E05), never bezel, collet, tension or
  invisible (CIP-037, CIP-031), never large or expensive stones (CIP-038). Never: emerald, opal, tanzanite, topaz,
  amethyst, peridot, aquamarine, tourmaline, and black or blue diamond.
- **Rose gold cast in place is high risk** (the early quench it wants cracks stones, CIP-050). Choose after.

## Cubic zirconia cast in place, worked through
| What | Value | Row |
|---|---|---|
| Seat | the stone's own shape, girdle + 0.03 mm, cut after the prongs (they are notched by it) | CD-070, CIP-035 |
| Prongs | tips close over the crown by 0.12 mm in the print: nobody sets them later | ST-E06 |
| Girdles | 0.10 mm apart, never touching | CIP-029/030 |
| Under the stone | open through-hole, 0.4 mm or more, never blind | CIP-031/032/034 |
| Resin | its maker's low-temperature schedule; the standard 740-750 °C burnout destroys stones | CIP-024 |
| Investment | stone-in-place gypsum, **no boric acid** (dulls CZ), not phosphate-bonded | CIP-023 |
| Burnout | 630 °C at most | ST-E07 |
| Flask at the pour | 600 °C at most; raise the metal temperature, not the flask, to fill | CIP-014 |
| Quench | none: cool in the flask 60 min or more, knock out cold | CIP-016/017 |
| Coloured CZ | can darken in a reducing atmosphere: heat-resistant grades | CIP-062-064 |
| Plating | not in the knowledge. Decided: plate after casting and polishing, as for any piece; inspect every stone first | |

After casting, inspect every stone (cracks, clouding, frosting), tighten prongs, polish.

## Diamond and others
| Stone | Before casting | Flask max | Boric acid |
|---|---|---|---|
| Diamond (natural, lab) | with care, 3 mm, clean stones | 530 °C | yes |
| Moissanite | yes, 6 mm | 600 °C | yes |
| Sapphire, ruby | with care, 3 mm | 600 °C | yes |
| Lab corundum / lab spinel | yes, 5 mm / with care, 5 mm | 600 °C | yes |
| Garnet | with care, 3 mm | 600 °C | yes |

## What the check measures on the delivered mesh
Before casting: stone volume inside metal (a printed seat must take the stone), a free way under the culet, metal over
the crown, girdle gaps. After casting: a seat already closed over the crown is refused. Limit of the check: it reads the
geometry, not the stones the factory bought; buy them before printing and test-fit a printed seat (ST-E04).
