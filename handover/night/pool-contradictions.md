# Rows that gave different numbers for one thing (pool subjects b, 1 January 2027)

## The four wrong answers of the two counts, and their cause

| id | asked | what was wrong | cause |
|---|---|---|---|
| H16 | bezel height on a rose cut | `bezel_height` (half the crown or more; a rose cut is all crown) against `bezel_cabochon` (a third of the stone) | two old rows written for other cuts; my `rose_cut_seat` gave no figure |
| H34 | weight of a 6 mm Cuban, 22 in, 14k | about 95-120 g against the trade's 55-75 | a factor fitted to fine cable used on wide curb: a number without its condition |
| N11 | gap in pave of 1.3 mm | `pave_field_count_and_layout` 0.05 against `mixed_size_pave_layout` 0.1-0.15 | new row against old row |
| N37 | cufflink post | `cufflink_swivel_bar_size` 12-18 mm against `cufflink_size` 6-10 (cuff + 2) | new row against old row |

Common cause: a row was added with a figure for something another row already gives, and nobody compared them; or the
figure left out the cut, style or process it holds for.

## Pairs found in this hunt

`tools/test_knowledge_one_number.py` sweeps every decision row for the first nine; it was red on all nine (c363e3c), and on two added for the claw and the skill line.

| pair or row | figures | holds, why | state |
|---|---|---|---|
| `band_widths_man_and_woman` / `wide_band_size` | quarter size from 4 mm / from 6 | `wide_band_size`, the older row | mended |
| `make_a_sculpt_castable` / `hollow_or_solid` | drain hole 1.0 / 2.0 | 2.0, as `final_check.DRAIN_HOLE_MM` | mended |
| `burnout_incomplete_or_too_hot` / `palladium_white_gold_investment` | gypsum breaks down near 815 C / 1200 C | both: 815 with carbon left in the mould, 1200 under the metal | mended: each says which |
| `box_clasp_sheet` | 0.4 mm called 24 gauge, which is 0.51 | the mm; the gauge is the source's | mended: says so |
| `tree_layout`, `flask_type_and_size` / `cast_tree_button` | wax to flask wall 6 / 7 mm | 6, platinum 7 | mended |
| `invest_stone_in_place` / `cast_stones_in_place` | no burnout limit / 630 C | 630 C at most | mended |
| `children_ring_and_earring_sizes` / `child_pendant_weight_and_cord` | child chains, no age / none under three | none under three | mended |
| `glued_settings` / `ear_pearl_drop` | glue play 0.05-0.1 / 0.03 | 0.03 on a pearl peg | mended |
| `signet_relief_depth_levels` / `signet_engraving_depth` | keep 1.5 under / 0.9 under | 0.9; 1.5 under a seal | mended |
| `recessed_letter_least_depth` / `inside_inscription_size` | hand or laser 0.15-0.25 deep / 0.2-0.3 | the older row | mended, no test |
| `spinner_ring_build` / `moving_clearance` | gap 0.15 / 0.3 least | both: 0.15 is assembled, 0.3 cast in place | mended: says "assembled" |
| `ear_hoop_tube` / `hollow_or_solid` | wall 0.3 / 0.6-0.8 least | 0.3 is drawn tube, not cast | mended: says so |
| `seat_size_against_the_stone` / `claw_over_girdle_edge` | claw over the girdle 0.15 mm / 0.5 x claw | 0.5 (designer files) with no notch; 0.15 is Stuller's notched model | mended: each case named |
| `claw_over_girdle_edge` / `engine/seats.py` `prong_girdle_overlap` | 0.5 x claw / code places claws at 1/3 | one measure (reach over the girdle = seat depth): a third, never over half | mended on the lead's word; no code changed |
| `agent/skills/weight.md` / `wide_band_size` | half a size from 5-6 mm / quarter from 6 | equal grade: quarter from 6, half from 8, as advice | mended: the skill line points to the row |
| `wax_printed_minimums`, `printed_pattern_minimums`, `casting_and_finishing`, `platinum_casting` | claw 0.45 / 0.5 / 0.55-0.70 / 0.7-0.8 | all: bureau pattern, our print, by karat, platinum | left: condition stated |
| `resin.cupping.drain` (csv) / `hollow_or_solid` | drain 2.5 / 2.0 | both: resin cup while printing, hole for investment | left |

## What was not swept

The number tests read `knowledge/decisions` only; the csv, md and skill files were searched by hand for drain holes,
size-up, flask wall, gypsum, claw overlap and wire gauge, not for every quantity. Pairs that differ in words only
("touching" against "0.1") are found by reading, not by the test: walls, gaps, claws, beads, prongs, bezels and weights
were read once, by me, one grader.

Second pass (chain, extender and anklet lengths, hinge pins, flask temperatures, decision rows only): the figures differ
by piece or alloy and each row says which. Nothing mended.
