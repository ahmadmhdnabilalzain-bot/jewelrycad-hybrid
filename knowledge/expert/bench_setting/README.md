# Stone setting and bench manufacturing: expert knowledge (2026-10-20)

This folder covers **what a setter and a caster need from our CAD file**: prong stock before and after
setting, how much metal the bearing cut removes, seat depth, culet clearance, bezel and channel walls,
pavé layout and beads, when a soft gem needs a bezel, and the casting rules the geometry itself must
respect. It goes one level deeper than `gems_settings/` (which sizes stones and settings) and
`metals_casting/` (which covers alloys, the foundry and factory files).

**Founder rule:** where research and our measured designer files disagree, **the designers'
production-proven files win**. Every rule is marked AGREES / CONFLICTS / NEW (§5), and
`engine_defaults.yaml` holds the decided values.

## 0. Sources and how they were read

- **Free, legitimate sources only:**
  - **GIA:** bench tips, quality-assurance benchmark pages, *Design with Melee*, gem care pages, and the
    1987 *Gems & Gemology* durability paper.
  - **Ganoksin:** articles by Revere, Lewy, Herner, Simon, Maerz, McFadden, Lewton-Brain and others, plus Orchid forum threads.
  - **Stuller:** Bench Jeweler articles and the CAD/CAM Production Standards PDFs (stuller.scene7.com).
  - **Trade press and associations:** JCK's *Practical Stone Setting* series (Alan Revere) and MJSA online library articles.
  - **Santa Fe Symposium** paper pages.
  - **Suppliers and services:** Formlabs white papers and support pages, Rio Grande instruction sheets,
    and the Cooksongold and Materialise design guides.
  - A Legor data sheet and a USPTO patent.
- **No book was used.** Revere's *Professional Stonesetting*, McCreight and Untracht were not opened in
  any form. Only articles these authors published for free on Ganoksin, JCK or MJSA are used. A
  self-check rejects any source from a pirate-book host.
- **How the pages were read:** this container cannot open the source hosts directly (DNS fails and the
  proxy refuses them). Every row was taken from web-search excerpts of the page named in `source_url`;
  its `evidence` column says `search-excerpt`. The `gems_settings` and `metals_casting` sessions hit the same limit.
  - Before Phase 3 code relies on an **L** row, re-check it against the live page.
  - Four Stuller rows cite a third-party mirror of Stuller's free CAD/CAM standard (cdn.hackaday.io), and are marked in `notes`.
- **Santa Fe Symposium:** only paper titles and abstracts came through, not full-text numbers. Those
  rows are qualitative:
  - Grice 2002, nickel white-gold head failures
  - Fischer-Bühner 2007, casting defects
  - Bell 2007, feeding
  - McKeer 2004, stone-in-place casting
  - Actis Grande 2013, thin casting
  - Skuratowicz & Nash 2004, *Judging the Quality of Stone Setting*, worth reading in full when access allows
- **Rules are written in our own words.** No passage is copied. At most a short quote under 15 words appears in `notes`.
- **Confidence:** **H** = a primary authority (GIA, a Stuller standard, Formlabs official, a Santa Fe
  paper) or ≥ 2 agreeing sources; **M** = one reputable source; **L** = a forum post, a retailer or one
  anecdote.
- **Self-check:** `python check_rules.py`. It validates every row and every rule id cited in
  `engine_defaults.yaml`. CI collects only `tools/test_*.py` and `engine/test_*.py`, so it does not run this script yet.

## 1. Files

| File | Rules | What it holds |
|---|---|---|
| `rules_prong_head.csv` | 68 | prong angle, bearing cut, seat depth, prong height before and after setting, V-prongs, gallery and culet clearance, platinum, prong size |
| `rules_bezel_channel_flush.csv` | 55 | bezel and tube walls and heights, flush seats, channel/bar/invisible settings, and **soft gems** (Mohs, toughness, cleavage, which setting) |
| `rules_pave_bead.csv` | 50 | pavé gaps and rows, border and bright cut, hole and seat sizes, bead size and spacing, beading tools, micro-pavé |
| `rules_casting_design.csv` | 74 | thick/thin transitions, sprue-friendly geometry, minimum features, holes and engraving, finishing allowance, shrinkage, stone-in-place, platinum |
| `engine_defaults.yaml` | | **the decided CAD values**, each tied to the rule ids it rests on and to the designer evidence |
| `check_rules.py` | | table self-check |

Columns: `id, topic, rule, parameter, value, value_min, value_max, unit, applies_when, cad_or_bench,
source_url, source_title, author, year, confidence, evidence, verdict, compared_with, engine_rule, notes`.

- **`cad_or_bench`:** **CAD** = the model must provide it; **BENCH** = the setter or caster does it;
  **BOTH** = roughed in CAD and finished at the bench.
- **Qualitative rules** ("never neck a gate") use `unit = bool` with value 1 (do) or 0 (don't).
- **Undated sources** have `year = n.d.`.

## 2. Prongs: CAD stock vs the finished setting

The key idea: **the CAD prong is stock, not the finished prong.** The setter cuts a bearing, bends the
tip over and trims it. The CAD must leave metal for every one of those steps.

| Quantity | Finished (bench target) | What the CAD provides | Rules |
|---|---|---|---|
| Prong angle | 70–80° (round, angled prongs) | the same | PR-001 |
| Bearing cut | 40–50 % of prong thickness removed (GIA). Platinum: about 40 %. Sources range from 25 % (Stuller CAD) and ⅓ (Lewy, Simon) to 50 % (JCK); always leave ≥ 50 % (JCK) | **no notch in the STL**; the prong centre sits on the girdle outline, so the girdle overlaps half the prong | PR-002, PR-009, PR-022, PR-033, PR-041, PR-045, PR-053 |
| Prong height | tip at 75–85 % of table height (GIA); 75–80 % of crown height (JCK) | **left long:** designers put tips 0.6–1.0 above the cup rim for ≤ 2 mm stones and rise 0.47 × stone above the upper gallery for centres | PR-004, PR-025, PR-046, PR-047, CD-054 |
| Contact | 33–50 % of the crown distance; platinum 30–50 %; princess V-prong about 50 % | none (bench) | PR-005, PR-008, PR-012 |
| V-prong height | princess in platinum: 90–100 % of girdle-to-table height with support, 100–110 % without | V section ≥ side prong section; a void at the point (the point touches no metal) | PR-010, PR-011, PR-049, PR-055 |
| Seat below the tip | one crown height (set with dividers) | prong above the girdle ≥ crown height + trim stock | PR-046 |
| Head OD across the prongs | — | stone + 1 prong diameter (JCK example: 6.1 stone + 1.2 → 7.3; designer prong circle = stone) | PR-042 |
| Gallery | the stone sits level just above the gallery wire, with no gaps | upper rail in the middle third of the girdle-to-culet height; 0.2–0.3 clear of a diamond pavilion, 0.3–0.5 of a coloured one; lower rail below the culet | PR-003, PR-050–052, PR-030 |
| Culet clearance | the culet touches nothing | ≥ 0.5 to the finger (Stuller); designer default 0.8 | PR-023, PR-060 |
| Prong diameter | — | floor 0.45 (Stuller) or 0.5 (Formlabs/Cooksongold); designers ship 0.55–0.62 (≤ 1.6 mm stones) → 0.60 → 0.70 → 0.17 × stone to 8 mm → 0.13 × stone above (never under 1.2) | CD-033, CD-034, PR-069–072 |

**Platinum:**
- Platinum prongs should be slightly larger than nickel white-gold prongs (GIA, no factor given). The
  engine uses 1.1×, marked as our own pick.
- Pt900/Ir is soft for large stones.
- Re-tip platinum with platinum wire and 14k white solder, never platinum solder (the heat would hurt the stone).

**14k nickel white gold heads** crack during setting from stress corrosion (Grice, SFS 2002). The spec
sheet should prefer palladium-white or yellow heads (PR-064).

## 3. Bezel, tube, flush, channel

- **Bezel height:**
  - The wall above the girdle is ≥ ½ the crown height (GIA). Our melee tube puts the girdle 0.15 below the lip, which meets this.
  - At least 10 % of the crown is burnished over and in contact (GIA) (BZ-001–003).
- **Wall:**

  | Source | Wall |
  |---|---|
  | Stuller CAD | cast bezel ≥ 0.45 |
  | Forum and survey | 0.5–1.0 |
  | Ganoksin | tube 0.5 under 5 mm; about 1.0 at 8 mm and over |
  | **Designers** | 0.4–0.5 at the base, tapering to **0.25 at the lip**; 0.8 for a large collet |

  The designers win (BZ-007, BZ-009–011, BZ-017).
- **Cabochon:** about ⅓ of the stone height sits inside the bezel (forum, L) (BZ-015).
- **Flush/gypsy:**
  - Through-hole 0.75 × stone, seat ledge ≥ 0.3.
  - The metal must be deeper than the stone, or the culet needs a hole out the back (BZ-021–024, PV-058/059).
- **Grooved channel** (no designer file yet):

  | Parameter | Value | Source |
  |---|---|---|
  | Width | 0.90–0.95 × stone | Ganoksin |
  | CAD cutter width | 0.95 (rounds), 0.98 (princess/baguette) | Stuller |
  | Cutter depth | 0.65 × stone depth | |
  | Wall before bearing | **1.00** | GIA |
  | Wall, pinpoint channel | ≥ 0.4 | Stuller |
  | Contact | about 10 % of the girdle | |
  | Stone gap | 0.15 | |

  The table sits flush with the wall top (BZ-025–039).
- **Bead-set bar** (what the designers ship, Five-Stone): channel = stone + 0.1, rails 0.55, gap 0.4
  with bead pairs, 1.2 blind floor. **The designer rail 0.55 overrules GIA's 1.0** for stones ≤ 1.5 mm.
- **Invisible setting:** the opening is 0.01 smaller than the distance between the pavilion grooves; rail tops are V-cut at 90° (BZ-043–045).

### 3.1 Soft and fragile gems: when prongs are wrong

| Gem | Mohs (GIA) | Weakness | Setting for a ring |
|---|---|---|---|
| Pearl | 2.5 | scratches, acids | peg cup and adhesive (not stone-set) |
| Opal | 5–6.5 | poor toughness, heat | full bezel |
| Turquoise | 5–6 | treated surface | bezel |
| Moonstone | 6–6.5 | 2 cleavage directions | bezel; pendant or earring preferred |
| Tanzanite | 6–7 | cleavage, fair–poor toughness | protective: bezel, halo or V-guards |
| Peridot | 6.5–7 | heat fracture | protective prongs or bezel |
| Emerald | 7.5–8 | fractured and filled | bezel, halo, half-bezel or V-prong corners |

- Pointed corners and thin girdles on any gem need bezels, half bezels or V-prongs, never a tension setting (GIA chipping article, BZ-061).
- GIA's 1987 durability paper puts fragile gems in pendants and occasional-wear rings (BZ-060).
- **Engine rule** (`engine_defaults.yaml` → `soft_gems`), our own threshold drawn from these sources:
  - **Trigger:** a ring stone with Mohs < 7, poor toughness, perfect cleavage, or exposed points.
  - **Default:** a bezel or guards.
  - **If the photo shows prongs:** keep them, use 6, guard the points, and print a warning on the spec sheet.

## 4. Pavé and beads

- **Two layouts with different stone gaps.** Mixing them up is the most common trap:

  | Layout | Gap | Evidence |
  |---|---|---|
  | **Beads or prongs between the stones in a row** | 0.35 (≤ 1.10 mm) / 0.45 (1.15–1.80) / 0.50 (≥ 1.85) | Stuller CAD; designer Five-Stone 0.4 at 1.5 mm agrees |
  | **Field pavé with beads in the interstices** | 0.05 (up to 0.15 on curves) | designer (B, A2, figurative); hand pavé "a paper's thickness" agrees |

  Hex rows are offset by half a pitch, with rows 0.866 × pitch apart (PV-010–016).
- **Border:**
  - GIA asks for ≥ 0.50 outside the outer stones; designer rails are 0.45–0.6, so the floor is 0.45 and the default 0.5.
  - A bright cut needs 0.5 per side, but thin fashion rows set the stone at 0.75 × band width (designer) (PV-001/002/039).
- **Seat:**
  - The top of the hole is 0.75 × stone (JCK, Ganoksin). This matches the designer cone that opens to 0.74 × stone.
  - The through-bore is 0.4–0.5 × stone (designer).
  - The table is flush with the surface (Stuller).
  - Seat bur 0.90–0.92 × stone (bench) (PV-031–038).
- **Beads:**
  - Cast beads ≥ 0.40 (Stuller), with 50–70 % standing proud.
  - Designer cast pins are 0.37–0.45 × stone (Ø0.43–0.65, figurative down to 0.35), shared, 3–4 per stone.
  - **Hand-raised** beads are 20–25 % of the stone (forum), sized by beading tools #0 = 0.25 mm in 0.05 mm steps (Rio/Esslinger; GRS #00 = 0.20).
  - Stuller wants beads at least 0.01 apart; the designers ship 0.05–0.2. Designers win, but beads must stay separate (PV-017–024, PV-040–046).
- **Micro-pavé:**
  - Stones under about 1.0 mm, set at 10–30× magnification.
  - Bead-setting works up to about 0.03 ct (≈ 2 mm).
  - Cast-in pinpoint beads are called "bulky" by one trade article, but every designer pavé file uses them (PV-053–056).

## 5. Casting-oriented design

- **Transitions:** no abrupt thick-to-thin steps, no thick-thin-thick feed paths (the thin part freezes
  first and starves the heavy part), and no alternating sections. Pad the thin link or feed the isolated
  mass directly. **No source gives a numeric maximum thickness ratio**, so the engine flags these
  shapes and does not auto-fix them (CD-018–022).
- **Sprue-friendly geometry:**
  - Feeders land on the thickest concealed face and feed thick to thin.
  - The sprue is at least as thick as the section it feeds (feed area 70–150 % of the attachment).
  - No necked gates.
  - Platinum needs heavier sprues, extra gates and a lighter master (CD-001–017, CD-073–080).
- **Minimum features:**

  | Source | Minimum |
  |---|---|
  | Stuller | structural 0.8; elements 0.5 thick × 0.6 deep; bezel 0.45; prong 0.45; opening 0.4–0.5 |
  | Formlabs | wall and prong 0.5 (0.3 prints bent); filigree 0.3 is fragile |
  | Cooksongold, Materialise | text stroke 0.3; recess ≤ 0.5; raised ≤ 0.6; detail 0.35 |

  **The designers ship below several of these** (filigree 0.25, pavé holes 0.35–0.40, shank 1.0). They
  win (CD-029–043).
- **Holes:** narrow, deep holes break the investment. Stuller accepts a 1.0 hole 1.35 deep and rejects a
  0.6 hole at that depth. The designers ship 0.4 seat holes through a 0.6–0.9 skin, so the engine flags a
  depth/diameter ratio above 2.25 (CD-038/039).
- **Finishing allowance:**
  - Production finishing removes up to about 0.2 (Stuller); polishing alone 0.1–0.15 in total (Cooksongold, Materialise).
  - A CAD 1.0 feature can end at 0.7 (Stuller example).
  - Leave 0.5–0.6 of setting metal around major stones (Herner); designer heads use 0.45–0.6 per side.
  - **The engine does not thicken designer gauges.** Their files are the pre-finish CAD and already
    absorb this loss. Prong tips and bead pins are left long instead (CD-049–054).
- **Shrinkage:**
  - Casting shrinkage of 18k and other gold: about 1 % from wax or resin pattern to metal (`metals_casting` vs.shrink_comp; `gold_production` gen.shrinkage.aog_cast, ganoksin_rule 1–2 %).
  - The other numbers are forum anecdotes: 6–8 % from master to metal, about 5 % for sterling, 2.5–7 % for wax, and up to 10 % reported for Castable Wax 40.
  - Post-cure resin shrinks under 1 % (Formlabs).
  - **The engine ships at nominal size;** the factory scales for its own process. This agrees with `gems_settings` VS-36 and `metals_casting` vs.shrink_comp. The forum habit of upsizing ¼–½ ring size conflicts with the designer files, which are sized exactly (CD-059–065).
- **Stone-in-place:**
  - Diamond, ruby, sapphire, garnet and CZ survive; emerald, opal and amethyst do not.
  - Each stone needs an open culet hole, and girdles must never touch (CD-067–072).

## 6. Comparison with our designer files and the other knowledge bases

What each rule was compared with (`compared_with` column):

| Abbreviation | What it is |
|---|---|
| **D** | the designer files: `analysis/CONVENTIONS.md` §3–4 and `analysis/pairs/GROUP_*.md` |
| **GS** | `knowledge/expert/gems_settings/` (PR #16) |
| **MC** | `knowledge/expert/metals_casting/` (PR #13) |
| **OR** | the old-repo pointers in `analysis/OLD_REPO_ASSESSMENT.md` §A7–A13 and §B (PR #4), re-read at the source (GIA, Stuller, Formlabs) rather than from the old repo's copies |

GS and MC were compared on their PR branches. Both have since merged; the merge changed none of the rows cited here (metals_casting only reworded its README and its vent row).

| File | AGREES | CONFLICTS | NEW |
|---|---|---|---|
| prong/head | 21 | 7 | 40 |
| bezel/channel/flush | 17 | 5 | 33 |
| pavé/bead | 13 | 13 | 24 |
| casting design | 33 | 13 | 28 |
| **total (247)** | **84** | **38** | **125** |

Most NEW rows are BENCH rules: what the setter does after casting, which our STLs cannot show.

### 6.1 Every CONFLICT and how it is resolved (the designer files win)

| Research says | Designer files show | Engine uses | Rules |
|---|---|---|---|
| Pre-cut seat ≤ 25 % of the prong; prong overlaps the girdle 0.15 (Stuller) | no notch; prong centre on the girdle outline (overlap = half the prong) | the designer pattern; the setter cuts the bearing | PR-022, PR-031 |
| Prong dome base level with the table (Stuller) | tips well above the table, left long | long prongs; the setter trims to 75–85 % | PR-025 |
| Model the setting 0.2 under the stone (forum) | cup OD = stone; melee bezel −0.05 | the designer values | PR-070 |
| Pear: 5 prongs (GIA platinum benchmark) | R46: collet + 2 round prongs + V-plate | follow the photo; designer pattern on collets | PR-016 |
| Princess: V-prongs | round corner prong tangent to the corner | round by default; V when shown | PR-020 |
| Add 0.2 finishing allowance (Stuller) | the designers' gauges are the final CAD | no blanket thickening | PR-028 |
| Bezel wall ≥ 0.45; large bezel 1.0–1.25 | tube lip 0.25; large collet 0.8 | base 0.45 → lip 0.25; 0.8 at ≥ 8 mm | BZ-007, BZ-010, BZ-017 |
| Channel wall 1.00 before bearing (GIA) | rails 0.55 (1.5 mm stones) | 0.55 ≤ 1.5 mm, 0.8 ≥ 2.5 mm, 1.0 only for larger stones | BZ-029 |
| Pavé gap 0.15 / 0.25 / 0.35–0.50 | field pavé gap 0.05 | 0.05 for field pavé; Stuller gaps for rows with beads between | BZ-037, PV-010–013 |
| Border / bright cut ≥ 0.5 a side | edge rail 0.45; fashion rows 0.15–0.2 a side | floor 0.45; fashion rows per the designer | PV-001, PV-002, PV-039 |
| Bead diameter 0.4–0.5, at least 0.01 apart; bead 20–25 % of the stone | beads 0.05–0.2 apart; Ø0.35 on figurative skins; pins 0.37–0.45 × stone | the designer values (cast-in pins) | PV-017, PV-019, PV-040, PV-056 |
| Printed holes < 0.5 may close; opening ≥ 0.4–0.5 | seat holes Ø0.34–0.40 cast | hole floor 0.35 | PV-064, CD-037 |
| Flush hole 0.5 × stone (JCK) | — (conflicts with Ganoksin 0.75) | 0.75 | PV-057 |
| Element 0.5 thick; resin wall 0.5; filigree 0.3 | filigree 0.22–0.30 | 0.25 floor, flag below | CD-030, CD-031, CD-035, CD-036 |
| Hole depth ≤ about 2 × diameter | Ø0.4 through a 0.9 skin (2.25) | flag above 2.25 | CD-038, CD-039 |
| Shank ≥ 1.2 (Stuller) | thin fashion shank 1.0 | 1.0 | CD-048 |
| Overlap joined elements ≥ 0.15 | cups sunk 0.06–0.21 | ≥ 0.06, prefer 0.15 | CD-044 |
| No necked gates | EE1/EE2 runners taper 1.2 → 0.6–0.7 | allowed on thin C-shapes; never into a heavy section | CD-007 |
| Resin: shell anything > 3–4 mm; hollow shell 0.7 | solid 22 g dragon; hollow shells 0.45–0.6 | CONVENTIONS §1 open-back policy; shells ≥ 0.6 for resin | CD-024, CD-025 |
| Upsize the model ¼–½ ring size | size label = inner Ø exactly | model at the ordered size | CD-065 |

### 6.2 What the old repo's pointers turned into (OLD_REPO_ASSESSMENT §A–B, re-read at the source)

| Old-repo item | Re-read at the source | Status here |
|---|---|---|
| §A7 GIA prong benchmarks (70–80°, 40–50 %, 75–85 %, 33–50 %, V 90–100 %) | all confirmed on GIA Bench Tip #17 and the platinum QAB pages; the platinum pages add 30–50 % contact, 40 % bearing, and V 100–110 % without support | AGREES (PR-001–012) |
| §A8 GIA melee: border ≥ 0.5; channel wall ≥ 1.0; 0.20 mm visible difference | confirmed on *Design with Melee* | border and wall CONFLICT (designer wins); 0.20 is NEW (PV-001, BZ-029, PV-003) |
| §A8 bead contact 30–40 %, flush 5–10 % | **not found** in any GIA excerpt | not used |
| §A9 Formlabs: prong 0.7, bezel 0.4, minimum wall 0.5 | minimum wall 0.5 and 0.3-bends confirmed in the Formlabs design-parameters PDF | CONFLICTS (designer floors win) (CD-035) |
| §A10 Stuller channel setting: channel 0.25–0.5 narrower, bur 0.2 under | confirmed on Stuller's *Techniques for Channel Setting* | NEW (BZ-031, BZ-032) |
| §A11 book worked examples (tube, bezel sheet) | not used: book-derived. Replaced by free Ganoksin and Orchid tube and bezel rows | — |
| §A13 gem Mohs table | confirmed on GIA care pages | AGREES (BZ-052–059) |
| §B Stuller earring post article | not reached in this pass | open item |

## 7. Gaps worth closing later

- **Santa Fe Symposium full texts.** They should give numeric thick/thin ratios, alloy shrinkage and
  stone-setting QC figures. Only abstracts were reachable.
- **Platinum Guild International manuals:** no figures came through.
- **An authoritative prong-diameter-by-stone-size table** (GIA, PGI or Stuller). Today the large-stone
  numbers rest on the designer files and forum posts.
- **GIA's bead-contact and flush benchmarks** (the 30–40 % and 5–10 % pointers in §A8): not found.
- **A grooved-channel designer file**, which would confirm or overrule the research channel numbers.
- **Live-page re-checks of every L row** once the environment's network policy allows gia.edu,
  ganoksin.com and stuller.com.
