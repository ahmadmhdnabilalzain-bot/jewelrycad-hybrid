# Stone types: what the customer's stone choice does to the construction (2026-10-20)

Founder requirement (ledger #43): after the photo is read, the engine offers the stone types that fit the
design. The customer picks one, and **the choice changes the STL and how the piece is cast**. This folder is
the evidence; `engine/stone_policy.py` is the code that applies it. `analysis/STONE_TYPES.md` is the
one-page summary.

| File | What it holds |
|---|---|
| `rules.csv` | 223 cited rows. `CIP-*` = stone-in-place casting (93). `ST-*` = proportions, optics, hardness, toughness, heat, holders, seat tolerances, prices (122). `ST-E*` = the engine's own engineering decisions, each with the source it rests on (8) |

Columns: `id, stone_type, topic, parameter, value, value_min, value_max, unit, condition, source_name,
source_url, confidence, evidence, verdict, compared_with, notes`.

- **verdict** compares each row with the earlier knowledge bases, which are named in `compared_with`:
  - `gems_settings` (GS: `SIM-*`, `LAB-*`, `TOL-*`, `SPB-*`)
  - `bench_setting` (`CD-*`, `BZ-*`, `PR-*`, `PV-*`)
  - `metals_casting` (`cast.sip.*`, `alloy.*`)
  - the designer conventions
- **Totals:** AGREES 76 · CONFLICTS 10 · NEW 137.
- `engine/test_stone_policy.py` checks every row (unique id, http source, H/M/L confidence, valid verdict,
  min ≤ max). It also checks that every id `stone_policy.py` cites exists in some knowledge CSV.

## 0. How the numbers were sourced (read first)

- **No page could be opened directly.** The egress proxy refused riogrande.com, gia.edu, ganoksin.com,
  santafesymposium.org, romanoff.com and charlesandcolvard.com (403, or a DNS failure), as it did for the
  earlier knowledge bases.
  - Every row comes from web-search excerpts that quote the named page (`evidence = search-excerpt`).
  - The 9 rows marked `derived` are our own engineering decisions.
- **Confidence:**
  - H = primary source or ≥ 2 agreeing sources (81 rows)
  - M = one reputable source (100 rows)
  - L = forum, retailer or inference (42 rows)
- **Dropped:** rows the research could not tie to any source were left out:
  - refractive indices of spinel, garnet, topaz, tourmaline, peridot, tanzanite and opal;
  - a moissanite size tolerance;
  - any numeric rule for thickening prongs on soft stones.

  They are listed under §5.
- **Free sources only:**
  - GIA care and durability pages, GIA Gems & Gemology
  - Rio Grande instruction sheets, Stuller articles and CAD/CAM standards
  - Romanoff / R&R, Cousins Gold Star, Legor and Heraeus data sheets
  - Santa Fe Symposium abstracts
  - Ganoksin articles and forum
  - JCK, academic papers
  - retailers for prices only

  No paywalled or pirated copies were used. The Santa Fe Symposium full papers were not reachable; only
  their abstracts were used.

## 1. Cast in place: verdict per stone (gold 14–22k)

Stone-in-place casting: the stones sit in the wax/resin pattern, go through investing, burnout and the
pour, and come out set. **Founder's starting points** are in the "founder" column, with the verified
verdict next to it.

| Stone | Founder | Verified | Max burnout / flask at pour | Key condition | Rows |
|---|---|---|---|---|---|
| Cubic zirconia | generally yes | **yes** | 630 / 550–600 °C | **No boric acid** (dulls CZ). Clouding is reported in gypsum fumes. Coloured CZ can darken in a reducing atmosphere: use heat-resistant grades | CIP-002, 007, 062–064 |
| Natural diamond | yes, with care | **yes, with care** | 630 / 480–530 °C | 0.5–2 % boric acid. Frosts above about 630–700 °C (facet etching after 1 h at 700 °C). Included or fracture-filled stones crack. Small clean stones only | CIP-001, 006, 010, 051–053 |
| Lab-grown diamond | yes, with care | **yes, with care** | same as natural | No casting-specific data; chemically diamond. Some as-grown CVD stones change colour reversibly from about 450 °C: regrade after casting | CIP-054–057 |
| Moissanite | usually yes | **yes** | 630 (investment-limited) / 600 °C | Stable far above casting heat. 4–6 mm stones were cast in karat gold (Hoover & Strong trial). It glows red/yellow while hot and recovers. **Colour-treated moissanite: no** | CIP-058–061 |
| Sapphire / ruby (natural) | (coloured) | **yes, with care** | 630 / 550–600 °C | Clean, untreated or heat-only stones. **Lead-glass-filled ruby: no** | CIP-066, 067 |
| Lab sapphire / ruby | (coloured) | **yes** | 630 / 550–600 °C | Clean and calibrated: the most reliable coloured stone to cast in place | CIP-066, 068 |
| Lab spinel | (coloured) | **yes, with care** | 630 °C | Some colours fade | CIP-076 |
| Garnet (almandine, pyrope, rhodolite) | (coloured) | **yes, with care** | 630 °C | **Tsavorite and demantoid: no** (heat-sensitive) | CIP-074, 075 |
| Emerald | no | **no** | damaged > 350 °C | Fissures; oil/resin fillers carbonise. Schuster (SFS 1999) grouped it with diamond, but Rio Grande, GIA and the UPTC study disagree, and the UPTC fix needs a 398 °C alloy | CIP-069–071 |
| Opal | no | **no** | cracks at 150–300 °C | Contains water | CIP-072, 073 |
| Amethyst / quartz | (coloured) | **no** | yellows > 440 °C; cracks at 573 °C (α→β) | | CIP-080, 081 |
| Topaz | (coloured) | **no** | treated colour lost at 200–300 °C | Perfect cleavage | CIP-078, 079 |
| Peridot | (coloured) | **no** | oxidises from 500–600 °C | Thermal shock | CIP-084, 085 |
| Tanzanite | (coloured) | **no** | fades above its 500–550 °C treatment | Cleavage | CIP-086, 087 |
| Aquamarine | (coloured) | **no** | colour shifts at 400–450 °C | Rio Grande: "not for production" | CIP-088, 089 |
| Tourmaline | (coloured) | **no** (engine) | one study cast it at 550 °C | **Conflict:** SWU 2017 says it is castable; Rio Grande says unsuitable. The engine follows Rio Grande for production | CIP-082, 083, 091 |

**The process rules** apply to every cast-in-place stone. The engine writes them on the spec sheet.

| Rule | Value | Rows |
|---|---|---|
| Burnout cap | **630 °C**: R&R Solitaire, Cousins Gem Set and SRS Stone Cast all cap there. Schuster's 680 °C for CZ/corundum is a single source, not used | CIP-001–005, ST-E07 |
| Investment | Stone-in-place gypsum investment with 0.5–2 % boric acid (none with CZ). Not phosphate-bonded, and not ordinary Ultra-Vest (760 °C) | CIP-006, 007, 022, 023 |
| Castable resin | The standard resin schedule (740–750 °C) exceeds the cap. The factory needs the resin maker's low-temperature schedule, because the resin must burn out clean at ≤ 630 °C | CIP-024 |
| Flask at the pour | Diamond 480–530 °C, others 550–600 °C. Hold ≥ 1 h at the casting temperature (the flask core lags the kiln by 45–60 min). Raise the **metal** temperature for fill, not the flask | CIP-010, 011, 013, 014 |
| Cooling | Cool in the flask ≥ 60 min, knock out cold, never quench hot. **Conflict:** Legor allows a quench after 45–60 min; Hoover & Strong quenches diamond-only flasks after 20 min. The engine takes the strict rule | CIP-015–018 |
| Gold pour | 14k 905–960 · 18k 930–1000 · 21k ≈ 990–1040 (interpolated, L) · 22k 1030–1080 °C | CIP-043–049 |
| Higher karat | 22k pours about 110–160 °C hotter than 14k: more heat into the stones. Rose gold's early quench cracks stones (SFS 2015) | CIP-049, 050 |
| Design | <ul><li>Girdles never touch</li><li>Stone open to the investment top and bottom (culet hole open)</li><li>Tight seat</li><li>No full bezels: they broke most often</li><li>Small, inexpensive stones</li></ul> | CIP-029–041 |
| Failure rates | **None published.** Only anecdotes: about 20 % of stones lost at one wax-set shop with poor technique; 10 ct of diamonds shattered by a fast quench. The SFS papers that may hold numbers were paywalled | CIP-019, 025–027 |

## 2. Proportions and calibrated sizes

| Stone | Cut used for the seat | Notes | Rows |
|---|---|---|---|
| Natural diamond | pavilion 40.6–41.8°, crown 34.5°, depth 59–62.5 %, table 53–58 % | GIA Excellent ranges | ST-001–005 |
| Lab-grown diamond | same as natural | No source shows deeper cuts or thicker girdles | ST-006, 007 |
| CZ | diamond defaults | Premium CZ (Swarovski Pure Brilliance) "follows GIA standards". Commodity CZ is "often poorer"; no evidence of systematically thicker girdles | ST-011, 012 |
| Moissanite | diamond defaults (L) | No published Forever One proportions. Table ⟂ optic axis. A 6.5 mm stone is 0.88 ct (1.00 ct DEW): **size seats by mm, never by carat** | ST-008–010 |
| Corundum | depth 65 % (55–80 %), pavilion depth 42–47 % → pavilion ≈ 41.7° | Native cuts: bulged, off-centre culet. **Measure the stone** | ST-013–016 |
| Low-RI stones (quartz, beryl, topaz, tourmaline) | pavilion 43°, depth 65 % | Pavilion must exceed the critical angle → steeper, deeper | ST-018, 026, 027, 029 |

**Calibrated tolerance:**
- Diamond and lab melee: ±0.05 mm (ST-121).
- Precision CZ: ±0.02–0.05 mm (ST-117). Commodity CZ is ±0.2 mm (ST-118): buy precision stones for
  cast in place.
- Coloured stones: ±0.2 mm under 1 ct and ±0.3 mm over 1 ct (ST-119/120).
- Moissanite: no tolerance published; the engine assumes ±0.05 mm.

What this does to the seat:
- The engine sets the seat cone to 90° − pavilion angle from the axis: diamond 49.25° (`seats.py` uses 50°),
  corundum 48.3°, low-RI stones 47°.
- Depth and culet clearance come from the stone type's pavilion depth.

## 3. Hardness and toughness decide the holder

| Stone | Mohs | Toughness (GIA) | K_IC (MPa·m½) | Engine class | Rows |
|---|---|---|---|---|---|
| Diamond (natural/lab) | 10 | good (cleavage) | ≈ 4 (3.4–8) | tough | ST-037, 038, 053–055 |
| Moissanite | 9.25 | good–excellent | 2–3.8 (SiC ceramic) | tough | ST-039, 058, 059 |
| Corundum | 9 | excellent | up to 4.24 | tough | ST-041, 056, 057 |
| CZ | 8–8.5 | brittle (no grade found) | 1.4–1.6 | hard | ST-040, 060, 061 |
| Spinel | 8 | good | | hard | ST-045, 065 |
| Topaz | 8 | **poor** (perfect cleavage) | | fragile | ST-046, 066 |
| Beryl / aquamarine | 7.5–8 | good (not confirmed) | | hard | ST-051, 071 |
| Emerald | 7.5–8 | fair–good, but fissured and filled | | fragile | ST-042, 062 |
| Tourmaline | 7–7.5 | fair | | hard | ST-048, 068 |
| Quartz | 7 | good (L) | | hard | ST-047, 067 |
| Garnet | 6.5–7.5 | fair–good | | hard | ST-044, 064 |
| Peridot | 6.5–7 | fair–good | | fragile | ST-049, 069 |
| Tanzanite | 6–7 | poor–fair (cleavage) | | fragile | ST-050, 070 |
| Opal | 5–6.5 | very poor–fair | | fragile | ST-043, 063 |

Engine rules (`durability()` and `construction_rules()`):
- **Tension** only for Mohs ≥ 9 with good toughness (diamond, moissanite, corundum; ST-090–095, SPB-116),
  and never in 21–22k (too soft to hold the spring).
- **Fragile stones** (mean Mohs < 7, poor toughness, cleavage, or fissured):
  - bezel or protected holder;
  - prongs **×1.15** and ≥ 6 prongs on stones ≥ 5 mm;
  - corners and points guarded;
  - no tension or thin claws;
  - occasional-wear advice for rings.

  The ×1.15 is ST-E03, an engineering pick: no free source gives a number (the dropped ST-101 is
  "not found").
- **Opal:** full bezel only.
- **Karat:** prongs and bezel walls scale by (HV18 / HVk)^⅓: 21k ×1.145 and 22k ×1.216 (ST-E01, ST-E02,
  BZ-009). 22k is 75 HV annealed against 135 HV for 18k.
- **Never below the designer floors** (prong ≥ 0.53, CONVENTIONS §3).

## 4. Seat tolerances: setter-set vs cast in place

| | Setter-set | Cast in place |
|---|---|---|
| Seat in the STL | nominal: cup OD = stone, cone rim 0.74 × D (designer files) | the stone's own cutter, girdle + 0.03 mm (ST-E04, engineering: **no published resin tolerance**, ST-113–115) |
| Prongs | straight, left long; the setter notches 1/3–1/2 of the prong (ST-103–105, PR-002) and trims | already notched by the stone cutter, tips 0.12 over the crown (ST-E06) |
| Girdle gap | 0.05 (designer pavé) | ≥ 0.10 (CIP-030, L: no source gives a number) |
| Culet | through-hole 0.3–0.5 × D, or blind seats allowed | through-hole required, ≥ 0.4 mm (CIP-034, ST-E08) |
| Bezel/collet | yes | no (CIP-037) |
| Max stone | any | CZ 8 · moissanite 6 · lab corundum / lab spinel 5 · diamond, natural corundum, garnet 3 mm (ST-E05; CIP-038/039) |
| Printed prongs | | Formlabs: print prongs ≥ 2 mm longer than needed when the setter closes them (ST-102). Not used for cast in place |

## 5. Compared with the earlier knowledge bases

**AGREES:**
- the Rio Grande suitable and unsuitable lists (CD-067, `cast.sip.unsuitable`);
- the 630 °C Romanoff cap and the Schuster temperatures;
- boric acid and girdle gap;
- the culet hole (CD-068) and seat fit (CD-070);
- the soft-gem table (BZ-052…060);
- tension ≥ Mohs 9 (SPB-116);
- the lab-grown density and cut (LAB-001/002);
- moissanite DEW (SIM-001/004).

**CONFLICTS (10):**
- **Quench:** Cousins (no quench, CIP-016) and Hoover & Strong (20 min, CIP-018) vs Legor's 45–60 min
  (`cast.sip.cool`). The engine takes the strict rule.
- **22k liquidus:** 1000 °C (CIP-046) vs Cooksongold's 965–980 °C. Alloy-dependent.
- **14k pour:** 905–960 °C (CIP-048) vs Cooksongold's 930–1020 °C. Alloy-dependent; the engine uses the
  CIP row.
- **Approved stones:** Ganoksin allows only diamond, corundum and CZ (CIP-092) vs Rio Grande's wider list
  (CD-067). The engine follows Rio Grande, with care.
- **Prong notch:** 1/3 of the prong (ST-103) vs 40–50 % (PR-002). A bench step; the STL carries no notch.
- **CZ clouding** (ST-112) vs CZ listed as safe (CD-067). Kept as a con and as the no-boric-acid rule.
- **CZ tolerance:** ±0.2 mm (ST-118) vs ±0.05 mm (TOL-002). Commodity vs precision stones.
- **Coloured tolerance:** ±0.2/0.3 mm (ST-119/120) vs ±0.1/0.2 mm (TOL-005/006). The engine uses the wider
  figures.

**NEW:**
- per-stone heat thresholds;
- the gold pour by karat for 21k;
- the resin-burnout clash;
- holder classes;
- prices;
- the engineering rows.

**Designer files:** the training STLs never contain stones (CONVENTIONS §1), so they cannot show whether
a piece was cast in place. Their prong and seat gauges stay the floors.

**Gaps:**
- no published failure rates;
- no resin seat tolerance;
- no numbers for soft-stone prong thickening;
- no 21k data sheet;
- no Forever One or CZ proportions;
- no moissanite tolerance;
- refractive indices of 7 coloured stones unconfirmed.

Close these when a source becomes reachable.

## 6. Prices (labels for the UI only)

| Type | ≈ USD/ct, 1 ct round | Tier | Rows |
|---|---|---|---|
| CZ | ≈ $20 | budget | ST-124 |
| Moissanite | ≈ $390 | budget-mid | ST-125 |
| Lab-grown diamond | ≈ $350 (178–670) | mid | ST-126 |
| Sapphire | $1,000–2,000 | premium | ST-128 |
| Emerald | ≈ $2,000 | premium | ST-130 |
| Ruby | ≈ $2,500 (very wide range) | premium | ST-129 |
| Natural diamond | ≈ $5,350 (G VS2, Aug 2026) | luxury | ST-127 |

Tier bands (ST-131): budget < $100/ct · mid $100–1,000 · premium $1,000–5,000 · luxury > $5,000.
