# Metals, castable-resin printing and casting: expert knowledge

This folder holds what a 20-year jewelry CAD designer knows about metals, printing in castable resin, lost-wax
casting and factory hand-off. It is written for the engine's **Recommend**, **Repair**, **Check** and **Deliver**
steps (`PLAN.md` §2). Every number is a CSV row with a value, unit, scope, source and confidence. The section
**"vs our measured designer files"** reconciles the sources with what our designers actually ship. Under the
founder rule, the designers' production-proven gauges win conflicts, and the README flags where sources call them risky.

| File | Rows | What |
|---|---|---|
| [`alloys.csv`](alloys.csv) | 86 | Density, melting range, casting and flask temperature, hardness (HV), shrinkage and colour for 24k to 10k gold, 925, Pt 950/900 and Pd 950 |
| [`resin_printing.csv`](resin_printing.csv) | 65 | Formlabs Castable Wax / Wax 40 / Castable, Asiga, EnvisionTEC, BlueCast, KeyCast, Liqcreate: wax and ash content, burnout cycles, layer heights, minimum features, orientation, supports, DLP vs SLA |
| [`casting_rules.csv`](casting_rules.csv) | 73 | Sprues, feed paths, flask temperatures, minimum wall, wire and shank, porosity, hollowing and escape holes, finishing allowance, holes, text, clearances, stone-in-place |
| [`factory_files.csv`](factory_files.csv) | 40 | Formats, units, watertight/manifold, shell count, size and polygon limits, who compensates shrinkage, bureau minimums, STL export tolerance, orientation |
| [`regulations.csv`](regulations.csv) | 53 | Hallmarking and fineness (UK, Vienna Convention/EU, US, UAE), exemption weights, tolerances, nickel release (REACH entry 27), lead (entry 63, CPSIA), cadmium (entry 23, California) |
| [`vs_designer_files.csv`](vs_designer_files.csv) | 36 | Each source rule against our measured files: AGREES / CONFLICTS / NEW, plus the engine decision |
| [`validate.py`](validate.py) | — | Schema check. Run `python knowledge/expert/metals_casting/validate.py` |
| [`build_vs_designer_files.py`](build_vs_designer_files.py) | — | Rebuilds the comparison CSV and pulls each row's sources from the cited data rows |

## Schema

`id, topic, parameter, value, value_min, value_max, unit, applies_to, condition, source_name, source_url, evidence, confidence, note`

- `value` is the nominal number, or a short token when the fact is categorical (`required`, `STL;3DM`). `value_min`/`value_max` hold the published range.
- `evidence` is the short source text that contains the number.
- `confidence`:
  - **H**: a primary source (manufacturer datasheet, regulation, assay office) quoted verbatim, or ≥ 2 independent sources agree.
  - **M**: one reputable source.
  - **L**: a forum, reseller or derived value. The `note` says how it was derived.
- Conflicting sources get **one row each**, and the `note` names the other value.

### How the sources were checked (read this)

The cloud session's network policy blocked direct page fetches (DNS/egress denial for formlabs.com, ecfr.gov,
legislation.gov.uk, ganoksin.com and others). Web search did work. So every row cites a **real URL that the search
engine returned**, and `evidence` is the text it quoted from that page. Each row's `note` says so (`[search-excerpt]` /
"Verified via WebSearch page excerpt only").

Confidence policy:
- Supplier datasheet and bureau-page rows are capped at **M** until the page is opened.
- Regulation rows are **H** only where the excerpt quoted the legal text verbatim.

**Follow-up:** re-open the URLs in an environment that allows those hosts, upgrade confidence where the full page
confirms the row, and fix any row it doesn't.

## 1. Alloys: the numbers the engine uses

Defaults for weight estimates (the `density` rows), with the published spread:

| Alloy | Density g/cm³ (default · spread) | Melting °C | Casting (pour) °C | Flask °C | HV annealed / as cast |
|---|---|---|---|---|---|
| 24k | 19.32 · 19.32–19.36 | 1064 | — | — | 20–25 |
| 22k yellow | 17.8 · 17.8–18.0 | 965–980 | 1030–1100 | — | 70–80 |
| 18k yellow | **15.5** · 15.1–15.58 | 845–905 | 930–1055 | 600–650 | 125–149 |
| 18k white Ni | 14.8 | 916–948 | 1030–1110 | 660–720 thin / 460–600 thick (Legor) | 210–230 |
| 18k white Pd | 16.0 | 1100–1235 | 1250–1370 | — | 70–115 |
| 18k rose | 15.3 | 885–915 | 985–1065 | — | 160 |
| 14k yellow | 13.07 | 830–910 | 930–1020 | 510–650 | ~142 cast |
| 14k white Ni | 12.61 | 870–935 | 990–1050 | — | 172–205 |
| 14k rose | 13.26 | ~945 | — | — | ~130 |
| 10k yellow / white | 11.57 / 11.07 | ~908 / 1030–1073 | — | — | ~140 cast |
| 925 silver | **10.36** · 10.26–10.40 | 810–895 | 950–1020 | 480–600 | 52–60 |
| Pt 950 Co (the casting alloy) | 20.8 · 20.1–20.8 | 1657–1765 (conflict) | — | 500–1010 by weight, phosphate investment | 135 |
| Pt 950 Ru | 20.7 | 1780–1795 | — | as above | 120–135 |
| Pt 950 Ir | — | 1780–1800 | — | as above (PGI advises against casting it) | 80 |
| Pt 900 Ir | 21.54 (H, 3 sources) | 1770–1790 | — | as above | 110–115 |
| Pd 950 | 12.1 · 11.8–12.1 | 1570–1590 | 1550–1600 | phosphate, argon | 110–140 |

Expert notes, all sourced in the CSV:
- **Shrinkage.** No alloy supplier publishes linear shrinkage.
  - Au/Ag shrink 5–6 % by volume going from liquid to solid, which is why sprues must feed from thick to thin.
  - Metal alone contracts about 1 % linear.
  - Caster rule for patterns printed directly: **~1 % Au/Ag, ~2 % Pt**.
  - A rubber-mould master runs 6 to 12 % over (Stuller); the mould maker's figure decides (`agent/skills/metal_choice.md`).
- **Hardness and minimum dimensions.** No supplier publishes a minimum gauge per metal. Bureaus use one minimum for every metal (0.8 wall, 0.5 claw). Hardness is still the reason to go thicker:
  - **Soft metals** need more section to resist bending: 925 at ~55 HV, Pd-white at 70–115, Pt950Ir at ~80. The one per-metal ratio found (cast hinges) asks silver for ~1.5× the gold/Pt section.
  - **Ni-white gold** (170–230 HV) springs back, is hard to set and gets firescale.
- **Colour.** The MJSA/WGC yellowness index sets when white gold needs rhodium plating:
  - YI < 19: no plating needed.
  - 19–24.4: plating optional.
  - 24.5–32: plating required.

  Pd-white is greyer. 18k red/rose/pink contain about 25/22/20 % Cu. Sterling forms firescale, a copper oxide that can sit below the surface.
- **Conflicts kept as separate rows:**
  - 18k yellow density 15.1–15.58 depending on the supplier.
  - Pt950Co melting point: 1657 vs 1765 °C (two Stuller pages).
  - 14k Pd-white melting: 1250–1300 °C (Cookson) vs a 990 °C liquidus (Argen).
  - Kitco's Pt-Ir density of 12.44 is an error and is not used.

## 2. Castable-resin printing

- **Formlabs Castable Wax 40:**
  - 40 % wax, ash ≤ 0.1 %, 25/50 µm layers, no post-cure.
  - Burnout:
    1. 55 °C for 180 min (drying).
    2. 2 °C/min to 150 °C, hold 180 min.
    3. 2 °C/min to 300 °C, hold 180 min.
    4. 4 °C/min to **732 °C**, hold 180 min.
    5. Cast within 2 h.
  - Investment: Prestige Optima. The short cycle is only for parts under 1 g.
  - Formlabs does not recommend it for wire filigree. Top-heavy signets must be angled and supported.
- **Castable Wax (20 % wax):**
  - Investment: R&R Plasticast.
  - The final hold is 750 °C for 180 min in the datasheet, but 732 °C for 280 min in a guide copy (conflict).
  - Sections > 4 mm should be hollowed.
- **Minimum features:**
  - Formlabs jewelry white paper: walls and prongs ≥ 0.5 mm. 0.3 mm walls print but cast poorly. It used 0.7 mm prongs and 0.4 mm bezels for 2.5 mm stones.
  - Form 4: engraved 0.15 mm, embossed 0.1 mm, holes 0.5 mm.
  - Print-only bureau limits of 0.15–0.2 mm are **not** casting limits.
- **DLP vs SLA:**
  - Form 3 is laser SLA: 25 µm XY with an 85 µm spot.
  - Form 4 (masked LFD): 50 µm XY.
  - Asiga DLP pixel sizes:
    - MAX: 62 µm.
    - MAX X: 27/35/43 µm.
    - PRO 4K: 45/65/80 µm native (32/46/56 µm with pixel shift).
  - Small-pixel DLP with anti-aliasing gets close to SLA finish and is faster. It is what filigree below 0.3 mm needs.
- **Orientation and supports:**
  - Tilt 30–45°. Small light rings may stand vertical.
  - Keep supports off seats, prongs and display faces.
  - Touchpoints are 0.35 mm on Form 3, down to 0.10 mm when placed by hand.
  - **Print supports are never sprues.**
  - Cups need a drain hole of ≥ 2.5 mm.
- **Burnout behaviour:**
  - Photopolymer gasifies and expands more than wax, so it can crack the investment.
  - The fixes are slow ramps, long holds at 150/300 °C, high-cristobalite or phosphate investment, and shelling thick sections.
  - Other resins have their own final temperatures:
    - BlueCast X10: 740–780 °C.
    - BlueCast X-One: 700–750 °C.
    - Asiga SuperCAST: 750 °C for 4 h.

## 3. Lost-wax casting rules

- **Sprues:**
  - Attach at the thickest section, at **45° to the trunk**. The trunk is larger than the feeds.
  - Feed area is 70–150 % of the attachment area. No choke (necked) gates and no sharp corners.
  - For Pt, sprue Ø ≥ the thickest section, with thicker sprues and more gates.
  - Printed sprues match the cross-section they feed.
  - Avoid thick-thin-thick sections: the thin part freezes first and cuts off the feed to the next thick part.
- **Flask temperature by section:**
  - Gold: 593–704 °C for fine work, 427–538 °C for heavy work.
  - Legor white gold: 660–720 °C (< 0.5 mm), 580–650 °C (0.5–1.2 mm), 460–600 °C (> 1.2 mm).
  - Silver: 482–566 °C.
  - Pt: 704–1010 °C (Rio Grande) vs 500–900 °C (Klotz), with ≥ 7 mm clearance between the pattern and the flask wall.
- **Minimums:**
  - Structural wall 0.8 Au/Pt and 0.6 Ag (Cooksongold, Shapeways, i.materialise).
  - Claws and small bezels 0.5. Wire 0.8 supported, 1.0 unsupported (Shapeways).
  - Ring shank 1.2–1.7 (Stuller); 1.0 ring band (i.materialise).
  - Holes 0.4 (Stuller) vs 0.5 (Cooksongold).
  - Clearance between parts 0.3.
  - Raised and recessed text: 0.3 stroke. Embossed and engraved detail 0.35–0.4.
  - Edge and fillet thickness 0.3.
- **Hollowing:**
  - Shapeways escape holes: one of 4 mm or two of 2 mm each.
  - Formlabs: shell parts thicker than 3 mm, with a 0.7 wall plus drain holes.
  - Bureaus such as Cooksongold and Sculpteo reject enclosed hollows and interlocked parts.
  - What the engine does, in this order: open the back (the designer's way, `vs.weight_reduction`: open backs, never a
    sealed hollow, 7 of 7 files); where that cannot reach, two 2.5 mm vents on a face nobody sees (`resin.cupping.drain`,
    stricter than `cast.hollow.escape`'s two of 2 mm, and it applies because we print the pattern); else leave it solid.
- **Finishing allowance:**
  - Stuller production finishing removes **up to 0.2 mm** on average.
  - Prong cleanup takes about 0.1 mm.
  - Polishing dust is 1.5–3 % of the metal handled (factory loss).
- **Stone-in-place casting:**
  - Safe: diamond, CZ, ruby/sapphire, garnet.
  - Unsuitable: emerald, opal, peridot, topaz, tourmaline, turquoise, pearl, lapis, amethyst (Rio Grande). Conflicts:
    - Schuster schedules emerald like diamond.
    - A study saw tourmaline survive 700 °C.
  - Flask limit 482–680 °C depending on the source (Romanoff investment: 630 °C).
  - About 2 % boric acid for diamonds, none for CZ.
  - Girdles must not touch. Cool the flask 45–60 min before quenching.

## 4. What a factory needs from the file

- **Units and mesh:**
  - mm.
  - Watertight: every edge shared, outward normals, no intersecting or overlapping triangles.
  - **One shell per uploaded model** (i.materialise). Sculpteo rejects multi-object and interlocked files.
- **Formats:**
  - Cooksongold: STL or 3DM.
  - i.materialise: STL, 3DM, OBJ, STEP and more.
  - Shapeways: STL, OBJ, 3MF and STEP, but **not 3DM**.
- **Limits:**
  - Shapeways: 1 M polygons and 64 MB.
  - Cooksongold: 50 MB.
  - Maximum part sizes: 30 × 50 × 70 (Cooksongold) to 125 × 125 × 100 mm (Sculpteo).
- **Shrinkage:** the service compensates (Cooksongold scales the file itself; Sculpteo quotes 2 % raw and 3 % polished silver). The designer delivers at nominal size.
- **Sprues:** bureaus add their own (Cooksongold: "do not add sprues").
- **Rhino STL export tolerance:** 0.001 mm for fine jewelry, never 0.

## 5. Regulations

- **UK (Hallmarking Act 1973):**
  - Exemption weights: gold 1 g, silver 7.78 g, platinum 0.5 g, palladium 1 g.
  - Fineness: gold 375/585/750/916/990/999, silver 800/925/958/999, platinum 850/900/950/999, palladium 500/950/999.
  - No negative tolerance.
  - Laser marks are 0.5–6 mm high and need a flat or gently curved area.
- **Vienna Convention (CCM):**
  - Common Control Mark finenesses: Au 375/585/750/916/999, Ag 800/830/925/999, Pt 850/900/950/999, Pd 500/950/999.
  - **Zero tolerance**, and solder must match the article's fineness.
  - The EU has no harmonised hallmarking law.
- **US (16 CFR 23 and the Stamping Act):**
  - Gold: 3 parts per thousand tolerance without solder, 7 with solder. "Gold" is said with the karat stated; 16 CFR 23.3 sets no 10k floor today (`knowledge/decisions/turkish.yaml`, `legal_karats_other_markets`).
  - Sterling 925, with 4 ppt tolerance (10 for soldered parts).
  - Platinum 950 (850/900 marked with the Pt content).
- **UAE:**
  - Gold 999/916/875/750/666/**583** (UAE 14k is 583, not 585)/500.
  - Silver 999/925/830/800. Platinum 999/950/900/850.
  - Exemption weights: gold/platinum 1 g, silver 5 g.
- **Nickel (REACH Annex XVII entry 27):**
  - **0.2 µg/cm²/week** for piercing posts, **0.5** for prolonged skin contact.
  - Coatings must keep it under 0.5 for 2 years.
  - Tests: EN 1811, EN 12472, EN 16128.
- **Lead:**
  - EU (entry 63): < 0.05 % w/w in jewellery parts.
  - US CPSIA (children's products): 100 ppm in the metal, 90 ppm in paint or coatings.
- **Cadmium:**
  - EU (entry 23): < 0.01 % w/w in jewellery metal and brazing alloys.
  - California children's jewelry: 300 ppm.

## vs our measured designer files

The comparison covers `analysis/CONVENTIONS.md` §4 (gauges), §6 (casting prep) and §7 (repair), plus the sprue study in
`analysis/E_earrings_figurative_casting/notes.md` §3/§6. Full rows, with sources, are in [`vs_designer_files.csv`](vs_designer_files.csv).
Totals: **18 AGREES · 11 CONFLICTS · 7 NEW**.

**Founder rule applied:** where a designer value is below a source minimum, the engine **keeps the designer value**
and marks it **RISKY** on the spec sheet. It never auto-thickens. A RISKY flag is a warning, not a failing check: under PLAN
Phase 6 (no test factory), every castability check must pass all the proven designer files, and a check that fails
one of them is wrong, not the file.

### CONFLICTS (designer value kept, flagged RISKY unless noted)

| Rule | Sources say | Designers ship | Engine decision |
|---|---|---|---|
| Filigree / lattice wire | 0.8 bureau wire; 0.5 Formlabs floor; 0.3 deformed in the Formlabs test | **0.22–0.30**, EE strands 0.18 | Keep ≥ 0.25. RISKY: needs ≤ 50 µm DLP, a hot flask (660–720 °C for < 0.5 mm) and the thin-section pour temperature. Strands under 0.25 (EE's 0.18) are flagged, not thickened. E notes §6's "thicken to ≥ 0.45" is superseded by CONVENTIONS §4 |
| Ring shank | 1.2 (Stuller), 1.0 (i.materialise) | 1.00, 0.9 under the head | Keep ≥ 1.0. Flag the 0.9 section; suggest 1.2 for soft 925 and Pd-white |
| Pavé plate | 0.5 border, 0.8 wall | **0.40** | Keep. Put a feeder on the plate's frame |
| Hollow shell | 0.7 wall plus drain holes | 0.45–0.6, open back | Keep only with an open or barred back. If ever sealed, use ≥ 0.7 wall and 2 × ≥ 2 mm holes |
| Hollow-link vents | 2 × 2 mm or 1 × 4 mm; 2.5 mm drain | our own 0.8 vent proposal | **For cavities the engine creates, use vents ≥ 2.0 mm × 2.** 0.8 was our number, not a designer measurement. The check must still pass 91 and 20, so measure their vents before making it a hard rule |
| Solid figurative > 4 mm | hollow sections > 4 mm (Formlabs) | panther and dragon left solid | The open-back scoop becomes the default above 15 g in 18k (sources back our policy); solid stays an option |
| Built-in runner gates | no choke gates | taper 1.2 → 0.6–0.7 at the piece | Keep; widen the gate end to the local section where possible |
| Seat through-hole | ≥ 0.4–0.5 or it fills with investment | 0.3–0.5 × stone (< 0.4 on melee) | Clamp the hole to ≥ 0.4, or use a blind seat |
| Pavé beads | micro-pavé prong ≥ 0.5 (L) | 0.35–0.65 | Keep (the setter raises the beads); flag < 0.5 |
| Interlocked parts | bureaus reject them | 122, 12#10010P cast interlocked | Keep for factories; for bureaus, deliver the parts separately |
| Shells per file | 1 per model | multi-part layout in one file | Deliver both: one STL per part, plus the layout file |

### AGREES (designer practice confirmed by sources)

- **Gauges:**
  - Outline/claw wire 0.55–0.65 sits at or above the 0.5 claw floor.
  - Frames and rails (1.2–2.0) and band walls (0.75–1.4) clear the bureau walls.
- **Feeders:**
  - Contacts are 3–4 × the local wire, which satisfies the feed-area, Pt and "match the section" rules.
  - The 10–45° tilt matches the 45° trunk rule.
  - Landing on the thicker concealed spots matches "attach at the thickest section".
  - Tree volume ≈ 1.0–1.2 × the piece, which agrees with the button ≈ pattern-weight rule.
- **Print supports:**
  - 0.32–0.5 tips match Formlabs' 0.35 touchpoints.
  - Supports are kept separate from sprues, and the upright, tilted orientation matches the 30–45° advice.
- **Clearance:** 0.3 mm gaps.
- **Weight reduction:** open backs instead of sealed hollows (bureaus reject enclosed hollows).
- **Repair (§7):**
  - The manifold union, welding, debris removal and normal fixes are exactly the bureau requirements.
  - ≤ 500k faces is under every limit, and mm units are what services expect.
- **Delivery and weights:**
  - STL + 3DM delivery.
  - Delivering at **nominal size** matches who compensates shrinkage (the service does).
  - Densities of 15.5 for 18k and 10.36 for 925 fall within the supplier spread.

### NEW (not in our files; the engine should add them)

1. **Finishing allowance.** Treat the shipped gauges as final. Never add allowance to lace. Up to 0.2 mm is lost on polished plain surfaces, so filigree must be barrel-finished, not buffed.
2. **Shrinkage statement.** The spec sheet says "uncompensated; caster applies ~1–2 % Au/Ag, ~2 % Pt". Never pre-scale by default.
3. **Stone-in-place** as an opt-in for heat-safe stones only: girdles not touching, flask ≤ 630 °C.
4. **Hallmark patch.** Reserve a flat ≥ 3 × 1 mm area on a concealed face of pieces over the exemption weight. The patch size is our proposal, sized to a small UK laser mark.
5. **Nickel.** Default white gold to Pd-white for EU/UK and for any piercing part.
6. **STL export and decimation tolerance.** Keep deviation ≤ 0.01 mm, and 0.001 mm on display faces when the face budget allows. Rhino guidance for fine jewelry is 0.001 mm, never 0.
7. **Sprue button and feeder density** (Ø3.0→2.2 button, one feeder per 4–7 mm). Sources give ratios only, so the designer geometry stays the engine rule.

## Gaps worth a follow-up

- **No numbers found:** main trunk diameter in mm, investment cover above the tree, drain-hole size for cast (not printed) hollows, per-resin linear shrinkage (only KeyCast < 2 %), EnvisionTEC WIC100/300 and Detax burnout data.
- **Per-metal minimum gauges:** no supplier publishes any. With no test factory (PLAN Phase 6), the 0.25 filigree floor stays as the designers ship it. Field reports from customers' factories after launch, per metal (18k, 925, Pt), are what can move it.
- **Unverified pages:** re-open every `source_url` once the network allows it (see "How the sources were checked").
