# Pool count 4: an independent reader

**Measured commit:** `ed605f8aeec74286dc1752f1827536ff0f576f1a`. **Questions:** 300, written and committed (`fe0a0894`) before the pool was opened. The pool was not changed.

## Result

Missing plus hidden is **11.3 % of all 300 questions** (95 % interval 8.2 to 15.4). The limit is 2 to 3 %, so **the pool does not pass**.

| Level | n | FIT | WEAK | HIDDEN | MISSING | WRONG | Missing + hidden |
|---|---|---|---|---|---|---|---|
| Critical | 135 | 119: 88.1 % (81.6-92.6) | 11: 8.1 % (4.6-14.0) | 4: 3.0 % (1.2-7.4) | 0: 0.0 % (0.0-2.8) | 1: 0.7 % (0.1-4.1) | **4: 3.0 % (1.2-7.4)** |
| Useful | 129 | 93: 72.1 % (63.8-79.1) | 25: 19.4 % (13.5-27.0) | 9: 7.0 % (3.7-12.7) | 2: 1.6 % (0.4-5.5) | 0: 0.0 % (0.0-2.9) | **11: 8.5 % (4.8-14.6)** |
| Rare | 36 | 11: 30.6 % (18.0-46.9) | 6: 16.7 % (7.9-31.9) | 4: 11.1 % (4.4-25.3) | 15: 41.7 % (27.1-57.8) | 0: 0.0 % (0.0-9.6) | **19: 52.8 % (37.0-68.0)** |
| All | 300 | 223: 74.3 % (69.1-78.9) | 42: 14.0 % (10.5-18.4) | 17: 5.7 % (3.6-8.9) | 17: 5.7 % (3.6-8.9) | 1: 0.3 % (0.1-1.9) | **34: 11.3 % (8.2-15.4)** |

- **Critical:** nothing is missing. The 4 gaps are all hidden. The point figure sits on the 3 % edge and the interval reaches 7.4 %, so this is not proof of passing. With WEAK and WRONG added, 16 of 135 (11.9 %) critical questions get no sound full answer.
- **Critical and useful together:** 15 of 264 (5.7 %) missing or hidden.
- **Hidden is half of the gap** (17 of 34). Those need the search or the reading page fixed, not new knowledge.
- **The reading page matters.** 21 of the 223 FIT answers reach the agent only through the page. By search alone FIT is 202 of 300 (67.3 %, 61.8-72.4).

## Ten worst holes

1. **Q208, WRONG, critical:** 18k yellow pouring temperature. See below.
2. **Q013, hidden, critical:** must a tall, wide cocktail ring be hollowed, and what wall? `hollow_or_solid` and `head_hollowing` are not shown.
3. **Q088, hidden, critical:** where a loop goes on a thin, lacy pendant so it does not tear off. Shown rows give loop sizes and balance; `tr_telkari_bail` (outer frame, never the fill) is not shown.
4. **Q102, hidden, critical:** drops along a necklace tangling. `pend_drop_parts`, `ear_drop_space` and `gulf_drops_and_fringe` are not shown.
5. **Q232, hidden, critical:** lettering inside a band. `inside_inscription_size` (0.2 to 0.3 deep) is not shown, while the shown general relief row says 0.4 to 0.5 deep. The agent can take the wrong one.
6. **Q277, hidden, useful:** what to fix on an AI image-to-3D model before casting. `file_checks_before_sending` and `ai_picture_impossible_details` are not shown.
7. **Q273, hidden, useful:** copying a famous brand's design. `character_charm_copyright` is not shown, so there is a legal risk.
8. **Q289, hidden, useful:** how long the job takes. `delivery_time_custom` is not shown.
9. **Q286, missing, useful:** how finger size changes with heat, pregnancy and time of day, and when to measure.
10. **Q300, missing, rare:** who is responsible if a stone breaks in setting, and how to write it down.

## WRONG, with sources

**Q208, row `cast_pour_and_flask`:** "18ky pour 930-1000 C (thin under 0.5 mm 970-1000)".

- That range is one maker's alloy: [Legor C182N1](https://www.shapeways.com/wp-content/uploads/2020/12/Material-Data-Sheet-Yellow-18k.pdf), with 8 % zinc, liquidus 870 °C.
- [Cooksongold 18ct HCB yellow](https://www.cooksongold.com/downloads/files/bullion/18ctHCB_properties_sheet.pdf) melts at 905 to 960 °C and is poured at 1000 to 1100 °C. The row's lower end is below the point where this alloy is fully liquid.
- [Cooksongold 18ct KK yellow](https://www.cooksongold.com/downloads/files/bullion/18ctKK_properties_sheet.pdf) is poured at 970 to 1055 °C.
- The pool's own `metals_casting` files hold all three figures. The row does end "The alloy's sheet wins", but its number is stated for 18k yellow in general.

One WRONG is a floor, not a full audit: only doubtful facts were checked on the web. Checked and not counted: the Castable Wax 40 final hold of 732 °C (agrees; sources differ on the 300 °C hold), UAE fineness grades (agree), Turkish coin weights (agree), Turkish ring size "circumference less 40" (no independent Turkish source found), toggle bar length (sources disagree).

## Weak groups

| Group | n | FIT | WEAK | HIDDEN | MISSING | WRONG |
|---|---|---|---|---|---|---|
| quoting | 14 | 5 (36 %) | 4 | 2 | 3 | 0 |
| brooches | 6 | 3 (50 %) | 2 | 0 | 1 | 0 |
| head | 6 | 3 (50 %) | 0 | 2 | 1 | 0 |
| chains | 22 | 14 (64 %) | 5 | 2 | 1 | 0 |
| hollow | 11 | 7 (64 %) | 2 | 0 | 2 | 0 |
| finishing | 17 | 11 (65 %) | 4 | 1 | 1 | 0 |
| casting | 24 | 17 (71 %) | 6 | 0 | 0 | 1 |
| photo | 14 | 10 (71 %) | 2 | 2 | 0 | 0 |
| rings | 42 | 31 (74 %) | 6 | 3 | 2 | 0 |
| closures | 12 | 9 (75 %) | 1 | 1 | 1 | 0 |
| jobsheet | 8 | 6 (75 %) | 1 | 0 | 1 | 0 |
| sculpture | 9 | 7 (78 %) | 0 | 1 | 1 | 0 |
| bracelets | 20 | 16 (80 %) | 3 | 1 | 0 | 0 |
| regional | 13 | 11 (85 %) | 1 | 1 | 0 | 0 |
| earrings | 28 | 24 (86 %) | 2 | 0 | 2 | 0 |
| setting | 28 | 25 (89 %) | 3 | 0 | 0 | 0 |
| pendants | 20 | 18 (90 %) | 0 | 1 | 1 | 0 |
| cufflinks | 6 | 6 (100 %) | 0 | 0 | 0 | 0 |

Quoting (prices, deposits, warranty, insurance) is far the weakest. Rare brooch, head ornament and special constructions make up most of MISSING.

## Question numbers

- HIDDEN: critical Q013, Q088, Q102, Q232; useful Q019, Q150, Q186, Q254, Q263, Q273, Q277, Q288, Q289; rare Q041, Q108, Q128, Q141.
- MISSING: critical none; useful Q195, Q286; rare Q034, Q035, Q063, Q069, Q089, Q112, Q142, Q149, Q188, Q200, Q239, Q264, Q290, Q292, Q300.
- WRONG: critical Q208; useful none; rare none.
- WEAK, critical only: Q001, Q024, Q092, Q100, Q115, Q125, Q171, Q203, Q210, Q211, Q285.

Per question: `pool-count-4_verdicts.tsv` (verdict, answering rows, note).

## How it was judged, and its limits

- Each question was asked the way the agent asks, with `tools/pool_count/independent/run3.py`. The piece kind of each question (`pool-count-4_assign.json`) was chosen by me.
- **FIT:** an answering row reached the agent (search hit, "not sure" guess or reading page) and gives the number needed. **WEAK:** touches it, lacks the number or part. **HIDDEN:** the answer is in the pool but none of it was shown. **MISSING:** no line answers the specific thing. **WRONG:** a web source contradicts it.
- One judge, no second reader. The intervals cover sampling only, not judging error or my choice of questions.
- WEAK questions were not all searched for a better row elsewhere in the pool, so HIDDEN may be higher and WEAK lower.
- FIT means the answer is there, not that it is well sourced: for 119 of the 223 FIT questions the best answering row is grade C (own judgement or a weak source).
- The machine's own strength label was: strong 142, weak 51, none 107. It is not the verdict.
- The search is not fully repeatable: with Python's random hash seed, two runs differed on Q238 and Q249 (search alone gave 201 or 202 FIT). With `PYTHONHASHSEED=0` two runs were identical. No verdict changed.
- The earlier counts' questions and verdicts were not read.

## Reproduce

On a checkout of the measured commit (`POOL`), with `pool-count-4_assign.json` copied to `RUN/assign.json`:

    PYTHONHASHSEED=0 python tools/pool_count/independent/run3.py POOL RUN
    python handover/night/pool-count-4_check.py RUN

The check script recomputes the table and fails if a FIT or WEAK row was not shown to the agent, or a HIDDEN one was.
