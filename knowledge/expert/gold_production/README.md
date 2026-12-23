# Gold production for factories worldwide: expert knowledge

This folder is what the engine needs so that every file it delivers works at a **gold jewelry factory
anywhere**, with the focus on the **UAE, Turkey, India, Italy and Hong Kong**. It covers the gold alloys
we cast, the printers those factories run, what they need in the file, what softer high-karat gold means for
minimum dimensions, and the hallmark rules per region.

**Founder rule:** the product is always gold. Mostly **18k, 21k and 22k**, rarely 14k; other metals only
when a customer asks (`knowledge/expert/metals_casting` keeps silver/Pt/Pd). Where a source and the
designers' production-proven files disagree, **the designer files win**.

| File | Rows | What |
|---|---|---|
| [`alloys_gold.csv`](alloys_gold.csv) | 195 | 22k/21k/18k/14k (yellow, rose, white Pd/Ni): density, melting, pour and flask temperature, hardness, shrinkage, composition, castability (Si, Zn, grain refiners) |
| [`karat_min_dimensions.csv`](karat_min_dimensions.csv) | 78 | Hardness and strength per karat, the 18k baseline minimums, and derived 21k/22k/14k minimums for prongs, shank, wall, bezel, beads, ear posts, jump rings, hinge pins, springs, tension settings |
| [`hallmarking.csv`](hallmarking.csv) | 73 | Fineness, tolerance, mark and solder rules: UAE, Saudi Arabia, Qatar, Oman, Bahrain, Kuwait, GCC, Turkey, India (BIS/HUID), Hong Kong, China, Italy, Vienna Convention, UK, US |
| [`printers.csv`](printers.csv) | 186 | DWS, Asiga, Formlabs, Solidscape, ETEC, Rapid Shape, Phrozen, Flashforge, B9, Prodways, 3D Systems MJP and Chinese/Turkish/Indian DLP: resolution, layer, build volume, castables, software, formats, file problems, regions |
| [`factory_file_requirements.csv`](factory_file_requirements.csv) | 141 | About 60 casting houses, bureaus and regions: formats, units, shells, limits, who compensates shrinkage, sprues, spec-sheet fields, how work arrives, which CAD software |
| [`vs_existing.csv`](vs_existing.csv) | 30 | Each decision against `analysis/CONVENTIONS.md` and the merged `knowledge/expert/*`: AGREES / CONFLICTS / NEW |
| [`engine_defaults.yaml`](engine_defaults.yaml) | — | **What the engine uses:** metals and densities, per-karat multipliers and minimums, hallmark rules, export defaults, spec-sheet fields. Every number cites row ids |
| [`validate.py`](validate.py) | — | Schema, citation and arithmetic check; CI runs it through `tools/test_gold_production_knowledge.py` |

## Schema and how the sources were checked (read this first)

`id, topic, parameter, value, value_min, value_max, unit, applies_to, condition, source_name, source_url,
evidence, confidence, source_access, note`

- `source_access` says how the row was seen:
  - `opened`: the page was fetched and read in full.
  - `search-excerpt`: only the search engine's excerpt or summary of that URL was seen.
  - `derived`: we calculated it from cited rows. The formula is in `note` and the inputs' URLs are in `source_url`.
- `confidence`:
  - **H**: a primary source opened, or at least 2 independent URLs agree.
  - **M**: one reputable source.
  - **L**: a forum, a reseller or a derived value.
  - A single search-excerpt URL can never be H. `validate.py` enforces this, and the rows it capped say so in `note`.

**No page could be opened this time either.** This cloud session's network policy denies direct fetches:
- `WebFetch` returned DNS ENOTFOUND, and `curl` got 403 from the proxy, on legor.com, cooksongold.com, formlabs.com, dwssystems.com, stuller.com, bis.gov.in, uaelegislation.gov.ae, ganoksin.com and cdn.shopify.com.
- Web search worked, so every row cites a real URL the search returned, with its quoted text in `evidence`.
- Totals: 594 search-excerpt, 79 derived. **Opened since:** the 12 `printer.table.*` rows, the machines a sign-off names; each
  number was read again on the maker's page on 2026-12-22 and matches.
- To open the pages, the environment's network access must allow those hosts (cloud environment settings → Network access). Then re-run the research on the `search-excerpt` rows and upgrade or fix them.

The search budget (200 per turn) also ran out before some searches; they are listed in the gaps below.

## 1. Gold alloys: the numbers the engine uses

| Alloy | Density g/cm³ (default · spread) | Melting °C | Pour °C | Flask °C | HV (annealed / as cast) |
|---|---|---|---|---|---|
| **22k yellow 916** | **17.8** · 17.6–17.9 | 965–980 | 1030–1100 | 510–675 | 52–75 annealed, ~60 cast; 140 work-hardened |
| **21k yellow 875** | **17.06 derived** · 16.9–17.2 | not found | not found | not found | ~97 (interpolated) |
| **18k yellow 750** | **15.5** · 15.1–15.6 | 845–960 (by alloy) | 950–1100 | 600–680 (thin), 480–510 (Argen) | 125–145 / 149 |
| 18k rose | 15.18 · 15.18–15.3 | 885–915 | 985–1065 | — | 155–160 |
| 18k white Pd | 16.0 · 15.8–16.3 | 1100–1315 | **1250–1370** | 600–650 | — |
| 18k white Ni | 14.64 · 14.4–14.8 | 930–960 | 1030–1110 | 650 | 210–230 |
| 14k yellow 585 | 13.07 · 12.7–13.5 | 830–890 | 930–1090 | 660–720 thin / 580–650 / 460–600 thick (Legor) | — |
| 14k rose | 13.26 · 12.92–13.6 | 937–947 | 1015 | — | — |
| 14k white Ni / Pd | 12.61 / 14.5 | 970–1030 / 1250–1300 | 1080–1180 / 1350–1400 | 500–650 / 640–690 | 160 / — |

- **Density of 21k.** No supplier publishes it. We derived **17.06** with the inverse rule of mixtures
  `1/ρ = Σ wᵢ/ρᵢ`, using Au 87.5 % and Cu:Ag at 70:30, as in a published 22k Au-5.8Cu-2.5Ag alloy (`au21y.density.derived_7030`).
  - The same formula reproduces the published 22k (17.77 vs 17.8) and 18k (15.47 vs 15.5).
  - A patent quotes 17.006 for "conventional 21 carat". A 50:50 Cu:Ag split gives 17.18.
  - Replace it with the factory's alloy sheet when one is available.
- **Shrinkage.** No alloy supplier publishes a linear shrinkage per karat.
  - Pure gold shrinks 6 % by volume as it solidifies (LBMA), which is about 1.8 % linear (derived).
  - Casters use **1–2 %** from wax to gold (Ganoksin; Artistry of Gold ~1 %). Rubber-mould masters add 6 to 12 % (Stuller); the mould maker's figure decides.
  - Nothing found differs by karat, so the engine uses one factor for all gold (§4).
- **Castability.**
  - 22k and 18k yellow cast well (Cooksongold DS/HCB rate them "suitable" and "very good").
  - Pour 30–100 °C above the liquidus (Umicore; Stuller 56–111 °C for vacuum casting).
  - Flask temperature: **593–704 °C** for small, detailed pieces and 427–538 °C for heavy ones (Stuller).
  - Si (0.005–0.7 %) deoxidises and helps fluidity, but coarsens grain and adds brittleness as the Au + Ag content rises. Fine for 18k/14k; keep it minimal in 22k.
  - Zn is a mild deoxidiser. Ir, Co and Ru refine the grain. Hard 22k alloys use Ti or Co microadditions; the Mintek alloy peaks at 274 HV and a Co alloy reaches 260 HV aged.
  - **Pd-white 18k pours about 300 °C hotter than yellow** (1250–1370 °C). That is a different job for the factory, so the spec sheet must say "Pd white" explicitly.
- **Nickel.** One US 22k master alloy (UPMR 385) contains 8 % Ni (L, garbled excerpt). Ask for nickel-free 22k for EU/UK and for piercing parts.

## 2. Softness of 21k/22k and minimum dimensions

**No published per-karat minimums exist.** None were found from Stuller, Hoover & Strong, MJSA, GIA or any bureau; published floors are the same for every gold karat. Hardness is the reason high karat needs more section:

- 22k cast: about 60–80 HV (Fischer-Bühner, Legor, Cooksongold).
- 18k: about 150 HV.

We derived multipliers (`*.derived`, confidence L) from these assumptions:
- Equal yield load to the 18k part, with hardness as the proxy for yield.
- R = HV18 / HVk: 22k 1.86, 21k 1.54.
- Round parts scale with R^(1/3); flat sections and pins scale with R^(1/2).
- 14k is clamped to 1.0, since it is stronger than 18k and the published floors are about castability, not strength.

| Part (designer floor, CONVENTIONS) | 18k / 14k | 21k | 22k | Kind |
|---|---|---|---|---|
| Prong Ø, small stones (0.55) | 0.55 | **0.65** | **0.70** | round ×1.15 / ×1.23 |
| Prong waist (0.50) | 0.50 | 0.60 | 0.65 | round |
| Fashion shank thickness (1.0) | 1.0 | **1.25** | **1.40** | flat ×1.24 / ×1.36 |
| Classic shank thickness (1.7) | 1.7 | 2.15 | 2.35 | flat |
| Bezel/tube wall at the base (0.45) | 0.45 | 0.60 | 0.65 | flat |
| Pavé bead (0.43) | 0.43 | 0.50 | 0.55 (4 beads per stone, no micro-pavé) | round |
| Ear post, bought (0.80) | 0.80 | 0.95 | **1.0**, same karat, hard | round |
| Jump-ring/link wire, hinge pin | ×1.0 | ×1.15 / ×1.24 | ×1.23 / ×1.36 | |
| Filigree/lace (0.25), pavé plate (0.40) | **not scaled** | not scaled | not scaled | founder rule |
| Springs, clasp tongues, lever-backs | 18k work-hardened | avoid cast | **not cast in conventional 22k**: bought same-karat hard part or a hard 22k alloy | |
| Tension setting | special alloy | no | no | |

**How the engine applies this (founder rule kept):**
- The designer values stay the floors, and the castability check never *fails* a piece on these multipliers.
- For a 21k/22k order, `recommend` generates the structural parts it builds (prongs, shank, bezel, beads, post seat, hinge) at `max(designer default, designer default × multiplier)`.
- `castability` adds a **SOFT_KARAT** warning on the spec sheet for any structural part below that value.
- Traditional 22k work avoids fine claws and uses kundan, bezels or larger beads. Diamond pieces are usually made in 18k. The spec sheet therefore suggests a hard 22k casting alloy (e.g. Legor's, 100 → 120 HV aged) or 18k for claw-set diamonds in 22k.

## 3. Hallmarking and fineness by region

| Region | Gold finenesses | Tolerance | Mandatory | Notes |
|---|---|---|---|---|
| **UAE** (Federal Law 11/2015, Cabinet Res. 45/2018; DCL Dubai; MoIAT ex-ESMA) | 999, 916, **875**, 750, 666, **583**, 500 | not captured | yes; small items get an ID card | 14k = 583 (DCL) vs 585; penalty AED 250–500k |
| **Saudi Arabia** (Ministry of Commerce) | 999.9, 916, 875, 750 | **0**: the old 4-karat allowance was abolished from 11 Oct 2025 | yes | underfine goods are re-exported or broken |
| Qatar / Oman / Bahrain / Kuwait | 999.9/916/875/750; Oman 916/875/750; Bahrain 14/18/21/22k | Qatar 4 ‰ | Oman yes; Qatar not yet; Kuwait stamping waiver (Res. 165/2019) | GCC: only GSO ISO 11426 (assay) and GSO ISO 22764 (solder) found |
| **Turkey** | 22 ayar 916, 21 875, 18 750, 14 583/585 | 0, but ±2 ‰ for articles with solder | — | assay by TS EN ISO 11426 |
| **India** (BIS IS 1417, IS 15820) | 14K585, 18K750, 20K833, 22K916, 23K958, 24K995 (+ 9K375) | **0** | yes, 380 districts; HUID required since 31 Mar 2023; under 2 g exempt | mark = BIS logo + grade + **6-character HUID**; **no 21k grade** |
| **Italy** | 750, 585, 375 | 0 (cast 18k is accepted at 753 ± 3) | yes | star + producer number + province mark |
| **Hong Kong / China** | HK 333–750 "not less than"; 足金 ≥ 990 (GB 11887) | GB tolerance not seen (−5 ‰ claim, L) | HK not mandatory | 千足金 removed from GB 11887 in 2016 |
| Vienna Convention (CCM) | 999, 916, 750, 585, 375 | 0 | — | **no 875: 21k cannot get the CCM** |
| US | — | 3 ‰ without solder, 7 ‰ with | no | — |

**Solder and findings karat matching.**
- The CCM allows solder only for joining, at the article's fineness, unless the whole piece still meets the standard.
- India grades solder to the same karat, cadmium-free (IS 3095, still a draft).
- An 18k post or spring on a 22k piece can pull the whole-article fineness below 916. **So every bought finding and solder must be at the ordered karat, or the piece is stamped at the lower karat.**
- Cast 3–5 ‰ above the mark, since most target markets allow no negative tolerance.

## 4. Printers in jewelry factories, by region

| Printer | Tech | XY µm | Layer µm | Castable | Software | Regions (sourced) |
|---|---|---|---|---|---|---|
| DWS XFAB 3500/2500HD, 028J/029J | laser SLA | spot 22 (HR 17) on 028J | 10–100 | Fusia DC710/800/900, DC series | Nauta / Fictor | Italy (Vicenza), HK reseller |
| Asiga MAX X27/35/43, PRO 4K, Ultra | DLP 385 nm | 27–62; PRO 4K 46–80 | 25–100 | SuperCAST X/S, SuperWAX | Composer (STL/SLC, cannot edit STL) | Australian; India seller |
| Formlabs Form 3+/Form 4 | SLA / masked SLA | spot 85 / 50 | 25–300 | Castable Wax, Wax 40 | PreForm (STL, OBJ, 3MF, STEP) | global, Indian resellers |
| Solidscape S300/S500, 3Z | wax jetting + milling | ~5 | 6–76 | Midas + Melt, 3Z Model | ModelWorks (STL, SLC) | resellers in HK, India, Turkey, UAE; Shenzhen bureaus |
| ETEC Perfactory D4K, Micro Plus | DLP | 25–105 | 25–100 | WIC100G, PIC100, EC500 | Perfactory RP + Magics | — |
| Rapid Shape S20+/S30+ | DLP | 21.5–34.5 | — | open (Liqcreate) | — | — |
| Phrozen Sonic Mini 8K S, Mighty 8K, XL 4K | LCD | 22–50 | — | W20/W40 | CHITUBOX | — |
| Flashforge Hunter / WJ51C | DLP / wax MJP | 62.5 / 2900 dpi | 25–200 / 15 | FH1200 / wax | Flashprint / WaxJetPrint | — |
| B9 Core 530/550 | DLP | 30 / 50 | 20–90 | Emerald, Yellow | B9 software | US (Stuller) |
| 3D Systems ProJet MJP 2500W/3600W | wax MJP | 1200/750 dpi | 16–32 | VisiJet M2/M3 CAST | 3D Sprint | Turkey reseller, China |
| Chinese/Turkish/Indian DLP: AccuFab, UnionTech, HeyGears, Uniz, NovaFab (Istanbul), Make3D EKA (Surat), DigiFabb | DLP/LCD | ~33–75 | — | PowerResins, HeyGears PAC10 | various | **DLP/LCD very common in Turkey**; India |

Corrections to common names: Flashforge's castable is **FH1200** (FH1100 is standard resin), and the
software is Flashprint. The DWS DFAB and Prodways D35 are dental machines. Not found under these names: "PlasCAST", "FotoCast", "DC100", "PLASTCAST" and "WIC300". No source names the printers Dubai jewellers use (`printer.gulf.gap`).

**The file problems that recur across printers, and what the export does about each:**

| Problem | What the export does |
|---|---|
| STL has no units, so cm/inch scale errors happen | mm, with `_mm` in the file name |
| Non-manifold edges, holes, flipped normals (PreForm/Magics auto-repair "may rebuild incorrectly"; Asiga Composer cannot edit) | closed 2-manifold, checked before writing |
| Several or stray shells ("BROKEN MODELS DETECTED") | one shell per cast part |
| Meshes far denser than the 22–85 µm pixels | 0.005 chord, ≤ 300k faces |
| Detail below the printer pixel, support marks on display faces, resin expansion cracking the investment | flag on the spec sheet: finest feature and the printer pixel it needs |

## 5. What factories need in the file

- **Formats.** STL is accepted everywhere.
  - 3DM is preferred by Stuller and accepted by Cooksongold, Kaprielian, Quality Casting, Mücevher Döküm (Istanbul), Saqlain (Dubai Gold Souk) and i.materialise.
  - JewelCAD shops (Hong Kong, Panyu/Shenzhen, Surat) exchange IGES/STL, so we offer **STEP/IGES on request**.
  - Shapeways takes no 3DM.
- **CAD software by region** (job ads and vendor pages):
  - Istanbul, Dubai and Mumbai: Rhino + MatrixGold dominate, with JewelCAD also in Turkey and ZBrush for sculpting.
  - Hong Kong and Surat/domestic India: JewelCAD.
  - Italy: RhinoGold, JewelCAD and 3Design.
- **How work arrives:**
  - Dubai: an STL over WhatsApp, quoted within the hour, or walk-in shops in the Gold Souk.
  - Turkey: web forms and email. Turkish casters send broken files **back to the customer** rather than repairing them.
  - India: web forms and email.
  - Turkey and India price printing per gram, and casting per kg after the sprues are cut.
- **Mesh:**
  - watertight;
  - one shell per part (Chemgold: "one booleaned solid"; Stuller wants separate parts *not* unioned in the 3DM);
  - two alloys go in two files;
  - no stones in the STL. Stuller wants stones in the CAD file or a full stone list, which our 3DM Gems layer and spec sheet provide.
- **Limits:**
  - 1M polygons and 64 MB (Shapeways), 50 MB (Cooksongold), 100 MB (Chemgold).
  - **5 MB** at S4 3D (Turkey), hence a light ≤ 100k-face STL as an option.
- **Shrinkage: the factory compensates.**
  - Cooksongold scales the file itself. Asiga/Liqcreate resin profiles carry the scale in the `.ini`. i.materialise calls it unpredictable. Every guide says "ask your caster".
  - **The engine ships at true size (1.000).** On request it applies **1.02** for all gold (1.5–2 % published; no per-karat source), and writes the factor in the file name and the spec sheet. Rubber-mould masters are separate: +6–12 %.
- **Sprues and supports:** none. The factory orients, supports and sprues in its own slicer, and extra volume raises volume-based quotes.
- **Stuller minimums:**
  - metal ≥ 0.5, culet clearance ≥ 0.5, openings 0.4–0.5;
  - raised letters 0.3 thick, ≤ 0.6 high;
  - up to 0.2 is lost to finishing.
- **Spec sheet:**
  - style and revision;
  - karat + fineness + colour;
  - **weight per karat**: the ordered metal in bold, plus 22/21/18/14 yellow;
  - ring size with the size system named, plus the inner diameter in mm;
  - stone list (shape, mm, count, quality, setting, set-in-wax yes/no);
  - finish (polish, rhodium);
  - stamp/hallmark request and the mark area;
  - units and scale applied, and the part list;
  - SOFT_KARAT and RISKY warnings;
  - the finest feature vs the printer pixel.
- **File naming** (our proposal; no factory standard was found): `<style>_<part>_<sizesystem><size>_<karat><colour>_v<rev>_mm.stl`, e.g. `JC1042_ring_US7_22Y_v1_mm.stl`. Delivered as one zip ≤ 25 MB.

## 6. Compared with CONVENTIONS and the merged knowledge (`vs_existing.csv`)

Totals: **15 AGREES · 8 CONFLICTS · 7 NEW**.

**CONFLICTS (the designer files win):**
- **Per-karat minimums** for prongs, shank, beads, bezel and ear posts against the designer floors. The floor stays the floor; 21k/22k raise only engine-generated parts, and below that value is a warning, never a failure.
- **Springs and clasp tongues** in 22k (sizing_findings' cast box-clasp tongue is kept for 18k/14k).
- **Printer-guide walls** of 0.6–1.0 against the designer 0.25/0.40/1.0. The designer values stay, flagged RISKY.
- **Default metal.** `engine/export.py` lists 24k/18k/14k/925/Pt and its test orders 14k. Under the founder rule the default is 18k yellow with 22/21/18/14 karats.

**NEW:**
- 21k density and its hallmark limits: 875 is not a CCM or BIS grade.
- Findings and solder must match the karat.
- Tension settings are barred in 21k/22k.
- Claw-set diamonds in 22k get the multipliers plus a hard-alloy suggestion.
- The printer-pixel note on the spec sheet.
- Cast 3–5 ‰ above the mark.

**AGREES:**
- Densities: 18k 15.5, 14k 13.07, 22k 17.8.
- Shipping at nominal size.
- One shell per part.
- STL + 3DM delivery.
- 0.005 chord and 300–500k faces.
- No sprues.
- mm units.
- The hallmark patch.
- Casting 585 for UAE 583.

## Gaps worth a follow-up

1. **Open the pages.** Every row is search-excerpt or derived. The first ones to open are the Cooksongold property sheets (22ct DS, 18ct KK/HCB), the Legor technical sheets, the two Stuller CAD/CAM standards PDFs (they settle 0.4 vs 0.5 openings and which shank gets 1.2 vs 1.7), UAE Cabinet Resolution 45/2018 (tolerance and solder clauses), BIS IS 1417/IS 3095 and GB 11887 (the tolerance clause).
2. **21k:** no supplier density, melting range, pour or flask temperature, or hardness. Ask a Gulf refiner (Emirates Gold, Kaloti) or Legor/Progold for a 21k alloy sheet.
3. **22k/21k yield strength:** none found. The multipliers rest on hardness as a proxy.
4. **GCC:** no GSO fineness standard was found. Turkey's 14 ayar fineness (583 or 585) is unconfirmed.
5. **Printers:** no source names the printers used in Dubai. Asiga SuperCAST X burnout, DWS 029JL2/XCluster detail and castable over-cure are still to find (the search budget ran out).
6. **Factories:** no Hoover & Strong, UPMR, Weston Beamor, Progold or Craftcloud file pages were found. No factory names a ring-size system or a per-karat shrink factor.
