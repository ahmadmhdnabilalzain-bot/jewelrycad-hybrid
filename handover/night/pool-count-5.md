# Pool count 5: an independent reader

**Measured commit:** `5015ccaf`. **Questions:** 300, written and pushed (`fb10032`, sha256 `499eef39…d7c9d5`) before the pool or any earlier count was opened. **Verdicts:** committed (`9f3427e`) before the earlier questions were compared. The pool was not changed.

## Result

Missing plus hidden is **6.7 % of all 300 questions** (95 % interval 4.4 to 10.1). The limit is 2 to 3 %, so **the pool does not pass**.

| Level | n | FIT | WEAK | HIDDEN | MISSING | WRONG | Missing + hidden |
|---|---|---|---|---|---|---|---|
| Critical | 135 | 111: 82.2 % (74.9-87.8) | 18: 13.3 % (8.6-20.1) | 3: 2.2 % (0.8-6.3) | 3: 2.2 % (0.8-6.3) | 0: 0.0 % (0.0-2.8) | **6: 4.4 % (2.1-9.4)** |
| Useful | 129 | 92: 71.3 % (63.0-78.4) | 30: 23.3 % (16.8-31.3) | 4: 3.1 % (1.2-7.7) | 3: 2.3 % (0.8-6.6) | 0: 0.0 % (0.0-2.9) | **7: 5.4 % (2.7-10.8)** |
| Rare | 36 | 16: 44.4 % (29.5-60.4) | 13: 36.1 % (22.5-52.4) | 1: 2.8 % (0.5-14.2) | 6: 16.7 % (7.9-31.9) | 0: 0.0 % (0.0-9.6) | **7: 19.4 % (9.8-35.0)** |
| All | 300 | 219: 73.0 % (67.7-77.7) | 61: 20.3 % (16.2-25.2) | 8: 2.7 % (1.4-5.2) | 12: 4.0 % (2.3-6.9) | 0: 0.0 % (0.0-1.3) | **20: 6.7 % (4.4-10.1)** |

- **Critical:** 6 of 135 are missing or hidden. With WEAK added, 24 of 135 (17.8 %) get no full answer.
- **The page carries much of it.** 50 of the 219 FIT answers reach the agent only through the reading page. By search alone FIT is 169 of 300 (56.3 %, 50.7-61.8).

## How many were asked before: this changes the reading

**257 of 300** questions were asked nearly the same by an earlier set (counts 3 and 4, the 40 and 60 new ones, the first 100, the second 87, the two independent sets with their rewordings, and the pool-a and pool-c lists). The pool was mended against those.

| Group | n | FIT | WEAK | HIDDEN | MISSING | Missing + hidden |
|---|---|---|---|---|---|---|
| Asked before | 257 | 206 (80.2 %) | 48 | 2 | 1 | **1.2 % (0.4-3.4)** |
| Not asked before | 43 | 13 (30.2 %) | 13 | 6 | 11 | **39.5 % (26.4-54.4)** |

So the total of 6.7 % flatters the pool. On a question nobody had asked, the agent gets a full answer less than one time in three. This split is small (43) and not random (11 of the 43 are rare against 25 of the 257, and only 7 are critical), but the gap is far beyond that.

Not asked before: Q003, Q004, Q017, Q020, Q022, Q031, Q032, Q033, Q037, Q074, Q077, Q084, Q097, Q102, Q141, Q157, Q173, Q174, Q184, Q195, Q198, Q202, Q208, Q210, Q211, Q212, Q213, Q214, Q224, Q225, Q232, Q233, Q234, Q240, Q244, Q253, Q267, Q271, Q276, Q286, Q288, Q295, Q300. "Nearly the same" is one reader's call: candidates came from word similarity (three per question), and some of the unmatched topics were also searched by pattern.

## Against count 4

Count 4 had 11.3 % (ed605f8a). The two figures are **not** a clean before and after: other questions, another judge, and this set reached far more answers through the page alone (50 against 21). Count 4's one WRONG (pouring temperature for 18k yellow) is mended: `cast_pour_and_flask` now says pour by the alloy's liquidus and gives three alloys.

## Ten worst holes

1. **Q267, hidden, critical:** washing and curing printed resin before investment. Only brand lines in `resin_printing.csv`, not shown.
2. **Q005, hidden, critical:** stone diameter from a photo when only the ring size is known. `photo_scale_and_stone_shape` is not shown.
3. **Q002, hidden, critical:** how to decide the side the photo does not show. `unseen_side_choice` is not shown; the agent gets only the shank thickness and "say what you assumed".
4. **Q004, missing, critical:** real set stones against cast grain or diamond-cut texture.
5. **Q022, missing, critical:** what a heavy version of a ring measures. The pool says only how to lighten.
6. **Q003, missing, critical:** cast in one part or assembled, read from a photo.
7. **Q295, hidden, useful:** carats to grams. "1 ct = 0.2 g" is only in `analysis/EXPORT_FORMAT.md`, which the search does not show.
8. **Q037, hidden, useful:** band widths for a man against a woman.
9. **Q184, hidden, useful:** mounting turquoise, coral or amber beads.
10. **Q233, missing, useful:** pieces and usual weights of an Egyptian wedding set. The same market lacks pharaonic motifs (Q234, missing).

## WRONG, with sources

**None found.** This is a floor, not an audit: only a few doubtful facts were checked.

| Fact in the pool | Check | Outcome |
|---|---|---|
| Shrink scale for printed resin (two rows give 1.01 and 1.5 to 2 %) | [Formlabs forum, contraction](https://forum.formlabs.com/t/castable-resin-contraction/10738), [Formlabs forum, shrinkage](https://forum.formlabs.com/t/casting-shrinking-printing-shrinkage/9452) give about 2 to 3 % | No maker's figure for gold; Q259 marked WEAK |
| Platinum needs phosphate investment | [Ganoksin, platinum investments](https://ganoksin.com/article/platinum-casting-investments) | The decided rows do not say it for platinum; Q273 WEAK |
| 18k palladium white casting | [Cooksongold sheet](https://www.cooksongold.com/downloads/files/bullion/18ctNF_properties_sheet.pdf) | Agrees |
| Wait before quenching | [Ganoksin forum](https://orchid.ganoksin.com/t/quenching-white-gold-casting/24437) and others in the search | Agrees in range |
| Rhodium thickness and wear | [Brilliant Earth](https://www.brilliantearth.com/news/rhodium-plating/) and other jeweller pages | Agrees within a wide spread |
| Kuwaiti solder fineness (840 for 22k) | Web search | Not confirmed and not contradicted |

## Weak groups

| Group | n | FIT | WEAK | HIDDEN | MISSING | WRONG |
|---|---|---|---|---|---|---|
| Enamel | 12 | 4 (33 %) | 6 | 1 | 1 | 0 |
| Weight and quoting | 12 | 5 (42 %) | 6 | 1 | 0 | 0 |
| Turkish, Gulf, Egyptian and Islamic | 18 | 8 (44 %) | 7 | 0 | 3 | 0 |
| Reading the photo and AI pictures | 18 | 10 (56 %) | 3 | 2 | 3 | 0 |
| Signets and lettering | 14 | 10 (71 %) | 4 | 0 | 0 | 0 |
| Chains and necklaces | 18 | 13 (72 %) | 5 | 0 | 0 | 0 |
| Brooches, head ornaments, cufflinks | 18 | 13 (72 %) | 4 | 0 | 1 | 0 |
| Wax, printing and casting | 20 | 15 (75 %) | 4 | 1 | 0 | 0 |
| Rings | 30 | 23 (77 %) | 5 | 1 | 1 | 0 |
| Splitting, files and model checks | 14 | 11 (79 %) | 3 | 0 | 0 | 0 |
| Bracelets and bangles | 20 | 16 (80 %) | 4 | 0 | 0 | 0 |
| Stones and settings | 26 | 21 (81 %) | 4 | 1 | 0 | 0 |
| Pave and openwork | 17 | 14 (82 %) | 2 | 1 | 0 | 0 |
| Sculpted animals and heads | 12 | 10 (83 %) | 2 | 0 | 0 | 0 |
| Pendants and lockets | 19 | 16 (84 %) | 2 | 0 | 1 | 0 |
| Earrings | 22 | 20 (91 %) | 0 | 0 | 2 | 0 |
| Finishing | 10 | 10 (100 %) | 0 | 0 | 0 | 0 |

## Question numbers

- HIDDEN: critical Q002, Q005, Q267; useful Q037, Q184, Q208, Q295; rare Q202.
- MISSING: critical Q003, Q004, Q022; useful Q233, Q234, Q240; rare Q017, Q083, Q084, Q102, Q157, Q214.
- WRONG: none.
- WEAK, critical only: Q001, Q006, Q055, Q060, Q124, Q126, Q145, Q168, Q204, Q207, Q218, Q227, Q241, Q252, Q259, Q289, Q290, Q291.

Per question: `pool-count-5_verdicts.tsv` (verdict letter F, W, H, M or X for WRONG; answering rows; note).

## How it was judged, and its limits

- Each question was asked the way the agent asks, with `tools/pool_count/independent/run3.py`. The piece kind of each question (`pool-count-5_assign.json`) was chosen by me.
- **FIT:** an answering row reached the agent (search hit, "not sure" guess or reading page) and gives what is needed. **WEAK:** touches it, lacks the number or part. **HIDDEN:** the answer is in the pool but none of it was shown. **MISSING:** no line answers the specific thing. **WRONG:** a web source contradicts it. Lines the search lists only as "related" are not counted as shown.
- One judge, no second reader. The intervals cover sampling only, not judging error or my choice of questions.
- WEAK questions were not all searched for a better row elsewhere, so HIDDEN may be higher and WEAK lower.
- Best grade behind the 219 FIT answers: A 60, B 47, C (own judgement or weak source) 112.
- The machine's own strength label was: strong 166, weak 56, none 78. It is not the verdict.
- Retrieval was run twice with `PYTHONHASHSEED=0`, the second time on a clean checkout of `5015ccaf`; the two outputs are byte-identical.

## Reproduce

On a checkout of the measured commit (`POOL`), with `pool-count-5_assign.json` copied to `RUN/assign.json`:

    PYTHONHASHSEED=0 python tools/pool_count/independent/run3.py POOL RUN
    python handover/night/pool-count-5_check.py RUN

The check script recomputes the result table and the asked-before split (from the listed numbers) and fails if a FIT or WEAK row was not shown to the agent, or a HIDDEN one was.
