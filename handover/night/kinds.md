# Kinds of piece: does each work from order to finished files?

Probed by script on 31 December 2026 (branch claude/night-kinds, from 8c2689dc): every family of `bench.vocabulary.kinds()` against every
list kept by hand. `y` = listed; `NO` = falls through; `REFUSED` = the command or the app order refuses it.

## Table before the work

| family (kinds) | order kind | reading.ORDER_FAMILIES | brief.NEEDED | brief_map rows | know.ASKED_KIND | finished words | start.ASSUMED_MM | handed_over.order_of | jeweller --kind | RENDER_KIND | render VIEWS/ALT/UNDER/HERO/CHECK/TURNTABLE | older CAD path | size held at sign-off |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ring (25) | ring | y | y | 11 | y | y | y | y | y | ring | all | y | band |
| bracelet (10) | bracelet | y | y | 6 | y | y | y | y | y | bracelet | all | y | length |
| anklet (1) | bracelet | y | **NO** | 1 | y | **NO** | y | y | y | bracelet | all | y (twin of bracelet.anklet) | length |
| necklace (3) | necklace | y | y | 1 | y | y | y | y | y | bracelet | all | y | length |
| pendant (8) | pendant | y | y | 3 | y | y | y | y | y | pendant | all | y | size |
| earring (11) | earrings | y | y | 5 | y | y | y | y | y | earring | all | y | length |
| brooch (1) | brooch | y | y | 1 | y | y | y | **REFUSED** (app has no brooch) | y | brooch | all | y (as pendant) | **none** |
| cufflinks (4) | cufflinks | y | y | 1 | y | y | **NO** | **REFUSED** | **REFUSED** | earring | all | named missing (BenchKind) | dress |
| tie_bar (1) | tie_bar | y | y | 1 | y | y | **NO** | **REFUSED** | **REFUSED** | pendant | all | named missing (BenchKind) | dress |
| head ornaments | - | **no such kind in the vocabulary** | | | | | | | | | | | |

`job.py`, `design_spec.py` and `variations.py` are the older path: they either build the family or say that it goes to the bench path.

## Findings

1. **Head ornaments do not exist**: no tiara, diadem, crown, comb, hairpin, tikka, passa or hilal in the vocabulary, so none can be ordered.
2. **Cufflinks and tie bars have a sign-off but no way in**: `jeweller --kind` refuses them, `handed_over.order_of` refuses them, and
   `bench.start` raises "unknown kind". `bench.start` also has no pair for cufflinks: the two faces would be welded into one solid.
3. **A brooch's ordered size is never measured**: silent pass at any size.
4. **`checklist.Order` takes any word as a kind** and then applies no size rule and no kind rule: a silent default.
5. Small: an anklet's brief does not say what it lacks, and past anklets are not found by the word.

## After the work

| asked for by name | held to the rules of | what is not checked (also on the spec sheet, where the row is a mapped piece) |
|---|---|---|
| brooch | brooch | size only when one is ordered |
| cufflinks, tie bar | their own | - |
| tiara, crown, comb, hairpin, tikka, passa, hilal | `head_ornament` | how it is held; museum size ranges are a remark, not a refusal; no sourced comb-tooth floor (the casting wall check only) |
| armlet | bracelet, rigid band | - |
| hand chain | bracelet | the finger ring, wrist-to-finger length |
| belt | bracelet | the buckle's hold on its strap and its pull |
| toe ring | ring | that it is open behind |
| bodice ornament | brooch, one pin | sewing loops |
| watch, box, two-finger ring | **not made yet**: refused by name, at the command line and at the order | |

Button, clothing clasp and belt buckle on its own are still outside the vocabulary.

No figure was found for passa or hilal sizes. An anklet's brief and finished words (finding 5) are unchanged.

## Known not to work

A sound **hair comb does not reach the hand-over** (tried: 100 x 48 x 1.5 mm with eight teeth). The lighter version's
cut (`engine/lighten.py`) leaves a mesh of needle triangles: of 224,922 faces 20,188 are under 0.03 mm high and over 3 mm
long, up to 100 mm. The castability check cuts every triangle to 0.3 mm edges, which would make about 967 million of them
(an even mesh of that area: about 132,000), and is killed for memory. The fault is the mesh the cut leaves, not the check
or the order path. Until it is mended, a comb order ends without files. Tiara, crown, hairpin, passa and hilal have no planted
piece that was run to the hand-over either; a large one may meet the same limit.

## What the web side needs (nothing under web/ was changed)

`web/lib/types.ts` PIECE_TYPES offers none of: brooch, cufflinks, tie_bar, tiara, crown, comb, hairpin, tikka, passa, hilal, armlet,
hand_chain, belt, toe_ring, bodice_ornament. Today they are ordered only through the jeweller agent (`pieces.AGENT_ONLY`). To offer
one: add it to PIECE_TYPES with a size hint (a length for all but toe ring, which takes a ring size; the bodice ornament may take none),
and move it from `AGENT_ONLY` to `PIECES`. For watch, box and two-finger ring, show "not made yet".

## For the founder's list

Watch parts (needs the bought movement or lug width), box and objects, two-finger ring (needs a check of two finger holes).
