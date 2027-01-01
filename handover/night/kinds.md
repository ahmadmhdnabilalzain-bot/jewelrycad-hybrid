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
| tiara, crown, comb, hairpin, tikka, passa, hilal | `head_ornament` | how it is held; museum size ranges are a remark, not a refusal; a comb tooth under 1.0 mm (the free-wire floor, `wax_printed_minimums`, grade C) is a remark, not a refusal |
| armlet | bracelet, rigid band | - |
| hand chain | bracelet | the finger ring, wrist-to-finger length |
| belt | bracelet | the buckle's hold on its strap and its pull |
| toe ring | ring | that it is open behind |
| bodice ornament | brooch, one pin | sewing loops |
| watch, box, two-finger ring | **not made yet**: refused by name, at the command line and at the order | |

Button, clothing clasp and belt buckle on its own are still outside the vocabulary.

No figure was found for passa or hilal sizes. An anklet's brief and finished words (finding 5) are unchanged.

## Proven from order to hand-over (planted pieces, `engine/test_kinds_way_in*.py`)

| kind | good piece reaches the hand-over | planted fault is refused |
|---|---|---|
| cufflinks | yes (`test_kinds_way_in.py`) | 32 mm (same file) |
| tie bar | yes (`_b`) | 90 mm (`_g`) |
| tikka | yes (`_c`) | - |
| comb | yes (`_e`, 100 mm across) | tooth 0.15 mm (`_c`); delivered 1.2 mm wider than ordered (`_h`) |
| brooch | yes (`_d`) | no catch (`_f`) |

## The comb, and the shared check that was changed for it

A sound comb first ran out of memory: the lighter version's cut leaves needle triangles, and `engine/castability.py` cut
every triangle four ways to 0.3 mm edges, which grows with the square of the length on a needle. It now slices a flat
triangle across its long edge (`fine_triangles`), at all three places that cut, so this is a change to the sign-off of
**every** kind. Lighten's delivered mesh is untouched. Compared old against new on a brooch, N6 and rg154 (lightened):
the same 200,000 points read the same thickness through both (0.000000 mm apart), every verdict is the same, a planted
0.2 mm comb tooth is still found. The sampled minimum moves from seed to seed in both.

A tooth thinner than 1.0 mm as read from the photo is kept and said on the sheet. The builder makes no cast tooth under
1.0 mm; about 1.5 mm at the root to 1.0 mm near a rounded tip (our choice). By a bending sum such a tooth stays bent
under about 2 N at the tip, about 4 N with the 1.5 mm root; **no source says what push a tooth must bear**.

## Not covered

- No planted piece run to the hand-over for: tiara, crown, hairpin, passa, hilal, armlet, hand chain, belt, toe ring,
  bodice ornament.
- Hand chain and belt are held as bracelets: the finger ring, the wrist-to-finger length, and a buckle that declares no
  closure are not measured.
- Watch, box, two-finger ring: not made.

## What the web side needs (nothing under web/ was changed)

`web/lib/types.ts` PIECE_TYPES offers none of: brooch, cufflinks, tie_bar, tiara, crown, comb, hairpin, tikka, passa, hilal, armlet,
hand_chain, belt, toe_ring, bodice_ornament. Today they are ordered only through the jeweller agent (`pieces.AGENT_ONLY`). To offer
one: add it to PIECE_TYPES with a size hint (a length for all but toe ring, which takes a ring size; the bodice ornament may take none),
and move it from `AGENT_ONLY` to `PIECES`. For watch, box and two-finger ring, show "not made yet".

## For the founder's list

Watch parts (needs the bought movement or lug width), box and objects, two-finger ring (needs a check of two finger holes).
