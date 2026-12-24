# Gemstones and stone settings: expert knowledge (2026-10-20)

This is what the engine needs to **pick a stone, build its gem solid and seat cutter, and build the metal
that holds it**. It is written the way a jewelry CAD designer with 20+ years of experience works. Every
number lives in a CSV row with `value`, `unit`, `applies_to`, `source_url`, `source_name` and `confidence`.
This page is the readable guide; the CSVs are what the code loads.

**Founder rule:** where web research and our measured designer files disagree, **the designers'
production-proven files win**. Section 6 lists every comparison.

## 0. Read this first: how the numbers were sourced

- **No source page was opened directly.** The environment's network policy blocked every reference host
  (403 from the egress proxy): stuller.com, riogrande.com, gia.edu, ganoksin.com, gemsociety.org, mjsa.org,
  jckonline.com and wikipedia.org. Every row was taken from web-search results that quote or summarise
  the named page, and its `notes` say so ("search excerpt"). The `source_url` is the page the excerpt
  came from.
- **Confidence:** **H** = a primary source (GIA, AGS, Stuller production standards, a JCK/Ganoksin
  how-to) or ≥ 2 agreeing sources; **M** = one reputable secondary source; **L** = a single retailer,
  forum post or inference.
- **Before the engine relies on an L row, re-check it against the live page.** That needs the hosts
  above allowed in the environment's network settings.
- **Conflicts are kept, not resolved silently.** A row that disagrees with another says
  `CONFLICT with <id>` in `notes`: 162 such rows in total.
- **Self-check:** `python check_tables.py` validates every row (numeric value, min ≤ value ≤ max, http
  source, H/M/L confidence, unique ids, a valid verdict in the comparison table). CI does not run it yet
  because CI only collects `tools/test_*.py`, which is outside this folder.

## 1. Files

| File | Rows | What it holds |
|---|---|---|
| `cuts_mm_carat.csv` | 258 | mm ↔ carat for 12 cuts; weight-estimation factors (ct/mm³); girdle correction factors |
| `cut_proportions.csv` | 184 | L:W, table %, depth %, crown/pavilion angles and depths, girdle and culet grades, coloured-gem pavilion angle by refractive index |
| `calibrated_sizes.csv` | 422 | melee sieve chart (sieve ↔ mm ↔ ct ↔ stones/ct), calibrated melee, tolerances; coloured calibrated sizes per shape; specific gravities; lab-grown and simulant conventions |
| `settings_prong_bezel.csv` | 182 | prong/claw, V-tip, basket, gallery, bezel, half-bezel, tube, cluster, halo, tension; allowances and shrinkage |
| `settings_pave_channel.csv` | 143 | bead/French/micro pavé, channel, bar, invisible, flush/gypsy, seat-cutter parameters, castability floors |
| `vs_designer_files.csv` | 40 | research vs our measured designer files: AGREES / CONFLICTS / NEW, plus the rule the engine uses |
| `check_tables.py` | | table self-check |

The settings tables have a `cad_or_bench` column: **CAD** = the model must provide it; **BENCH** = the
setter does it; **BOTH** = modelled roughly in CAD and finished at the bench.

## 2. Stones: size and shape

### 2.1 Carat from mm (all cuts)

`ct = L × W × depth × factor` (rounds and ovals use the average diameter squared). Source: Esslinger,
GoodCalculators and Omni, cross-checked with Haywoods.

| Cut | Factor (ct/mm³) | Notes |
|---|---|---|
| Round brilliant | 0.0061 | H. Our check: DiamDB measured averages are +1.8 to +2.4 % against this factor |
| Oval | 0.0062 | H |
| Emerald / radiant | 0.0080 / 0.0092 / 0.0100 / 0.0106 at L:W 1.0 / 1.5 / 2.0 / 2.5 | Radiant conflict: a fixed 0.0081–0.0084 (USCalculators, L) |
| Pear | 0.00615 / 0.0060 / 0.0059 / 0.00575 at 1.25 / 1.5 / 1.66 / 2.0 | |
| Marquise | 0.00565 / 0.0058 / 0.00585 / 0.00595 at 1.5 / 2.0 / 2.5 / 3.0 | |
| Princess | 0.0083 | |
| Cushion | 0.00815 | conflict: 0.0082 (L) |
| Asscher | 0.0080 | |
| Heart | 0.0059 | |
| Trillion | 0.0057 | |
| Baguette | 0.00915 | conflict: 0.0096 (L) |

**Girdle correction** (GCAL, M): multiply the formula weight by 1.00 for thin to medium girdles. The
factors rise to 1.10 (round < 1.25 ct), 1.07 (round > 1.25 ct) and 1.11 (fancy shapes) for extremely
thick girdles. Esslinger says +3–8 %; Omni says 1–3 %; both are kept.

**Round mm at standard weights** (DiamDB measured averages): 0.25 ct 4.09 · 0.50 5.16 · 0.75 5.91 ·
**1.00 6.50** · 1.25 7.00 · 1.50 7.44 · 2.00 8.19 · 3.00 9.37 · 4.00 10.32 · 5.00 11.11. The 1 ct
diameter conflicts across charts: 6.3 (Brilliant Earth), 6.4 (Diamonds.pro), 6.5 (DiamDB, MID).
**Engine: use 6.5, the measured average.**

Fancy-shape L × W at 0.25–3 ct is in the CSV at fixed ratios (emerald 1.35, oval 1.50, pear 1.66,
marquise 2.00, square shapes 1.00). Baguettes are given as carat at 3×1.5, 4×2, 5×2.5 and 6×3.

**Melee is cut deeper.** Stuller's small classes (0.0075–0.02 ct) are 12–20 % lighter than the 61 % depth
formula predicts. Use the sieve-chart weights in §2.3 for melee, not the formula.

### 2.2 Proportions for gem solids and seat cutters

A gem solid needs a girdle outline (from L:W), table %, crown height %, girdle thickness % and pavilion
depth %. The defaults below come from `cut_proportions.csv`. **Only the round brilliant has lab standards**
(GIA's cut grade and the AGS proportion system). Fancy-shape numbers are trade conventions.

| Cut | L:W | Table % | Crown h % | Girdle % | Pavilion d % | Total depth % |
|---|---|---|---|---|---|---|
| Round | 1.00 | 56 | 15.0 (crown angle 34.5°) | 3.5 | 43.1 (pavilion angle 40.8°) | ≈ 61.5 |
| Oval | 1.40 (1.30–1.50) | 58 | ≈ 14* | 3.5 | ≈ 43* | 61 |
| Pear | 1.60 (1.50–1.75) | 58 | ≈ 14* | 3.5 | ≈ 44* | 61 |
| Marquise | 2.00 (1.75–2.25) | 58 | ≈ 14* | 3.5 | ≈ 43* | 60–61 |
| Heart | 1.00 | 59 | ≈ 14* | 3.5 | ≈ 44* | 61 |
| Cushion | 1.02 square / 1.20 elongated | 61.5 | ≈ 13* | 3.5 | ≈ 49* | 65 |
| Radiant | 1.25 | 65 | ≈ 12* | 3.5 | ≈ 49* | 64 |
| Princess | 1.02 | 67 | ≈ 10* | 3.5 | ≈ 57* | 70 |
| Emerald | 1.40 | 64 | ≈ 12* | 3.5 | ≈ 49* | 63 |
| Asscher | 1.02 | 63.5 | ≈ 12* | 3.5 | ≈ 50* | 64 |
| Trillion | 1.05 | 60 | ≈ 8* | 2.5 | ≈ 30* | 40 (L) |
| Baguette | from the calibrated size | — | — | — | — | not found; reuse the emerald step profile |

\* **Not sourced: engine defaults.** No source gives crown and pavilion depth for fancy shapes. These
split each shape's sourced total depth in the round's crown:pavilion ratio, or by the step-cut angles
for emerald and asscher.

- **Girdle:** the % above is measured at the thick (bezel) position. Valleys run about 1.7 points
  thinner. The seat-cutter girdle band is 3.5–4.2 % of the diameter, 5 % at most (SC005, SC006).
- **Culet:** none or pointed on modern cuts.
- **Step cuts:** 3 crown and 3 pavilion steps; pavilion step angles flatten from about 48° to 27°
  toward the culet.
- **Coloured stones** are cut deeper: total depth 65 % (60–70 %, JCK; forums say 65–80 %).
  - Pavilion angle by refractive index (International Gem Society): 43° below RI 1.6 (quartz, beryl);
    42° for 1.6–1.8 (topaz, tourmaline, spinel, garnet, corundum); 41° near 2.0.
  - Sources conflict by 1–3° on quartz, sapphire, topaz and beryl.
  - In CAD: pavilion depth % ≈ tan(pavilion angle)/2.
- **Native-cut** natural coloured stones are irregular and often bulged. Use the measured stone, not a
  table, for the seat.

### 2.3 Calibrated sizes: snap list

- **Diamond melee (round):** 0.8, 0.9, 1.0, 1.1, 1.15, 1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5, 1.6, 1.7,
  1.75, 1.8, 1.9, 2.0 … 3.3 mm. Steps are 0.05 mm below 1.5 mm and 0.1 mm above.
  - Tolerance ±0.05 mm (Stuller calibrated and lab-grown melee; a third-party ±0.10 is recorded as a
    conflict).
  - Weight per stone and stones per carat: the melee-express and Imperial Facets rows (they agree).
  - Sieve ↔ mm: +0 ≈ 1.10, 1.5 ≈ 1.20, 2.5 ≈ 1.30, 3.5 ≈ 1.40, 4.5 ≈ 1.50, 6 ≈ 1.70, 6.5 ≈ 1.80,
    7 ≈ 1.90, 9 ≈ 2.30, 10 ≈ 2.50, 11 ≈ 2.70 (H).
  - GIA: melee is under 0.20 ct. Where "stars" end and "melee" begins varies by dealer.
- Every melee size in our designer files (0.9, 1.0, 1.3, 1.5, 1.6, 1.75, 1.8, 2.0) is on this list.
- **Coloured calibrated sizes** (`COL-*`; GemSelect lists, Stuller for tapered baguettes):
  - round 2–15 mm
  - oval 5×3, 6×4, 7×5, 8×6, 9×7, 10×8 …; pear, marquise, octagon/emerald, square, cushion, heart,
    trillion (no pear 8×5 or 4 mm heart was found)
  - straight baguette 3×1.5, 4×2, 5×2.5, 6×3; tapered baguette as L × wide end × narrow end
- **Coloured-stone tolerance:** ±0.1 mm under 1 ct and ±0.2 mm over 1 ct (IGS, GemSelect). Another
  GemSelect page says 0.2 / 0.3 (conflict). **Engine:** model the seat at the nominal size; the
  setter re-cuts it to the actual stone (up to ±0.2). This is a bench step.
- **Specific gravity** (`SG-*`, H unless noted): diamond 3.52 · sapphire 3.99 / ruby 4.01 · emerald and
  aquamarine 2.72 · quartz 2.66 · topaz 3.53 · peridot 3.34 · tanzanite 3.35 · spinel 3.60 ·
  tourmaline 2.97 (M) · rhodolite 3.84 · spessartine 4.15 · chrysoberyl 3.73 · CZ 5.67–5.8 (M) ·
  moissanite 3.17–3.22 (M).
  - **Same-size weight:** ct_gem ≈ ct_diamond × SG / 3.52, e.g. sapphire 1.136×, emerald 0.773×, quartz 0.756×.
  - This holds only for the same proportions. Coloured stones are cut deeper (§2.2), so weigh them
    with their own depth.
- **Lab-grown diamond** (`LAB-*`): the same density and properties as natural (GIA), so the same mm/ct
  charts apply. GIA's CVD review finds cut grades comparable to natural. No source says lab-grown is cut
  deeper or with thicker girdles. Stuller and Rio Grande sell lab-grown calibrated programs on the same
  mm grid; lab-grown sapphire and ruby (Stuller, Chatham) use the same calibrated sizes as natural.
- **Simulants** (`SIM-*`):
  - Moissanite is sold by mm with a "diamond equivalent weight" (DEW); actual weight is about 10 % lower
    (0.86–0.89×, conflict). 6.5 mm = 1 ct DEW.
  - CZ is sold by mm; it weighs about 1.7× a diamond of the same size.
- **Native-cut** natural coloured stones are off-calibre: they need a measured seat (GemSelect, Ganoksin).
- **Always build the seat from mm, never from carat.**

## 3. Settings: metal vs stone size

D = stone diameter (or width). Ids in brackets point to rows. Where our designer files give a different
number, the designer number is used and marked ⟵ designer (§6).

### 3.1 Prong / claw

| Item | Engine default | Rows |
|---|---|---|
| Prong Ø | ≤ 1.6 mm stones: 0.55–0.62 (waist ≥ 0.5) ⟵ designer · 3–8 mm: **0.60 → 0.70 → 0.17 × D** (the table the engine builds: `bench_setting` `prong_diameter`) ⟵ designer · ≥ 10 mm centre: 0.13–0.15 × W | SPB-033…043, VS-05…07 |
| Absolute floor | 0.5 mm at the waist (Formlabs, Orchid, 3DPrintMap); Stuller CAD standard 0.45 (H) | SPB-040…042, SPB-158 |
| Position | round: prong centre **on the girdle outline**; princess: centre 0.6 out on the diagonal, tangent to the corner ⟵ designer | VS-08, VS-09 |
| Bearing (seat) into the prong | 40–50 % of the prong thickness (GIA, H). Others cap it at ⅓ (Rio Grande, Ganoksin) or 25 % with a 0.15 girdle overlap (Stuller CAD standard); 60 % for soft stones (forum). Designers centre round prongs on the girdle (≈ 50 %). **Cut by the setter**, unless the head is pre-notched (Tru-Seat 40 %) | SPB-001…014 |
| Bearing angle | 90° bur on rounds; 70° / 45° on fancies | SPB-015, SPB-016 |
| Length (CAD) | small stones: 0.6–1.0 above the seat ⟵ designer · fancy: ≥ 1.5 above the bearing · princess pendant: 0.47 × D above the upper gallery. **Leave long** | SPB-029…031, VS-10, VS-11 |
| Finished tip (BENCH) | 75–85 % of table height, covering 33–50 % of the crown (GIA); never above the table | SPB-022…027 |
| Prong angle | 70–80° | SPB-022 |
| Count | 4 or 6; marquise 2 V + 4 claws; pear 1 V at the point + 2–4; princess 4 corners (V optional) | SPB-062…067 |
| Double prongs | each prong Ø ≤ ½ of the corner-facet length, ≥ 1.0 wide; 4 split prongs = 8 tines | SPB-044, SPB-169, SPB-170 |
| 6 prongs | equal 60° spacing; used above 0.5–1 ct (conflict) | SPB-127…129 |
| Pre-made heads (reference) | 4-prong 6.5 mm: 8.6 tall, top 6.6; 6-prong 4.1 mm: 6.66 tall, top 5.5 (Otto Frei, Stuller) | SPB-130…156 |

### 3.2 Basket, gallery, head

- **Two gallery frames** 0.8–1.3 thick, 1.0–2.5 apart ⟵ designer. Ganoksin's CAD rule agrees: the rail
  sits in the middle third of the girdle-to-culet depth and is at least ⅓ of it thick.
- **Clearances:** upper rail 0.2–0.3 clear of the pavilion for diamond, 0.3–0.5 for coloured stones.
  Culet ≥ 0.8 above the finger (designer), 0.5 absolute.
- **Light hole:** 0.35–0.5 × D in baskets (designer); no research number.
- **Reference head:** a 1 ct (6.5 mm) round head is about 5.5 tall, 6.4 wide at the top and 4.7 at the
  bottom (Stuller, Otto Frei).
- **Cathedral:** the arch rises 2.0–4.5 above the shank (2.5 for active wearers); the stone sits 4–8
  above the finger. This agrees with our solitaire heads at 3.8–8.5 (L).
- **Light holes:** ≥ 0.4 mm absolute (Stuller), so they don't fill in casting.

### 3.3 Bezel, half-bezel, tube

- **Wall (cast):** 0.5–0.8 (patent, Orchid); ≥ 0.75 for small cast bezels (Formlabs); ≈ 1.0 if it will
  be bright-cut. The designers ship **0.33 on 1.2 mm melee** (OD 1.55 × D) and 0.8 on a 16 mm pear
  collet. ⟵ designer
- **Height:** the bearing reaches ≥ 50 % of the crown height; burnish over ≥ 10 % of the crown (GIA, H).
  Total wall ≈ ⅓–½ of the stone depth; a strip bezel stands ≥ 1 mm above the girdle.
- **Bearing:** ledge ≈ ½ the wall; the groove takes ≤ 30 % of the wall.
- **Tube:** wall 0.4–0.5 at the base, thinning to 0.25 at the lip; OD ≈ D + 0.8–1.0. Stock tube Ø2.0 / bore 1.2 holds 1.2–1.5 mm stones; the
  girdle seat is 0.15 below the lip ⟵ designer (research agrees: OD ≥ D + 0.5, wall 0.3–0.5).
- **Hand-made stock** (bench only): 0.25–0.51 (24–30 ga fine silver).

### 3.4 Halo and cluster

- **Plate-set (fashion) halo:** a disc 0.95 thick. OD = centre + 2 × halo + 0.2. Halo stones sit on
  r = (centre + halo)/2 + 0.05, with one bead per gap. For small centres, halo ≈ 0.5 × centre.
  ⟵ designer
- **Large centre (≥ 5 mm):** halo melee ≈ 0.16 × centre (1.0–1.1 around 6.5 mm; L). Melee may touch
  (gap 0). Allow + 0.5 around a prong-set centre, or 2 × wall if bezel-set.
- **Count:** N = floor(π (D + d + 2·gap) / (d + gap)).
- **Cluster of 7 (designer):** hex layout, pitch = D + 0.05–0.07; cup OD = D; bore 0.41–0.5 D; outer
  prongs at r ≈ 1.56 D.

### 3.5 Pavé (bead, French, micro, cut-down)

- **Pitch:** D + **0.05** ⟵ designer. Stuller's CAD standard asks for ≥ 0.15 girdle-to-girdle and JCK
  for D + 0.2. Never go under 0.05, which is the collision line.
- **Seat:** a cone that opens to ≈ 0.74 × D at the girdle, over a **through-bore of 0.4–0.5 × D**.
  This matches research once the two stages are separated: the top of the hole is 0.75 D (JCK and
  Ganoksin) and the pilot is 0.5–0.67 D. The setting bur is 0.9–1.0 × D (bench).
- **Height:** table flush with the metal (Stuller) for D ≤ 3 mm.
- **Beads:** modelled as pins Ø0.45–0.60, 0.65–0.86 tall ⟵ designer (Stuller: 0.40–0.50 with 50–70 %
  above the surface).
  - Square grid: 4 shared beads per stone. Hex grid: 6. Single row: 2 per gap.
  - Beads overlap the girdle by about 0.15. Keep ≥ 0.1 between beads and ≥ 0.15 of metal beside them.
  - Smallest bead: 0.35 on figurative skins ⟵ designer; Stuller says 0.40 and a cast bureau 0.5. A milled
    bead needs ≥ 0.6.
- **Metal:** plate 0.40 under melee ⟵ designer (= the 0.4 wall minimum); skin 0.6–0.9 on domes and
  figures; edge rail 0.45–0.6 (a thin fashion row may go down to about 0.2).
- **Micro-pavé:** stones 0.5–1.2 mm, gap 0.1–0.3, prongs 0.2–0.4 wide, bead 0.05–0.18 above the
  girdle, 10–30× magnification at the bench.
- **French / fishtail:** a 45° wedge cut; bright-cut graver 75° (a 105° graver is also listed). Bench
  only: the CAD model provides a normal pavé seat plus the metal to cut.

### 3.6 Channel, bar, invisible

- **Grooved channel** (research): inner width 0.875–0.95 × D (or D − 0.25…0.5); bearing shelf about
  0.125 per side, cut with a 70° bur; depth 0.75–1.0 × the stone depth (rounds), about 0.5 (princess).
  - Stone gap 0.05 (Stuller CAD), 0.1 flat, 0.2–0.4 on curves. Table level with the wall tops.
  - Wall 0.8 (Stuller); 0.55 for ≤ 1.5 mm stones ⟵ designer.
- **Bead-set bar channel** (designer default, Five-Stone): channel = D + 0.1, rails 0.55, beads 0.37 × D
  (2 per gap), pitch D + 0.4. Blind seat with a 1.2 floor allowed for D ≤ 1.5.
- **Bar:** no published numbers; use a wall ≥ 0.8 and the channel bearing rule.
- **Invisible:** grooved (keel) princess or square stones on a rail grid. Rail pitch D + 0.1, rails
  0.2–0.4 (T or Y section), opening = groove-to-groove − 0.01, fit tolerance ±0.02. The stones must be
  calibrated to that tolerance.

### 3.7 Flush / gypsy, tension

- **Flush:** hole 0.75–0.85 × D, leaving a seat ledge ≥ 0.3; table flush; girdle below the surface by
  ≥ ⅓ of the crown height; burnish 0.02 over the girdle.
  - Metal thickness ≥ the stone depth + 0.2, and ≥ 1.0. Thinner than that only with a through-hole so the culet clears
    the back; on a ring the culet stays 0.5 above the finger surface (Stuller CAD standards).
  - Practical stone size 2–3 mm, about 4 mm at most; ≥ 0.5 between stones.
  - Conflict: Lewy's gypsy essay sets the table ≥ 1 mm below the surface.
- **Tension:** a groove 0.3–0.5 deep on each face; opening 0.6–1.0 narrower than D; Mohs ≥ 9 stones
  only; a hardened alloy is required (no numeric spec found). All L: treat tension as "not offered"
  until a designer file exists.

## 4. What the CAD model provides vs what the setter does

| CAD model (engine) | Bench (setter) |
|---|---|
| Gem solid and seat cutter: girdle band 3.5–4.2 %, pavilion cone 41°, seat at stone Ø (melee bezel −0.05) | Cuts the final bearing with a hart, bearing or setting bur (90° rounds, 70° fancies) |
| Prongs placed and **left long**; round prongs centred on the girdle | Notches 33–50 %, bends and files tips to 75–85 % of table height |
| Through-bores, light holes, gallery clearance, culet ≥ 0.8 above the finger | Opens the pavé holes to 0.75 D with a cone or Krause bur where needed |
| Pavé bead pins (Ø0.45–0.60, tall); grain/bead layout and spacing | Raises, pushes and rounds the beads; French/bright cuts; burnishes flush and bezel settings |
| Bezel and tube walls at full height; tube seat 0.15 below the lip | Pushes or burnishes the wall over ≥ 10 % of the crown |
| Clean-up allowance: +0.1 (Orchid, L) to 0.2 (Stuller CAD standard); "1 mm becomes 0.7" (Stuller blog) | Polishing removes it |
| **Nominal size, not pre-scaled for shrinkage** ⟵ designer | The factory sets the print/cast scale (+1.2–3 % direct resin; 6–12 % through rubber moulds) |
| **No stones in the metal STL** (they go on their own 3DM layer) | Buys stones by mm; calibrated melee ±0.05; invisible ±0.02 |

## 5. Gaps (not found; no number invented)

- Factory defaults of the MatrixGold, RhinoGold and RhinoArtisan cutter and pavé tools. Their docs list
  parameter names only; the RhinoArtisan numbers in the CSV are tutorial values.
- Bar-setting dimensions (only product-listing sizes and a 0.1–0.2 stone gap were found); invisible-setting groove depth; a published bead-size-by-stone-size table.
- Searched again 2026-12-23, patents included (e.g. US5123265A, US5437167A: full text not readable here): still no
  invisible-setting groove depth or width, so no invisible seat. No gemstone briolette proportions or hole size either
  (only glass-component listings, artbeads.com Swarovski 6010). Kite: retailer ranges only (`kt_*` rows).
- GIA % limits per girdle grade (the AGS bands are used); baguette and step-cut proportions; step counts.
- Any source for "model the seat 0.05–0.1 under the stone". The only numeric source says **over**
  (+0.05–0.12, L). The designer files (0 / −0.05) decide it.
- Coloured: no pear 8×5, 4 mm heart or 10/15 mm trillion; the GemSelect round weights are L; the Stuller oval 5×3 weight (.23–.28 ct) looks too high and needs checking.
- Round mm at 0.40, 0.70 and 0.90 ct; melee in 0.1 mm steps comes from the sieve table instead.

## 6. vs our measured designer files

Compared with `analysis/CONVENTIONS.md` §3 and `analysis/pairs/GROUP_*.md`. Full rows, with research
row ids and the engine rule for each, are in `vs_designer_files.csv`.
**20 AGREES · 15 CONFLICTS · 5 NEW.** Every conflict is resolved for the designer files (founder rule).

| # | Rule | Designer files | Research | Verdict → engine |
|---|---|---|---|---|
| VS-01 | Seat vs stone | cup OD = D; melee bezel D − 0.05 | +0.05…0.12 over (L) | **CONFLICTS** → 0 / −0.05 |
| VS-02 | Seat cone | 0.2 deep to 0.74 D ≈ 46° | pavilion 41° | AGREES |
| VS-03 | Through-hole | 0.29–0.48 × D (bore) | top 0.75 D, pilot 0.5–0.67 D | AGREES (two-stage seat) |
| VS-04 | Flush hole | none in our files | 0.75–0.85 D | NEW |
| VS-05 | Prong, stones ≤ 1.6 | 0.55–0.62 | ≥ 0.5 | AGREES |
| VS-06 | Prong, 3–6 mm | 0.17–0.21 × D | ≈ 0.15 × D (L) | **CONFLICTS** → 0.2 × D |
| VS-07 | Prong, ≥ 10 mm centre | Ø1.5 | ≈ 1.2 | AGREES |
| VS-08 | Round prong position | centres on the girdle | GIA 40–50 %; Stuller ≤ 25 % / 0.15 overlap | **CONFLICTS** → on the girdle (= GIA) |
| VS-09 | Princess corner | round prong tangent 0.6 out | V-prong at corners | **CONFLICTS** → tangent round prong |
| VS-10 | Prong above seat, melee | 0.6–1.0 | ≥ 1.0 above the girdle | **CONFLICTS** → 0.6–1.0 |
| VS-11 | Prong rise, centre | 0.47 × D | finished 75–85 % of table | NEW (as-cast vs finished) |
| VS-12 | Pear point | 1 V-plate + 2 round | 1 V at the point | AGREES |
| VS-13 | Gallery rails | 0.8–1.3 | ≥ ⅓ pavilion depth, ≈ 1.0 | AGREES |
| VS-14 | Top frame | D − 0.3 | 0.2–0.3 clear of the pavilion | AGREES |
| VS-15 | Culet above finger | ≥ 0.8 | ≈ 1.0, min 0.5 | AGREES |
| VS-16 | Basket light hole | 0.35–0.5 D | 0.67–0.79 D (L); ≥ 0.4 mm (Stuller) | **CONFLICTS** → 0.35–0.5 D, ≥ 0.4 mm |
| VS-17 | Tube wall | 0.4–0.5 → 0.25 | 0.3–0.5; OD ≥ D + 0.5 | AGREES |
| VS-18 | Melee bezel wall | ≈ 0.33 | ≥ 0.45 Stuller; 0.5–0.8 (≥ 0.75 small cast) | **CONFLICTS** → 0.33 (flag for casting feedback) |
| VS-19 | Large collet wall | 0.8 | 0.5–0.8 | AGREES |
| VS-20 | Pavé gap | 0.05 (0.05–0.15 curved) | ≥ 0.15; pitch D + 0.2 | **CONFLICTS** → D + 0.05 |
| VS-21 | Pavé bead Ø | 0.43–0.65 | 0.40–0.50 | AGREES |
| VS-22 | Smallest bead (figurative) | 0.35 | 0.40 / 0.5 | **CONFLICTS** → 0.35 (resin cast only) |
| VS-23 | Beads per stone | 3–4; 2 per gap | 4 square / 6 hex | AGREES |
| VS-24 | Bead height | pins 0.65–0.86 tall | 50–70 % of a sphere | NEW (pin vs sphere) |
| VS-25 | Pavé plate | 0.40 | 0.4 wall minimum | AGREES |
| VS-26 | Pavé skin, figures | 0.6–0.9 | stone depth + 0.2 | AGREES |
| VS-27 | Edge rail | 0.45–0.6 | ≥ 0.5 | AGREES |
| VS-28 | Rail, thin fashion row | ≈ 0.2 | ≥ 0.5 | **CONFLICTS** → stone = 0.75 × band W |
| VS-29 | Channel width | bead-set D + 0.1 | grooved 0.875–0.95 D | **CONFLICTS** → bead-set default; grooved when the photo shows it |
| VS-30 | Channel wall | 0.55 | 0.8 (Stuller); 0.5–0.75 forum | **CONFLICTS** → 0.55 for ≤ 1.5 mm stones |
| VS-31 | Blind seat | 1.2 floor, no hole | holes assumed | NEW |
| VS-32 | Halo gap | 0.05 (plate-set) | 0 melee; + 0.5 prong centre | **CONFLICTS** → 0.05 plate-set |
| VS-33 | Halo / centre ratio | ≈ 0.5 (2 mm centre) | 0.16 (6.5 mm centre) | **CONFLICTS** → 0.5 small, 0.16 large |
| VS-34 | Halo count | 10 | 3(D + d)/d ≈ 9–10 | AGREES |
| VS-35 | Stones in the STL | 0 | CAD models gem solids | NEW (solids internal / 3DM layer only) |
| VS-36 | Shrinkage pre-scale | nominal size | +1.2–12 % | **CONFLICTS** → nominal; the factory scales |
| VS-37 | Melee snap sizes | 0.9–2.0 | sieve list | AGREES |
| VS-38 | Tube seat below the lip | 0.15 | bearing ≥ 50 % of crown | AGREES |
| VS-39 | Head height above finger | 3.8–8.5 | stone 4–8 above the finger | AGREES |
| VS-40 | Prong floor | waist ≥ 0.51 | 0.45 Stuller, 0.5 Formlabs | AGREES |

**What the conflicts tell us.** Our designers build **heavier prongs** (0.2 × D, not 0.15) and **deeper bearings** (round prongs centred on the
girdle, where Stuller caps the seat at 25 %), but **tighter, thinner pavé and melee bezels** than the setting literature recommends: gap 0.05, wall 0.33,
bead 0.35, rail 0.2. Those small-feature numbers are at the edge of what casts (Formlabs' 0.3 "may
fail" line). They stay as the engine's floors under the founder rule. They are the first thing to
revisit if the factory reports casting or setting failures.
