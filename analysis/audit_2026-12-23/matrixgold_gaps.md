# MatrixGold and Rhino jewelry tools against our code (ledger #117)

2026-12-23. Replaces nothing: `library_gaps.md` is the part list; this is the tool list, checked against today's code.

**Sources.** Gemvision's public *MatrixGold Software Training Guide* (2019, `s3.amazonaws.com/gemvision.com/Manuals/`),
its command names in brackets. Web search summaries for MatrixGold 4.1 (Advanced Pavé), RhinoArtisan 7, RhinoGold 6.6
and CrossGems. Vendor and course pages outside this session's network were left alone, so newer tools may be missing.
Nothing was opened, decompiled or copied.

**Read the columns.** Photos = pieces of the 31 in `analysis/bench_complex/readings.json` that ask for it (`-` = not
recorded there). Proven = what a test or guard shows today. Paths under `engine/`. Who: **B** stones (this table's
author), **A** surfaces, **C** worn parts, pave = sessions 03/05/08.

**Holding check used:** `cad/quality.stone_checks:373` (contacts gap <= 150, metal over the girdle, sunk, culet,
clash). Run today on `claw_head` and `bezel_head` for round, oval, pear, marquise, cushion, heart, princess, emerald,
asscher, radiant, baguette and trillion at W 2, 4 and 7 mm: all pass, widest claw contact gap 106 deg.

## Gems and cutters

| Tool (theirs) | What it does | Our call | Proven, test | State | Photos | Who |
|---|---|---|---|---|---|---|
| Gem loader [gvGem] | a stone of a cut and size | `export.Stone` (export.py:91), cuts export.py:74 | 17 cuts + cabochon, `test_export` | PARTLY: no briolette; hexagon, kite, trapezoid, half-moon 1.2-10 mm wide, `cad/test_new_cuts` | round 23, cabochon 5, pear 3, marquise 2, baguette 2, asscher 1, mixed 1; the five added or missing 0 | B |
| Gem creator (custom cut from a curve) | stone from any outline | none | - | MISSING | - | B |
| Gem cutter / seat [gvGemCutter] | seat and light hole | `cad/heads.seat_cutter:206`, `seats.fancy_seat:926` | 1.2-10 mm, `cad/test_heads`, `test_single_seats` | HAVE (our 13 cuts) | every stone | B |
| Micro prong cutter [gvMicroProngCutter] | bur cuts between melee | `bench/pave` `_cutters:819`, `_bright_cut:1061` | 0.8-2, `bench/test_pave` | PARTLY: inside pavé only, no cutter along a picked row | - | pave |
| Scallop / fishtail cutter [gvScallopCutter] | U and V cuts between stones on an edge | none | - | MISSING | - | B |
| Azure cutters | open holes behind stones inside the shank | `seats.open_gallery:1142` (basket only) | `test_seats` | PARTLY: no azure under a pavé run | - | B |

## Holders

| Tool | What it does | Our call | Proven, test | State | Photos | Who |
|---|---|---|---|---|---|---|
| Head builder [gvHead] | prong head on a gem, rails | `cad/heads.claw_head:536` | 1.2-10 per cut, `cad/test_heads` | HAVE | prong 7 | - |
| V, double, compass, flat-tab prongs | prong styles | `cad/heads.claw_layout:289` | same | HAVE | - | - |
| Prong placer / prong on surface [gvProngPlacer] | prongs where you click, shared prongs on a group | layout is fixed per cut (`claw_layout:289`); shared: `cad/heads.cluster_head:802`, `cad/row_head.build:279` | `cad/test_row_head` | **PARTLY: no free placement on an outline** | 7 (prong) | B |
| Bezel builder [gvBezel] | wall round a gem or curve | `cad/heads.bezel_head:593`, `seats.stone_rim:1016` | 1.2-10 per cut, `cad/test_heads` | PARTLY: stone cuts only, no traced curve, no half bezel | bezel 11 | B |
| Under bezel [gvUnderBezel] | second wall / gallery under a bezel | `cad/under_bezel.build` | 2-10 mm, window >= 0.4, `cad/test_under_bezel` | HAVE | 0 | B |
| Gallery rail [gvGalleryRail] | rails and windows under a head | `claw_head(rails=)`, `seats.open_gallery:1142` | 1-2 rails, `test_seats` | HAVE | - | - |
| Halo, hidden halo, double [gvHalo] | melee round any outline | `cad/heads.halo_head:634`, `seats.halo_head:630` | centre 4-7, 1-2 rows, `test_seats`, `test_stone_count` | HAVE | 1 | - |
| Cluster | packed stones, shared claws | `cad/heads.cluster_head:802`, `cad/clusters` | centre 2-4, `cad/test_heads` | HAVE | 2 | - |
| Flush / gypsy | stone sunk in plain metal | `seats.single_seat:1007` into a form, rim `stone_rim:1016` | `test_single_seats` | PARTLY: no burnish-edge builder with its own floor check | 1 | B |
| Tension | two shoulders hold the stone | `seats.tension_head:1487` | `test_seats_rows`, no size range | PARTLY | 3 | B |
| Pearl cup [gvPearlCup] | cup and peg | `bench/pearls.drilled_pearl` | peg and wall guards, `bench/test_pearls` | PARTLY: no half-drilled cup | - | C |

## Rows and fields

| Tool | What it does | Our call | Proven, test | State | Photos | Who |
|---|---|---|---|---|---|---|
| Channel builder / cutter [gvChannelCutter], channel studio | two walls along a line of gems, any curve | `channel_band.build:179` (round band), `seats.channel_head:1369` (flat or cylinder) | `test_channel_band` (N1, N3), `test_seats_rows` | **PARTLY: no walls on an arbitrary 3D path** | 2 | B |
| Bar setting | bars between stones | `seats.bar_head:1425`, `cad/row_head` | 5-6 stones, `test_seats_rows` | PARTLY: straight or ring row only | row 5 | B |
| Gems on curve / between two curves / on ring rail [gvGemsOnCurve] | rows of stones following a curve | `cad/rows.lay:120`, `cad/rows.field:159`, `bench/pave` `lay='rows'` | `cad/test_row_head`, `bench/test_pave` | PARTLY: track or pavé only, no one call from a curve | row 5, line 2 | B |
| Pavé freeform, several sizes (4.1 Advanced Pavé) | fill a surface | `bench/pave.pave:1090`, `cad/heads.pave_field:911`, `surface_pave` | 0.8-2 mm, `bench/test_pave`, `test_pave_held` | HAVE (rounds) | 14 | pave |
| Locked stones, border distance | keep clicked stones, margin to the edge | `bench/pave.Field` `lay='centres'`, `gives_mm` (pave.py:82) | `bench/test_pave` | PARTLY: border set by rule, not asked | - | pave |
| Fancy-cut pavé | pavé of baguette, princess, pear | `cad/fancy_pave.build` (square cuts), `cad/channel_path` (baguette) | 1.3-3 mm, 1-4 rows, 30-200 deg, `cad/test_fancy_pave` | PARTLY: no pear | 0 (CB17 asks pear pavé drops, rounds) | B |
| Invisible / mystery | no metal seen between stones | none | - | **NOT BUILT**: held by grooves under the girdle; our gate (`cad/quality.stone_checks`) asks metal over the girdle and our stones have no grooves | 0 | B, needs grooved stones and a setter |
| Eternity | full / half row round the band | `channel_band.build:179`, `cad/heads.pave_band:982`, `cad/eternity.build`, `row_head.ring` (half) | shared prong: 1.5-3.5 mm, inside 14-22, `cad/test_eternity` | HAVE | 1 | B |

## Shanks, form and surface

| Tool | What it does | Our call | Proven, test | State | Photos | Who |
|---|---|---|---|---|---|---|
| Ring rail, outside / bypass / cathedral rail | the ring's inner and outer curves | `cad/shanks.build:644`, `shank.make_shank:226` | US 5-12, `cad/test_shanks` | HAVE (families, not a free-drawn rail) | - | A |
| Profile placer, sweep 1/2, profile cap | cross-sections along rails | `shank._section_wire:114`, `cad/shank_types.shape:31` | `cad/test_shank_types` | PARTLY: fixed section families | - | A |
| Split, bypass, twist, taper, shear | shank shapes | `cad/shanks`, `cad/shank_types_bands` | `cad/test_shank_designs` | HAVE | bypass 1 | A |
| Signet | table top with shoulders | `seats.signet_table:1531`, `cad/shank_types_bands` | `test_seats_rows` | PARTLY: cushion / flat tables | 3 | A |
| Smart flow (flow along surface) | wrap a flat design on a form | `engine/bench` charts (`patterns.Panel:88`), `bench/pave` on skin | `test_bench_patterns` | PARTLY: charts, not any surface | - | A |
| Jali / pattern / cutwork | pierced pattern | `bench/patterns.Panel:88`, `bench/pierced`, `lattice` | web >= 0.2, `test_bench_pierced` | HAVE (flat, dome, ring) | openwork 5 | A |
| Polar array, mirror, object on curve, pipe, blend, fillet, offset | general modelling | numpy / manifold / cadquery in each builder | per builder | HAVE (in code) | - | - |
| Rope [gvRope], milgrain | twisted and beaded trim | `bench/strands`, `cad/ornaments.milgrain:422` | `cad/test_ornaments` | HAVE | rope 2, milgrain 2 | A |
| Text objects, text on curve [gvTextOnCurve] | letters raised or cut | `lettering`, `bench/words` | `test_fit_words`, `test_bench_signet` | HAVE | engraving 8 | A |
| Under relief / figurative (ZBrush-style work) | sculpted form | `cad/sculpt`, `bench/clay` | `cad/test_sculpt` | PARTLY | 11 | A |

## Worn parts, resizing, reports

| Tool | What it does | Our call | Proven, test | State | Photos | Who |
|---|---|---|---|---|---|---|
| Chain builder | links along a length | `cad/chains.build:583` | `cad/test_chains` | HAVE | - | C |
| Bail [gvBail] | bail with jump ring | `findings`, `cad/pendant_hang`, `bench/bail` | `cad/test_pendant_hang` | HAVE | pendant 3 | C |
| Resizing with everything following (parametric history) | new size, stones and heads follow | rebuild from parameters; `shank.resize_shank:1161` for a mesh | `test_shank` | PARTLY: a mesh resize does not re-lay pavé or channel stones | - | A |
| Metal weights | grams per karat | `export.metal_report:350` | `test_export` | HAVE | every order | - |
| Gem report / tech report | counts, sizes, carats | `export.stone_table:487`, `export.spec_sheet:912` | `test_export` | HAVE | every order | - |
| Gem map (numbered plan of stone sizes) | which stone goes where | `bench/stone_plan.plan:282` (rows, no drawing) | `test_stone_tools` | PARTLY: no picture | - | B |
| Rendering (V-Ray) | pictures | `render` | `test_render*` | HAVE | - | - |

## Who does what (B's build order, most asked first)

1. **Prongs placed freely on a stone's outline**, shared between stones (7 prong pieces).
2. **Channel walls along any path** (N1, N3; also eternity).
3. **Gallery under a bezel** (bezel is the commonest holder, 11).
4. **New cuts** hexagon, kite, trapezoid, half-moon, briolette: gem, seat, head (0 photos; on the founder's list). Hexagon, kite, trapezoid, half-moon built; briolette not.
5. **Fancy-cut pavé** and **shared-prong eternity** (0 and 1).
6. **Invisible setting**, last (0). Not built, see its row. Scallop cutter not built either (0 photos).

Trillion needs nothing: gem, seat, claw (3 and 6) and bezel heads pass the holding check today.
A: free rail / profile, signet shapes, resize that re-lays stones. C: half-drilled pearl cup. Pave sessions: asked
border distance, a cutter along a picked row.
