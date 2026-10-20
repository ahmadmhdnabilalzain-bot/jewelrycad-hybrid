# Stone types: the customer's choice and what it does to the files (2026-10-20)

Founder requirement (ledger #43): after the photo is read, the engine offers the stone types that fit the
design. The customer picks one, and the choice changes the cast STL and how the factory casts it.

| Part | Where |
|---|---|
| Evidence (223 cited rows; AGREES 76 / CONFLICTS 10 / NEW 137 against the earlier knowledge bases) | [`knowledge/expert/stone_types/`](../knowledge/expert/stone_types/README.md) |
| Code | `engine/stone_policy.py`: `options_for(design_spec)` and `construction_rules(stone_type, cut, size, karat)` |
| Self-check | `engine/test_stone_policy.py` (offline, about 2 s). It builds one real head with `seats.py` from the policy's arguments |

Caveats:
- All sources were read through search excerpts, because direct page access was blocked.
- No published failure rates exist for stone-in-place casting.
- Values marked *engineering* are our own decisions (`ST-E*` rows).

## 1. Summary per stone type

"CIP" = cast in place (the stone goes into the resin before casting). "Max" = the largest stone the
engine casts in place; anything bigger is set after casting.

| Stone | CIP | Max | Burnout / flask | Durability → holder | Seat (cone from the axis, depth) | Tolerance | Tier |
|---|---|---|---|---|---|---|---|
| **Cubic zirconia** | yes | 8 mm | 630 / 600 °C, **no boric acid** | hard (Mohs 8–8.5, brittle): any holder except tension | 49.25°, 61.5 % | ±0.05 precision (commodity ±0.2) | budget |
| **Natural diamond** | yes, with care | 3 mm | 630 / 530 °C, boric acid | tough: everything incl. tension (14–18k) | 49.25°, 61.5 % | ±0.05 | luxury |
| **Lab-grown diamond** | yes, with care | 3 mm | 630 / 530 °C, boric acid | tough | 49.25°, 61.5 % | ±0.05 | mid |
| **Moissanite** | yes | 6 mm | 630 / 600 °C | tough | 49.25°, 61.5 % (diamond defaults) | ±0.05 (assumed) | budget-mid |
| Sapphire / ruby, natural | yes, with care (no glass-filled ruby) | 3 mm | 630 / 600 °C | tough | 48.3°, 65 % (measure native cuts) | ±0.2 | premium |
| Lab sapphire / ruby | yes | 5 mm | 630 / 600 °C | tough | 48.3°, 63 % | ±0.1 | budget-mid |
| Lab spinel | yes, with care | 5 mm | 630 / 600 °C | hard | 48°, 63 % | ±0.1 | budget |
| Garnet (red) | yes, with care (not tsavorite/demantoid) | 3 mm | 630 / 600 °C | hard | 48°, 65 % | ±0.2 | budget |
| **Emerald** | **no** (> 350 °C damages it) | none | | fragile: bezel/half-bezel, guarded corners, prongs ×1.15, 6 prongs ≥ 5 mm | 47°, 65 % | ±0.2 | premium |
| **Opal** | **no** (cracks at 150–300 °C) | none | | fragile: full bezel only | cabochon | ±0.2 | mid-premium |
| Tanzanite, topaz, peridot | no | none | | fragile | 47–48°, 65 % | ±0.2 | budget to mid-premium |
| Amethyst, aquamarine, tourmaline | no | none | | hard (no tension) | 47°, 65 % | ±0.2 | budget to mid |

**Karat** (all stones):

| Karat | Pour | Prongs and bezel walls | Tension |
|---|---|---|---|
| 14k | 905–960 °C | ×1.0 | allowed (tough stones) |
| 18k | 930–1000 °C | ×1.0 | allowed (tough stones) |
| 21k | ≈ 990–1040 °C (interpolated) | ×1.145 | never |
| 22k | 1030–1080 °C | ×1.216 | never |

- In 21k and 22k, stones ≥ 5 mm get 6 prongs.
- Stone-in-place in 21–22k: the flask stays at the low end because the metal is about 100 °C hotter.
- Rose gold's early quench makes stone-in-place risky.

## 2. How the choice changes the files

| | **Cast in place** (CZ, moissanite, diamond melee, lab corundum, ...) | **Set after casting** (emerald, opal, large diamonds, ...) |
|---|---|---|
| **Metal STL: seat** | cut to the stone's own shape: girdle + 0.03 mm, cone at the stone's pavilion angle | nominal seat: cup OD = stone, cone rim 0.74 × D (designer files) |
| **Metal STL: prongs** | notched by the stone cutter, tips closed 0.12 mm over the crown | straight and left long; the setter notches and trims them |
| **Metal STL: under the stone** | through-hole ≥ 0.4 mm, never blind; culet ≥ 0.5 mm clear | through-hole 0.45 × D, or a blind seat where the design has one |
| **Metal STL: spacing** | girdles ≥ 0.10 mm apart | 0.05 mm (designer pavé) |
| **Metal STL: holders** | no full bezels or collets | any holder the stone allows |
| **3DM** | gem solids on the Stones layer, named CAST-IN-PLACE | gem solids for reference and renders |
| **Spec sheet** | "STONES CAST IN PLACE" with the stone list, plus the casting schedule:<ul><li>stone-in-place gypsum investment, boric acid except with CZ</li><li>burnout ≤ 630 °C, so a low-temperature resin schedule</li><li>flask 480–600 °C, hold 1 h</li><li>pour by karat</li><li>cool ≥ 60 min, no hot quench</li><li>inspect every stone</li></ul> | "SET AFTER CASTING" with the stone list; standard casting |
| **Factory steps** | print → press the stones in → invest → burnout → cast → slow cool → clean, inspect, polish | print → invest → cast → pre-polish → set stones → polish |
| **Spec-sheet weight** | stone carats use the stone's density, e.g. CZ 5.8 vs diamond 3.52 (`export.Stone.extra["density"]`) | same |

One design can be partly cast in place. In a CZ-melee halo with a large natural centre stone, the melee is
cast in place and the centre is set after casting. `options_for` labels that option "partly cast in place".

## 3. What the customer sees (`options_for`)

The engine offers every stone type that comes in the photo's main colour. Each option carries:
- **labels:** price tier, durability, cast in place / set after casting, lab-made / natural
- pros and cons
- the changes it forces, e.g. "centre: tension → prong", "centre: thicker prongs"
- per-stone construction

Order:
1. the type the photo reader identified;
2. for a colourless main stone, the four diamond-look types (CZ, moissanite, lab and natural diamond);
3. then options that keep every setting as photographed;
4. in rings, durable before delicate;
5. then cheaper first.

The first option is marked `recommended`.

**Example.** A colourless solitaire (6.5 mm prong) with a pavé of 1.2 mm melee, in 18k. This is the
real output of `options_for`:

| Rank | Option | Labels |
|---|---|---|
| 1 | CZ (recommended) | budget · durable · cast in place |
| 2 | Moissanite | budget-mid · very durable · partly cast in place (6.5 mm is above the 6 mm limit, so the centre is set after casting) |
| 3 | Lab-grown diamond | mid · very durable · partly cast in place (melee in place, centre set after) |
| 4 | Natural diamond | luxury · very durable · partly cast in place |
| 5+ | Others | lab spinel, quartz, lab sapphire, natural sapphire, then topaz ("delicate", thicker prongs) |

## 4. What `seats.py` takes from the policy (issue #37, done)

`construction_rules()['seats_kwargs']` now carries everything the policy decides, for each `engine/seats.py`
setting function:
1. `prong_d`: the prong Ø scaled for karat and fragile stones (never below the 0.53 designer floor)
2. `cone_half_angle_deg`: the seat cone per pavilion (90° − pavilion)
3. `cast_in_place` + `seat_fit` (0.03) + `prong_overhang` (0.12): the cutter is the stone body, subtracted
   after the prongs and beads, so they are notched to the stone and their tips close over the crown.
   Blind seats and collets are rejected in this mode
4. `pitch` for hex pavé too (cast-in-place girdle gap 0.10)
5. `base_wall` / `lip_wall` for collets (only ever thicker than the designer 0.5 → 0.25)
6. `stone_type`, `pavilion_deg`, `crown_deg`: the 3DM gem body and the girdle height follow the stone

`seats_gaps` is empty for every faceted stone; only a cabochon gem body remains (bezel only).
`engine/test_stone_policy.py` builds every mode from `seats_kwargs` alone, and `engine/test_seats_policy.py`
measures each parameter back off the boolean result.
