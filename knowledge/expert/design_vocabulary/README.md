# Design vocabulary, styles and variation rules

The engine's expert knowledge for two jobs:

- **(a) Understand:** turn one photo into a structured DesignSpec. The vocabulary gives each part of the design a stable id.
- **(b) Vary:** produce variations that keep the concept and change the pattern, engraving or stones.

Everything is machine-readable YAML, and every item cites a source. `check_vocabulary.py` checks that every citation and cross-reference resolves.

## Files

| file | what it holds | engine step |
|---|---|---|
| [`taxonomy.yaml`](taxonomy.yaml) | Piece types and sub-types (rings, bracelets, pendants, earrings); band profiles; shank, head and gallery styles; chains (widths, lengths); bails; findings. Each item has a definition, photo cues and sources. | Understand: the DesignSpec `piece_type`, `shank`, `head`, `gallery` fields |
| [`techniques.yaml`](techniques.yaml) | Decorative techniques with dimensions, plus how each is built (`modelled` / `texture` / `post_cast`). Covers milgrain, filigree, granulation, engraving (hand, bright-cut, laser, machine, cast), relief, guilloché, enamels, openwork, twisted wire, textures. Also motifs, period style markers, and castability limits. | Understand (technique ids), Recommend (dimensions), Repair/Check (floors) |
| [`proportions.yaml`](proportions.yaml) | Proportion rules: head vs band, band width by archetype (as a ratio to the ID), stone vs finger coverage, three-stone and eternity rules, how designs scale with ring size, visual balance, non-ring sizes. | Understand (mm from a photo with no ruler), Vary (keep a variant inside the envelope) |
| [`variation_grammar.yaml`](variation_grammar.yaml) | Which attributes are **concept**, **free**, **bounded** or **coupled**; concept per family; 11 real design families showing how the houses themselves vary a concept; the step-by-step procedure for a variation. | Vary |
| [`brand_markers.yaml`](brand_markers.yaml) | 32 branded/iconic signatures for a resemblance **flag**, plus 9 generic iconic forms (Claddagh, gimmel, eternity, tennis, …). | Flag + user acknowledgment (never a refusal) |
| [`design_craft.yaml`](design_craft.yaml) | Composition (focal point, balance, rhythm, what looks cheap), order of carving and anatomy, lettering with Arabic, houses and periods, weight and comfort, openwork and finish, completing what one photo hides. Sourced, or marked as trade opinion. | Look, Sizes, hidden sides, sculpture, lettering |
| [`pairs_map.yaml`](pairs_map.yaml) | All 29 decoded designer pairs in `analysis/pairs/`, each mapped to its taxonomy and technique ids. | Training/eval labels; worked examples |
| [`sources.yaml`](sources.yaml) | Registry of the 153 general sources, with tier and access level. The 57 brand/legal sources are in `brand_markers.yaml`. | — |
| [`check_vocabulary.py`](check_vocabulary.py) | Self-check: parses every file, resolves every cited source, every item has a source, every pairs_map id exists, every decoded pair is mapped. | — |

Run the check:

```
uv run --with pyyaml python knowledge/expert/design_vocabulary/check_vocabulary.py
```

PyYAML is not a project dependency, and CI only runs `tools/test_*.py` and `engine/test_*.py`. Wiring this check into CI is left to whoever owns `tools/`, because this work stays inside this folder.

## How much to trust each number

Every source has an `access` field. **Read it before hard-coding a number.**

- **`repo` (strongest).** Measured by us on the designer training STLs: `CONVENTIONS.md` and `GROUP_*.md`. These are production-proven files.
- **`snippet`.** The URL appeared in web-search results, and the figure or definition comes from the search engine's summary of that page. The build sandbox could not open any page in full: WebFetch got a DNS failure and the proxy returned 403. Re-check a `snippet` number against the live page before it becomes a hard rule.
- **`gk` (weakest).** General trade knowledge or arithmetic, with no page behind it. Used only as a CAD default where nothing better was found.

Tiers:
- **A:** GIA, museums, Stuller, Ganoksin, casting services, CAD vendors, auction houses, court records, brand sites.
- **B:** trade press and major retailers' education pages.
- **C:** small blogs and forums.

### Floor policy

The founder's rule is that **the designers' own minimum gauges are the engine's floors**. Web casting guides are stricter:
- they ask for wire ≥ 0.8 mm and raised detail ≥ 0.35–0.5 mm;
- the designers ship cast filigree at 0.22–0.30 mm.

`techniques.yaml → castability` keeps the web limits as a **warning tier only**. The engine never thickens a design to meet them.

## What the engine does with it

1. **Understand.**
   - Classify `piece_type`, then `shank`, `head` and `gallery`, using the `photo_cues`.
   - List the techniques and motifs, and the period `style` from its `markers`.
   - Recover mm from the ring size together with the `proportions.yaml` ratios for that archetype.
2. **Variation.** Follow `variation_grammar.yaml → procedure`:
   - Lock the family's concept attributes.
   - Edit only free and bounded attributes.
   - Recompute the coupled dependents (for example, halo from centre, pitch from count).
   - Clamp to the proportion ranges and the engine floors.
   - Re-run brand matching on the variant.
3. **Brand flag.**
   - Match the DesignSpec against each marker's `distinctive` list.
   - All elements present gives the marker's `ceiling` confidence. A partial match gives one step lower.
   - Generic elements alone give no flag. Word marks (engraved brand text) are flagged on OCR text alone.
   - **Never refuse.** Flag it, and log the user's acknowledgment.

### Variation grammar in one table

| class | attributes | example from the houses |
|---|---|---|
| **concept** (locked) | piece type, layout topology, silhouette, signature motif, construction logic, symmetry | Alhambra keeps the quatrefoil and its bead rim in every size |
| **free** | metal colour, stone colour, engraving, texture/finish, milgrain on/off | LOVE in yellow, white and rose; Alhambra inlay in onyx, MOP or malachite |
| **bounded** | stone shape (same footprint class), stone size (±1 calibrated step), accent count, setting style, pattern swap (same scale class, ±20% coverage), shank style, proportions (±20%, ≥ floors) | Serpenti body changes Tubogas → scales → hex grid; Trinity band section changes round → cushion (2024); Messika Move goes from 3 stones to 1 (Uno) |
| **coupled** | these are recomputed, never left stale: head ← stone; halo OD ← centre; pitch ← count; per-size eternity count | — |

One exception: when the setting **is** the signature, prong count is concept, not surface. This applies to the Tiffany six-prong setting, Happy Diamonds and Mystery Set.

Our own rose-gold designer family behaves the same way. It keeps one construction (a stock half-shank and a Ø2.0 tube) and swaps the head motif. That is the `pattern_swap` the engine should offer.

## Taxonomy ↔ decoded designer pairs

Source of truth: [`pairs_map.yaml`](pairs_map.yaml). The table below was generated from it.

| pair | piece type | shank / head | techniques & motifs | style | flag |
|---|---|---|---|---|---|
| [`ring008`](../../../analysis/pairs/ring008.md) | Wire fashion ring | Split / No head (wire/openwork motif) | openwork.lattice | contemporary |  |
| [`ring021`](../../../analysis/pairs/ring021.md) | Solitaire | Plain / Tulip | – | contemporary |  |
| [`rg112`](../../../analysis/pairs/rg112.md) | Signet | Tapered / Signet table | engraving.relief_cast, motif.scroll | victorian |  |
| [`fivestone`](../../../analysis/pairs/fivestone.md) | Five-stone | Plain / Bar | – | minimal |  |
| [`adcad323`](../../../analysis/pairs/adcad323.md) | Half eternity | Shared-prong / Shared-prong row | – | classic |  |
| [`stark`](../../../analysis/pairs/stark.md) | Men's signet | Tapered / Signet table | relief.figurative, texture.oxidised, motif.sunburst | heraldic | ip.franchise_heraldry |
| [`r46`](../../../analysis/pairs/r46.md) | Cocktail / statement | Split / Basket | filigree, motif.scroll | victorian |  |
| [`rg154`](../../../analysis/pairs/rg154.md) | Motif fashion ring | Split / 3-prong | pave.bead_set, openwork.motif_frame | contemporary, botanical |  |
| [`rg158`](../../../analysis/pairs/rg158.md) | Motif fashion ring | Plain / No head (wire/openwork motif) | twisted_wire.round_wire_loop, pave.bead_set | contemporary |  |
| [`rg168`](../../../analysis/pairs/rg168.md) | Halo | Crossover / Halo head | pave.bead_set | contemporary |  |
| [`rg173`](../../../analysis/pairs/rg173.md) | Bypass / crossover / open | Bypass / Cluster head | setting.bezel_tube | contemporary |  |
| [`rg180`](../../../analysis/pairs/rg180.md) | Cluster | Tapered / Flower cluster | blind_pocket.cutout | botanical |  |
| [`rg188`](../../../analysis/pairs/rg188.md) | Cluster | Plain / Cluster head | motif.swirl | contemporary |  |
| [`rg190`](../../../analysis/pairs/rg190.md) | Wire fashion ring | Plain / Bezel (full/half) | twisted_wire.round_wire_loop | minimal |  |
| [`rg193`](../../../analysis/pairs/rg193.md) | Cluster | Plain / Cluster head | openwork.lattice, motif.ginkgo | art_nouveau, botanical |  |
| [`rg230`](../../../analysis/pairs/rg230.md) | Motif fashion ring | Plain / Bezel (full/half) | filigree, motif.scroll | victorian |  |
| [`panther`](../../../analysis/pairs/panther.md) | Figurative ring | Tapered / Figurative head | relief.figurative | figurative_animal | cartier.panthere (generic figure only → low) |
| [`dragon`](../../../analysis/pairs/dragon.md) | Signet | Tapered / Signet table | relief.sigil, texture.scale, motif.wing | figurative_animal, heraldic | ip.franchise_heraldry |
| [`scrollband`](../../../analysis/pairs/scrollband.md) | Wide ornamental band | Plain / No head (band) | relief.repousse_style, motif.acanthus, motif.fleur_de_lis, motif.scroll | baroque_revival |  |
| [`pavedome`](../../../analysis/pairs/pavedome.md) | Dome ring | Plain / Pave dome | pave.bead_set | contemporary |  |
| [`sunflower`](../../../analysis/pairs/sunflower.md) | Cocktail / statement | Wire bundle / Flower cluster | granulation, twisted_wire.rope, filigree, openwork.lattice | botanical, ethnic_filigree |  |
| [`mermaid`](../../../analysis/pairs/mermaid.md) | Figurative ring | Plain / Claw / Y-claw | relief.figurative, pave.bead_set, texture.scale | figurative_human |  |
| [`glbr0013`](../../../analysis/pairs/glbr0013.md) | Bar-link line bracelet | – | – | contemporary |  |
| [`glbr0020`](../../../analysis/pairs/glbr0020.md) | Station bracelet | – | – | contemporary |  |
| [`glbr0031`](../../../analysis/pairs/glbr0031.md) | Tennis / line bracelet | – | – | classic |  |
| [`gpd0006`](../../../analysis/pairs/gpd0006.md) | Solitaire pendant | 4-prong | – | classic |  |
| [`neck10010`](../../../analysis/pairs/neck10010.md) | Key charm | Bezel (full/half) | openwork.lattice, motif.star_rosette | victorian |  |
| [`earring122`](../../../analysis/pairs/earring122.md) | Drop / dangle | – | filigree, openwork.lattice | ethnic_filigree |  |
| [`crossrod`](../../../analysis/pairs/crossrod.md) | Geometric pendant | – | – | contemporary, minimal |  |

### Which pairs show each technique

- **Filigree:** `r46`, `rg230`, `sunflower`, `earring122`.
- **Openwork / lattice:** `ring008`, `rg193`, `sunflower`, `neck10010`, `earring122`. Open motif frame: `rg154`.
- **Pavé (bead-set):** `rg154`, `rg158`, `rg168`, `pavedome`, `mermaid`.
- **Relief:**
  - figurative: `stark`, `panther`, `mermaid`
  - repoussé-style: `scrollband`
  - sigil: `dragon`
  - cast engraving: `rg112`
- **Wire:** round-wire loops `rg158`, `rg190`; rope `sunflower`. Granulation: `sunflower`.
- **Textures:** scale skin `dragon`, `mermaid`; oxidised `stark`.
- **Other:** blind pocket `rg180`; stock bezel tube `rg173`.
- **Motifs:**
  - scroll: `rg112`, `r46`, `rg230`, `scrollband`
  - acanthus and fleur-de-lis: `scrollband`
  - ginkgo: `rg193`
  - swirl: `rg188`
  - sunburst: `stark`
  - star rosette: `neck10010`
  - wing: `dragon`

### Taxonomy with no decoded pair yet

These need training pairs before the engine is tested on them:
- **Rings:** three-stone, double or hidden halo, full eternity, toi-et-moi with two matched stones, tension, cathedral, knife-edge solitaire, stacking, chevron.
- **Other pieces:** bangles and cuffs, hoops, huggies and studs, climbers, chains as modelled pieces.
- **Techniques:** milgrain, enamel and guilloché.

## Conflicts between sources (summary)

Each one is recorded in full next to its item, under `conflicts:`.

- **Minimum shank:**
  - retailers: 1.5–2.0 mm
  - bench sources, Stuller and Materialise: 1.0–1.2 mm
  - designers ship 1.00 mm thick fashion shanks; the engine floor is 1.0 mm
- **Cast detail minimums:**
  - raised: 0.30 (Cooksongold), 0.40 (Shapeways) or 0.50 mm (Sculpteo)
  - unsupported wire: 0.8 or 1.0 mm, on two different Shapeways pages
  - all of these are far above the designers' 0.25 mm filigree
- **Milgrain:** hand wheels make 0.30–0.65 mm beads; the RhinoArtisan CAD default is 0.8 mm; the size-number meaning is disputed on Ganoksin.
- **Plique-à-jour maximum cell:** 3–4, 4.8, 6.35 or about 10 mm. Basse-taille "1–2 mm" relief is from one low-tier source and looks implausible.
- **Three-stone "sides 50–70%":** correct by carat, wrong by diameter. The rule is stored by carat, with a cube-root conversion.
- **Huggie inner diameter:** 6.5–9, 8–12 or 10–15 mm. Hoop size classes differ by brand, so the numeric diameter is stored instead.
- **Necklace naming:** 24 in is called either matinee or opera.
- **"Bridge":** either the structure under the head or the top of the shank.
- **Dates:**
  - Edwardian 1890s–1915 vs 1900–1915, on two GIA pages
  - Art Nouveau ends 1910 or 1914
  - Retro starts in the mid-1930s or 1935
  - Frivole 2003, not 2002
  - Divas' Dream 2016, not 2015
  - tennis bracelet 1978, not 1987
  - Yurman Cable 1982 vs 1983
  - Return to Tiffany 1966 vs 1969
- **Legal reporting:** some coverage says Tiffany v. Costco found "Tiffany setting" generic. It did not:
  - the Second Circuit vacated the judgment on descriptive fair use;
  - the parties settled in 2021;
  - so the form is treated as generic (info note only), and the word is a protected mark.

## Known gaps

No source was found for:
- hand, laser or CNC engraving **depth**
- MatrixGold or RhinoGold default parameters
- an openwork bridge minimum
- Ra values for hammered or sandblasted finishes
- twisted-wire pitch
- an authoritative prong-vs-carat table
- per-type chain gauges
- the definitions of compass prong, illusion plate, peek-a-boo and rabbit-ear bail

The CAD defaults for all of these are marked with the `gk` source. They should be replaced by measurements on designer files when more pairs are decoded.

Ownership: stone seat and prong geometry belong to the **gems & settings** knowledge base, findings dimensions to **sizing & findings**, and alloy weights to **metals & casting**. This folder only names them and cross-checks proportions.
