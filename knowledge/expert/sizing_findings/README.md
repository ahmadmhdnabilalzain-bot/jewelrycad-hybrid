# Sizing standards and findings: expert knowledge base

This folder is what the engine knows about **main sizes** (ring, bangle, bracelet, chain, anklet,
earring drop) and **findings** (posts, backs, ear wires, hoops, jump rings, bails, clasps, hinges,
wire gauges). It also records which parts are cast and which are bought.

Every number lives in a CSV row with these fields: `value`, `unit`, `applies_to`, `source_name`,
`source_url` and `confidence`. The section [vs our measured designer files](#vs-our-measured-designer-files)
checks the research against the production-proven designer STLs. When the two disagree, **the
designers win.**

Built 2026-10-20. All dimensions are in mm unless a row's `unit` says otherwise.

## Files

| file | rows | what |
|---|---|---|
| `ring_sizes.csv` | 51 | Ring sizing systems:<br>• US/CA formula, steps and checks<br>• UK/AU (BS 6820), ISO 8653/EU, Swiss, Japan, China, India (IS 15892)<br>• wide-band and comfort-fit adjustments<br>• tolerance, mandrels, ring-blank formula |
| `ring_size_table.csv` | 41 | US 3–13 in **quarter** steps → inner Ø, circumference, UK/AU letter, EU/ISO, Japan, Swiss, India |
| `other_sizes.csv` | 119 | Sizes for:<br>• bangles: round S/M/L, Indian 2-2…2-12, ovals, Cartier LOVE<br>• cuffs: inner size and opening gap<br>• bracelets: length per wrist and style<br>• necklaces: lengths and where they sit<br>• anklets, earring drop/hoop sizes, chain widths |
| `earring_findings.csv` | 73 | Ear posts (Ø, length, notch, pads, threaded), backs (friction, screw, disc), lever-backs, French wires, hoops, hinged hoops and huggies, piercing gauge, lobe |
| `findings.csv` | 112 | Wire/sheet gauge rules, jump rings (aspect ratio, ID vs wire), bails (rabbit-ear, enhancer, opening rule), lobster, spring-ring, box and toggle clasps, figure-8 safeties, hinge tube/knuckles/pins, tennis link pitch, chain widths, cast vs bought, brooch pin stem, pin back and catch |
| `wire_gauge.csv` | 23 | AWG = B&S gauge 8–30 in mm and inches (ASTM B258 formula), with British SWG of the same number for contrast |
| `cast_vs_bought.csv` | 14 | Engine-facing list: what goes into the cast STL, and what goes on the spec sheet as a bought part |
| `vs_designer_files.csv` | 30 | Research vs `analysis/CONVENTIONS.md` §2/§5 and `analysis/pairs/GROUP_nonring.md`: **AGREES / CONFLICTS / NEW**, and the rule the engine uses |
| `check_sizing_findings.py` | — | Self-check (see below) |

Column conventions:
- `value` is a number, or a range written `lo..hi`.
- Rows whose `unit` is `text`, `enum`, `letter`, `formula` or `bool` carry a word or expression instead.
- `confidence`:
  - **H**: a standard, a definitional conversion, or ≥ 2 independent professional sources agree
  - **M**: one professional source (Stuller, Rio Grande, Hoover & Strong, Halstead, Otto Frei, Ganoksin, GIA, Tiffany, Cartier)
  - **L**: retail/blog sources, or a number we derived ourselves

Run the self-check from this folder with `uv run python check_sizing_findings.py`. It checks four things:
- every row of every CSV has the six required fields and an `http` source;
- values parse;
- every row of the ring table obeys the US formula and C = π·ID;
- every AWG row obeys the ASTM B258 formula.

## How the numbers were sourced (read this before trusting an M row)

The research was done on 2026-10-20 by four web-research passes.

**The cloud environment's network policy blocked opening the pages themselves.** The blocked hosts
included `en.wikipedia.org`, `iso.org`, `gia.edu`, `stuller.com`, `riogrande.com` and `ganoksin.com`.
Every number therefore comes from **search-engine excerpts of the cited URL**, not from opening the page.

This affects confidence in two ways:
- Rows backed only by an excerpt are marked as such in `notes`, and are rated **M at most** unless a
  standard or several sources agree.
- Formula-derived values (US/UK/ISO/Swiss/Japan, AWG) are exact by construction and are cross-checked
  against GIA, Stuller and Tiffany figures.

Next step: once the environment allows these hosts, re-open the M rows that the engine actually uses.
Start with the ear posts, Stuller lobsters and bails, and the Rio Grande bangle sizes, and upgrade them
or correct them.

Not found from any source, so not stated as fact here:
- a numeric hinge pin-to-tube clearance;
- an ear-post thread pitch;
- the 7 mm spring ring;
- the 19 mm lobster;
- a professional huggie-ID standard;
- collar (12–13 in) and shoulder-duster lengths;
- the actual tables in Hoover & Strong product specs.

## Quick reference for the engine

### Rings
- **US/Canada:** ID = 11.63 + 0.8128 × US. That is 0.2032 per quarter size.
  - Circumference = π × ID, which is 2.553 per size. `ring_sizes.csv` rows RS001–RS009.
- **ISO 8653 / EU:** size = inner circumference in mm. The ISO ring stick covers sizes 41–76. India's IS 15892:2019 is the same standard.
- **UK/AU (BS 6820:1987):**
  - circumference = 37.5 + 1.25 × letter index (A = 0);
  - a half letter is 0.625;
  - after Z come Z+1, Z+2 and so on.
- **Swiss:** circumference − 40.
- **Japan:**
  - ID = 13 + (n − 1)/3, i.e. ⅓ mm per size;
  - China uses the same column in GIA's chart;
  - Indian retail sizes follow the same column within 0.1–0.3 mm (L).
- **Tolerance:** the trade accepts ±⅛ size, i.e. ±0.10 mm ID (Stuller). The engine targets ±0.05 mm.
- **Comfort fit:** the buyer orders ¼–½ size down. Wide bands: the buyer orders +¼ (5–6 mm) to +½ (7–8 mm). Both are **buyer advice, never a geometry offset** (see the conflicts below).

### Other sizes
- **Round bangle ID** = closed-hand circumference ÷ π.
  - Rio Grande: S 60.3, M 66.7, L 69.9.
  - Indian sizes: 2 in + n/16 in, so 2-2 = 54.0 … 2-12 = 69.9.
- **Bracelet length** = wrist + 12.7 (general). Tennis bracelets: wrist + 0 to 12.7. Charm bracelets: wrist + 20.
  - Rio Grande women's: 7 / 7.5–8 / 8.5 in. Men's: 8 / 8.5 / 9 in.
- **Necklaces:**

  | length | in | mm |
  |---|---|---|
  | choker | 14–16 | 356–406 |
  | princess | 18 (most common women's) | 457 |
  | matinee | 20–24 | 508–610 |
  | opera | 28–32/35 | 711–813/889 |
  | rope | 36+ | 914+ |

  - Length is measured end to end, clasp included.
  - Men's: 20–24 in.
- **Anklet:** 9.5–10 in (241–254) + a 25–50 extender.
- **Earrings:**
  - French hook height 20–24 (20 is the anchor), wire 20–22 ga (0.64–0.81).
  - Hoops are sized by **inner** Ø: huggie 6–10, small 12–20, medium 20–35, large 40+.

### Findings
- **Ear post:**
  - Ø 0.76 (.030 in, US standard) or 0.80 (EU). Thin 0.66, heavy 0.91–1.12.
  - Length 9.4–9.5 (⅜ in) or 10.9–11.1 (.437 in).
  - Notch about 2 from the tip.
  - Standard friction back is 5 mm with a 0.81 hole.
  - The post is always **bought**, then soldered or laser-welded on.
- **Lever-back:** about 9.5 × 16–17, wire 20–21 ga.
- **Hinged hoop:** about 2.25 tube on a 9.5 hoop (Stuller 20004).
- **Jump ring:**
  - OD = ID + 2 × wire.
  - Aspect ratio AR = ID ÷ wire: 3–6 for chains (Rio Grande), ≥ 3.3 for European 4-in-1.
  - Stuller names rings by ID, Fire Mountain by OD.
- **Bail:**
  - Stuller rabbit-ear voids run 3.6 × 2.0 to 4.8 × 2.7.
  - Enhancer bail is 6 × 6 inside.
  - Opening ≥ widest part that must pass + 0.5–1.5 (L).
- **Lobster clasps (Stuller):** 8.5 × 3.25, 10.25 × 3.75, 11.75 × 4.25, 13.5 × 5.25. Spring rings: 5–6.
- **Box clasps:**
  - Stuller line-bracelet catch: 8.5 × 3.25.
  - Hidden box: 6.7 × 3.2 to 11 × 10.
  - Figure-8 safety: 10.6–12.6 long.
- **Hinge:**
  - Odd knuckle count, 3 minimum, 5–7 on long hinges.
  - Rivet pin overlength 1.25–1.5 per side.
  - Stock tube pairs (OD/ID): 1.6/1.15, 2.0/1.5, 3.0/2.26.
- **Wire gauge:** AWG (B&S) n has d = 0.127 × 92^((36−n)/39).
  - 18 = 1.024, 20 = 0.813, 22 = 0.643, 26 = 0.405, 30 = 0.255.
  - **SWG is a different scale:** 20 SWG = 0.914.

### Cast vs bought (`cast_vs_bought.csv`)

| | parts | where they go |
|---|---|---|
| **Cast** (modelled) | shank, head, gallery, prongs, seats; the piece's own bail; line-bracelet links and the stone-set box clasp; station bar; drops and hoops; bangle halves | the STL |
| **Bought** (never modelled) | chain, clasps on chains, jump and split rings, ear posts, backs, ear wires, lever-backs, hinge tube and pin, wire, sheet and solder | the spec sheet |

This agrees with CONVENTIONS §1 and with the Stuller and Ganoksin sources.

## Conflicts between sources (noted, not hidden)

| topic | conflict | what we use |
|---|---|---|
| UK letter A | 37.5 (ringsizes.biz, BS 6820) vs 37.2 (ringchart.co.uk) | 37.5 (standard) |
| US↔UK/EU mapping | Charts disagree by 0.1–0.3 mm or one half letter. US 6 is listed as L½ or M; US 5 as EU 49 or 50 | compute from the formulas; never copy a retail chart |
| Cartier vs Tiffany | about ¼–½ US size apart (Cartier 50 mm = US 5¼) | ISO circumference is the truth |
| Japan standard name | sources say "JIS" or "JCS"; no JIS ring-size number exists; Wikipedia says the scale is non-linear but published tables are linear | linear ⅓ mm (L) |
| Japan above US 8 | The linear ⅓ mm formula maps US 9 to JP 19 and US 10 to JP 21. Common retail charts say US 9 = JP 18 and US 10 = JP 19–20, i.e. 1–2 sizes lower. The table's `japan` column is formula-derived | treat the Japan column as L. Convert a Japanese order through the Japanese seller's own ID if available |
| India size 13 | 52.8 (Malabar) vs 53.1 (Ethera) | the Japan column (L) |
| Post Ø "0.8 mm standard" | Halstead lists 0.8 mm as ".030 in", but .030 in = 0.76; Stuller 1800 is listed as .033 × .432 and as .03 × .437 | 0.76 (US) and 0.80 (EU) are two sizes |
| Piercing | the "18 ga gun stud" claim is unconfirmed; cartridge studs are 20 ga (0.8); old spring guns used 16 ga | 0.8 |
| Hook height | GROUP_nonring anchor 18–20 vs catalogues 20–24 | 20 |
| Bangle S/M round | Rio Grande 60.3/66.7 vs Etsy 57.2/63.5 vs Missoma 60/64/68 (L is 69.9 everywhere) | Rio Grande |
| Opera / rope necklace | opera 28–32 (Rio Grande) vs 28–35 (Stuller) vs 24–35 (Blue Nile); rope from 36 (Blue Nile) vs 45 (Stuller) | Rio Grande / Blue Nile |
| Bracelet average | Brilliant Earth: women 6.5–7 in. Rio Grande runs longer: women 7.5–8 in medium | wrist + allowance; 7 in default |
| Hoop size classes | Astrid & Miyu: small 9–12. Blue Nile: small 12–20, and Blue Nile's own products don't match its guide | Blue Nile guide, by ID |
| Ganoksin "24 gauge" | the article calls 0.4 mm "24 gauge"; B&S 24 = 0.511 | B&S table |
| Jump ring naming | Stuller names by ID; Fire Mountain names by OD (a "4 mm" 20 ga ring has a 2.4 ID) | always store the ID |

## vs our measured designer files

Compared against `analysis/CONVENTIONS.md` §2 (ring sizing and shank), §5 (bracelets, pendants,
earrings, bangles) and `analysis/pairs/GROUP_nonring.md`. Full rows, with links to both sources, are
in `vs_designer_files.csv`. Result: **21 AGREES, 3 CONFLICTS, 6 NEW.** In every conflict the designer
value stays, per the founder rule.

| topic | designers measured | research | verdict | engine rule |
|---|---|---|---|---|
| US 7 ID | 17.33 (Five-Stone; PDF 17.35) | 17.32 (formula) | AGREES | ID = 11.63 + 0.8128·US |
| US 8 ID | 18.15 (ADCAD-323) | 18.13 | AGREES | Δ 0.02, inside ±0.10 trade tolerance |
| US 8.5 ID | 18.53 (Ring008A1) | 18.54 | AGREES | quarter steps 0.2032 |
| default size | US 7 = 17.3 | Tiffany US 7 = 17.3 | AGREES | US 7 for previews only |
| size label | ID in 0.1 mm (Stark "175") | ISO = circumference | AGREES | ISO = π × ID; parse labels by range |
| tolerance | engine ±0.05 | Stuller ±⅛ size = ±0.10 | AGREES | keep ±0.05 |
| comfort fit | every ring flat inside | buyer orders −¼…−½ | **NEW** | flat by default; offset only if a comfort fit is ordered |
| wide band | 4.0–6.1 wide bands built at the label ID | buyer orders +¼…+½ | **CONFLICTS** | geometry = ordered ID; the upsize is buyer advice at order time |
| ring blank | shank regenerated in CAD | (ID + t)·π, +0.5 if > 4 wide | **NEW** | sanity check only |
| oval bangle M | about 60 × 47–54 (designer pieces) | 60 × 47…52 (retail) | AGREES | about 60 × 50 |
| round bangle | — | 60.3 / 66.7 / 69.9 (Rio Grande) | **NEW** | ID = hand circumference ÷ π |
| cuff gap | about 30, 25–35 (designer pieces) | 27–35 (brands) | AGREES | about 30, range 25–35 |
| bangle hinge | pin hole about Ø2.2, wall ≥ 0.9 | stock tube 3.0/2.26; odd knuckles | AGREES | cast bore 2.2 for a bought 2.0–2.1 pin |
| tennis pitch | 5.3 for 4.5–5.0 stones | ≈ stone + 0.42 (derived) | AGREES | repeat links, never scale |
| line bracelet length | ≈ 165 (0031) | women 165–178 | AGREES | default 7 in |
| station bar | fixed ≈ 60, the chain changes | wrist + 12.7 | AGREES | chain per side = (L − 60 − clasp)/2 |
| box clasp size | 6.95 × 3.96 … 11.4 × 6.4 | Stuller 6.7 × 3.2 … 11 × 10 | AGREES | scale by link width |
| box clasp tongue | **1.1–1.56 cast** | 0.4–0.7 fabricated sheet (Ganoksin) | **CONFLICTS** | cast tongue 1.1–1.56; 0.4–0.7 is only for a folded sheet tongue |
| safety | lever 9.0 × 2.83 | figure-8 10.6–12.6 | AGREES | cast lever or bought figure-8 |
| bail jump ring | OD 2.2–2.4 / ID 1.0 / wire 0.6–0.7; ID 2.0 / wire 1.0 | Stuller JR13: OD 2.3 / ID 1.3 / wire 0.51 | AGREES | OD = ID + 2·wire |
| bail vs chain | ID 1.0–2.1 | opening ≥ passing part + 0.5–1.5; lobster 3.25–4.25 wide | **CONFLICTS** | keep ≥ 1.0 (designer floor); enlarge only when the ordered chain is wider than ID − 0.5 |
| rabbit-ear bail | void 2.8 × 3.6, wires 1.1 × 0.91 | Stuller 3.6 × 2.0 … 4.8 × 2.7 | AGREES | inside the catalogue range |
| French hook | 18–20 tall, 0.7–0.8 wire (anchor) | 20–24, 0.64–0.81 | AGREES | anchor 20 |
| drop top eye | OD 3.1 / ID 1.6 / wire 0.8 | ear-wire loop 1.2–2.9 | AGREES | ID 1.6 |
| hoop size | OD 20.67 / 13.2 | retail sizes by ID: small 12–20 | AGREES | convert OD → ID before matching |
| ear post | none (bought) | 0.76/0.80 × 9.5/11, notch at about 2 | **NEW** | never cast; mark the position and list the post and back on the spec sheet |
| findings bought | chain, clasps, ear wires, jump rings not modelled | Stuller/Ganoksin: die-struck/drawn | AGREES | spec-sheet metadata |
| chain length | metadata only | 16/18/20/24/30/36 in | AGREES | default 18 in women's, 20–24 in men's |
| joint clearance | designers ship 0; engine adds ≥ 0.3 | no numeric source; rivet overlength 1.25–1.5 | **NEW** | ≥ 0.3 when cast in place |
| gauges in B&S | 0.25 / 0.4 / 0.6 / 0.8 / 1.0 | B&S 30 / 26 / 22–23 / 20 / 18 | **NEW** | nearest B&S gauge for bought wire |

What the conflicts mean for the engine:
1. **Wide bands:** never add the wide-band upsize to the geometry. Designers build every width at the
   labelled ID. The upsize belongs in the size advice shown to the buyer.
2. **Cast box-clasp tongues** stay 1.1–1.56 thick. The thin 0.4–0.7 figure is for fabricated tongues,
   which get their spring from a work-hardened fold.
3. **Bail openings:** the designer floor stays. The new chain-fit check only ever enlarges a bail.
