# Master library: every part a photo can ask for, and what we have (step C of MASTER_BENCH.md)

2026-12-23. **Proven at** is what a test or a guard in the code shows today, not a new sweep; "no range" means no test
varies the size. **Seen**: the agent is pointed to it by `agent/brief_map.yaml`, `agent/METHOD.md` or a skill ("no" =
hidden). **General**: can be asked for a new piece without copying code. **Owner**: another session holds the file.
Paths are under `engine/`.

## Stone holders

| Part | We have | Proven at | Seen | General | Gap | Owner |
|---|---|---|---|---|---|---|
| Claw head (basket, crown, compass, V tips, double claw) | `cad/heads.claw_head`; `seats.prong_head` | cuts of `heads`; seats: rounds 3-8 | yes (file only, no page per call) | yes | call page (CAD audit) | heads |
| Bezel, tube, flush collet | `cad/heads.bezel_head`; `seats.collet_setting`, `stone_rim` | rounds 2-6 | yes | yes | flush/gypsy, illusion | heads, seats |
| Halo, hidden halo, double | `cad/heads.halo_head`, `seats.halo_head` | centre 4-7, rows 1-2 | yes | yes | — | heads, seats |
| Cluster, flower cluster | `cad/heads.cluster_head`, `cad/clusters`, `bench/cluster.fit_flower` | centre 2-4, petals 1.5-3 | yes | 1+6 fit only | — | heads |
| Shared-prong row, bar row | `cad/row_head`, `seats.bar_head` | 5-6 stones | **no** | yes | page | heads |
| Channel | `seats.channel_head` (flat, cylinder) | no range | yes (as `cad/rows`, which has no walls) | partly | walls on any path, on the CAD path | seats |
| Pavé: field, band, sculpted skin | `bench/pave`, `cad/heads.pave_field`/`pave_band`, `seats.pave_field`, `surface_pave` | melee 0.8-2 | yes | yes (rounds) | fancy-cut pavé | pave |
| Invisible / mystery | none | — | — | — | **missing** | seats |
| Tension | `seats.tension_head` | no range | no | with `shank` only | page | seats |
| Trillion, kite, briolette, half-moon, trapezoid, hexagon | trillion stone and head only | — | — | — | **missing** seats | seats |
| Pearl on peg | `bench/pearls.drilled_pearl` | guards: peg by karat, 0.8 wall | yes | yes | half-drilled cup | — |
| Cabochon | `seats.cabochon_seat` | no range | no | yes | bezel page | seats |

## Under the head, and shanks

| Part | We have | Proven at | Seen | General | Gap | Owner |
|---|---|---|---|---|---|---|
| Gallery rail, open basket, windows | `claw_head(rails=, gallery_rail=)`, `seats.open_gallery` | 1-2 rails | partly | yes | — | heads, seats |
| Looped, arcaded, scroll, trellis gallery | `bench/rods` by hand | — | — | no | **missing** | — |
| Plain, tapered, D, knife, euro, comfort band | `cad/shanks.build` | US 5-12, T >= 1.0 | yes | yes | — | shanks |
| Split, bypass, crossover, spiral, multirow, twist, eye, cuff | `cad/shanks.build`, `shank_crossover`, `shank_loop`, `shank_star` | guards per family | yes (loop, star: **no**) | loop/star: one design each | — | shanks |
| Cathedral shoulders | `cad/shank_types.add_arches` | no range | **no** | planner only | page | shanks |
| Twisted, rope, stack, two-finger | `cad/shank_types_bands` | strands 2-3 | **no** | planner only | open to the agent | shanks |
| Wire bundle, woven, braid | `bench/strands` on a ring chart; `bracelets/bangle_surfaces` braid | rope >= 0.45 over all | braid **no** | partly | braided shank | — |
| Lattice / caged shank with sizing plate | none | — | — | — | **missing** | — |
| Signet top | `seats.signet_table`, `shank_types_bands` signet | no range | yes | partly | hexagon, shaped shoulders | seats, shanks |
| Studded band (pyramids) | `bench/studded.StuddedBand` | wall guard | yes | yes | — | — |
| Coiled, serpent | `bench/coil`, `bench/scales` | no range | yes | partly | — | — |

## Openwork, wire work, grain

| Part | We have | Proven at | Seen | General | Gap | Owner |
|---|---|---|---|---|---|---|
| Filigree field in rails, lattice pattern | `bench/patterns.Panel` + `lattice` | frame >= 0.55, fill >= 0.25, hole >= 0.4; flat, dome, ring | yes | yes, needs chart mm | no cupped petal; not from photo pixels | — |
| Filigree field, scroll / star fill | `cad/ornaments.filigree_panel`, `graded_fill` | flat only | **no** | flat only | on a dome or petal; star lattice | ornaments |
| Scrolls, vines, free wire | `bench/wires.solid`, `bench/rods.solid`, `ornaments.scroll` | wires >= 0.5 by rule | yes | you trace every line | scroll parts: with the leaves session | scrolls |
| Pierced sheet, honeycomb | `bench/pierced`, `bench/flat_plate`, `bench/prism` | web >= 0.2 (guard), plate >= 0.5 | yes | yes | traced openings on a dome | — |
| Star, quatrefoil, sunburst, flower of life | `bench/straps.star`, `cad/relief.FlowerOfLife`, `cad/rosette` | one designer ring (rosette) | rosette **no** | rosette fixed at its size | rosette by size and petals | — |
| Granulation: dots, triangle | `bench/strands.granules`, `ornaments.granule_pyramid` | Ø >= 0.4 | yes | you give every place | **no packed field or dome** | — |
| Rope, twisted, wheat | `strands.Twisted`, `ornaments.rope`/`twisted`/`wheat` | strands 2-3; rope seen lumpy at 100 % (designer_vs_ours) | yes | yes | along a 3D edge of a solid | ornaments |
| Milgrain | `strands.Beaded`, `ornaments.milgrain`, `surface_detail.milgrain_beads` | Ø >= 0.4 (0.5 default) | yes | chart or one path | one call along an edge | — |

## Form ornament

| Part | We have | Proven at | Seen | General | Gap | Owner |
|---|---|---|---|---|---|---|
| Plain petal, leaf, flower | `cad/sculpt`, `ornaments.leaf`/`petal`/`flower`, `bench/wrapped_leaf` | leaf 1.2 half width | yes (ornaments ones **no**) | wrapped_leaf, ornaments yes | — | ornaments |
| Paved petal with polished rim | `bench/trays.Tray` | field >= 0.5 | yes | yes, 2 sides traced | — | — |
| Rope-wire petal, wire-outlined leaf with grain fill, petal ring | by hand (`pieces/sunflower`) | one piece | — | **no** | **missing** | — |
| Layered / chased leaves, acanthus | `bench/petal_field`, `bench/trays` | one piece each | partly | heightmap only | being built | scrolls and leaves |
| Heads, animals, faces | `bench/heads`, `bench/forms`, `bench/figure`, `bench/face`, `bench/clay` | 5 species | yes | one piece each | being built | sculpting |
| Butterfly | `ornaments.butterfly` | one design | **no** | wings fixed | — | ornaments |
| Feathers, scales | `bench/feathering`, `bench/scales` | no range | yes | yes | — | — |
| Raised / sunk letters, names, monograms | `bench/relief`, `lettering.name_plate`, `lettered_band` | stroke guards | relief yes; `lettering` **no** | yes | point the agent to `lettering` | — |

## Surfaces and colour

| Part | We have | Proven at | Seen | General | Gap | Owner |
|---|---|---|---|---|---|---|
| Hammered, florentine, bark, diamond cut, fur, fluting | `texture.py`, `cad/relief`, `ornaments.textured_mesh`, `surface_detail` | old job path | texture.py **no** | needs a mesh region | one call: region of a band or plate → texture | — |
| Hand engraving lines | `bench/chase`, `ornaments.engrave`, `bench/relief` | cut 0.25-0.5 (V under 60 deg) | yes | yes | scroll engraving from a pattern | — |
| Enamel / inlay cells | `bench/photo_cells`, `feathering.chase`, `parts.bar_link` | per piece | yes | cells on clay | rimmed cell field on a plate or band, exact | inlays |
| Two-tone, plating, stone colour | `Piece.plated`, `Stone(material=)`, `bench/finish` | — | yes | yes | — | — |

## Worn parts (all owned by the worn-pieces session unless noted)

| Part | We have | Seen | Gap |
|---|---|---|---|
| Bails: ring, V, hidden, loop, tube | `findings`, `cad/pendant_hang`, `bench/bail` (check) | yes | paved and leaf bails |
| Jump rings, eyes, links, figure eight | `findings.jump_ring`, `joints/rings`, `bench/links` | yes (rings: **no**) | fancy links (Byzantine, mariner, Gucci-like) |
| Chains: cable, paperclip, curb, figaro, belcher, box, rope, snake, ball | `cad/chains` | yes | — |
| Line, tennis, station bracelets | `cad/bracelets`, `joints/tennis` | planner and line yes; chain, station **no** | — |
| Bangle, cuff, hinged | `cad/bracelets/bangle`, `joints/bangle` | yes | oval cuffs: partly |
| Clasps: box, fold, lobster (bought), toggle | `joints/box_clasp`, `joints/fold_clasp` | fold **no** | **toggle, hook, S, magnetic missing** |
| Hinges, pin | `joints/hinge` | yes | — |
| Earring post, hook, lever back, omega, hoop closure | `findings`, `cad/earring_post`, `joints/earwire`, `cad/earring_hoop` | earwire **no** | clip-on missing |
| Brooch pin and catch | `bench/pin_catch` (and it checks) | yes | — |
| Locket, charm, cufflink, hair piece, tie bar, anklet | locket shell only in `cad/pendant_forms` | **no** | **opening locket, cufflink back, tie bar missing** (not owned) |

## Forgotten kinds, checked against what jewelry CAD offers

Gemvision's public pages name no full builder list (only rings, heads, bezels, halos, pavé, profiles, signet / award
rings, cutters, custom prong guides, gem maps). Nothing was copied. Against that and the trade's part names, the kinds
we had not listed anywhere are: **under-bezel / gallery under a bezel, custom prong placement on a stone's outline,
award ring, cufflink, tie bar, toggle clasp, slide pendant, ring guard / enhancer, stopper beads and charm beads**.

## The ten most needed from this session (`engine/bench/part_library/`)

Order by two records: the parts counted in the 30 recorded readings of real photos
(`analysis/bench_complex/readings.json`: pavé 14, pavé fields 11, figurative relief 11, hand engraving 8, figurative
head 6, openwork / lattice / open gallery 10 together) and what the designer files have that we do not
(`analysis/designer_vs_ours`: 0.25 mm filigree, granulation, rope petals, lattice shank, looped gallery). Pavé,
figurative forms, scrolls, stone holders and worn parts belong to other sessions.

1. **Filigree field in rails** on flat, domed or cupped petals, from an outline traced on the photo. 8x the surface gap.
2. **Granule field and granulated dome**: packed by the part, not placed by hand.
3. **Rope-wire petal / leaf and petal ring**: today only inside one piece.
4. **Openwork (lattice) shank** with two rails and a solid sizing plate.
5. **Pierced sheet on a dome** with traced openings.
6. **Looped / arcaded gallery** under a head.
7. **Milgrain and rope border** along any edge, one call.
8. **Texture and engraving** on a region of a band or plate.
9. **Exact rimmed cell field** (enamel, inlay), with the inlay owner's agreement.
10. **Rosette / star centre by size and petal count**.
