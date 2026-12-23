# Knowledge exam, round 3: is the pool enough for senior work?

**Verdict: no.** The bar was 95 % of the marks. The pool holds 44 % of what 60 new cases ask, and a builder with only
the brief and the agent's own search tool gets 38 %.

| | Content: search and pages | Content: brief alone | Use: brief and `bench.searches` |
|---|---|---|---|
| Marks | **146/335, 44 %** | 47/335, 14 % | **23/60, 38 %** |
| Cases answered in full | 1 of 60 | 0 of 60 | 0 of 10 |
| Cases under half | 30 | 56 | 6 |
| Contradictions with no rule to choose | 6 subjects | not counted apart | 1 subject |
| Cases that would lead to a wrong piece | 0 | 1 | 0 |

| Bar | Content | Use |
|---|---|---|
| 95 % of the marks | not met | not met |
| No wrong answer | met with search, not met from the brief alone | met |
| No contradiction without a rule | not met | not met |
| No wrong piece | met with search, not met from the brief alone | met |

This replaces the partial result on 41 cases (53 %). The last 19 cases gave 29 of 114 (25 %).

Pool examined: `1703983a`, frozen. `knowledge/exam` was not read. Rows marked UNCONFIRMED counted as not known; no given
mark rests on one. The step that forces a search at each part's gate is not wired in this pool, so "use" is without it.

## (a) Content: is the answer in the pool?

| Topic | Search and pages | Brief alone |
|---|---|---|
| Views and hidden sides | 17/22, 77 % | 8/22, 36 % |
| Working, casting, metal | 21/33, 64 % | 4/33, 12 % |
| Period and regional style | 20/45, 44 % | 6/45, 13 % |
| Bands and rings | 14/34, 41 % | 4/34, 12 % |
| Hanging parts, findings, joints | 14/34, 41 % | 3/34, 9 % |
| Lettering | 9/22, 41 % | 2/22, 9 % |
| Stones and settings | 21/56, 38 % | 5/56, 9 % |
| Filigree, openwork, chain weave | 12/33, 36 % | 6/33, 18 % |
| Carving and figures | 18/56, 32 % | 9/56, 16 % |

Two people wrote the cases. The examiner's half gives 90 of 155 (58 %), the second writer's 56 of 180 (31 %). The second
writer did not know the pool, so the lower figure is probably nearer the truth.

## (b) Use: does the builder find it alone?

Ten readings, 60 marks, marked only by what reached the builder.

| | Marks |
|---|---|
| Reached the builder | 23 |
| In the pool, did not reach the builder | 10 |
| Not in the pool | 27 |

- **Better search alone cannot reach the bar.** If everything the pool holds had arrived, the score would be 33 of 60 (55 %).
- **What did not arrive:** millegrain bead size; the thickness floor under a thin-looking band; play between two halves
  that close, and their closed depth; the number for the gap in a swinging joint; seat relief at a pointed stone's tip;
  channel walls and bearing; size advice for wide rings; what stops necklace links from flipping; bezel wall.
- **Nothing orders `bench.searches`.** Neither the brief nor `agent/METHOD.md` tells the agent to run it. Its answers are
  places only, and those for size, metal and weight were mostly unrelated to the piece.

## Pieces that get no brief

- **Cufflinks crash it.** The vocabulary lists them (`knowledge/expert/design_vocabulary/taxonomy.yaml`, `cufflinks.swivel`), but
  `engine/bench/finished.py:482` knows six families only and stops with "no such family".
- **A head ornament cannot be written down.** The refusal says to write `not in the vocabulary` and add `words`. For the
  kind of piece, `engine/bench/reading.py` then refuses both.

Both cases scored nothing from the brief.

## Wrong piece

`knowledge/expert/design_vocabulary/design_craft.yaml:88` puts every earring's post above the centre of weight, about the
upper third. An ear climber sits on a post at its lower end (`engine/cad/earring_hoop.py:197`). The brief for a climber gives
the first line and not the second, so from the brief alone the piece is built wrong. Search returns both.

## Contradictions with no rule to choose

| Subject | Values |
|---|---|
| Smallest opening in a plate | 0.35 with `bench.flat_plate` (`agent/skills/flat_layered.md:8`), but that tool refuses under 0.4 (`agent/skills/pendants.md:158`) and `agent/CHECKLIST.md:19` allows 0.35 only for a seat's light hole. Its page is named in 21 content cases and 2 use cases |
| Polish allowance | Never add it to gauges (`knowledge/expert/design_vocabulary/techniques.yaml:28`), or add it where detail matters (`agent/skills/finish_plan.md:29`), or on every part drawn at its floor (`agent/skills/metal_choice.md:21`). `knowledge/expert/metals_casting/vs_designer_files.csv:32` settles it, but the pages do not point there |
| Shrinkage for gold, when asked | 1.02 (`agent/skills/metal_choice.md:18`) or about 1 % (`agent/skills/stones.md:26`) |
| Shrinkage through a rubber mould | 6 to 8 % (`knowledge/expert/metals_casting/alloys.csv:83`), 6 to 12 % (`knowledge/expert/gold_production/README.md:186`) or about 15 % on the master (`knowledge/expert/gold_production/factory_file_requirements.csv:74`); `knowledge/expert/bench_setting/rules_casting_design.csv:59` says to model moulded rings at the ordered size |
| Depth of a cell for hard stone | 0.5 to 0.7, the enamel figure (`agent/skills/colour_and_finish.md:17`), or 0.8 for an onyx plaque (`analysis/INLAYS_HIDDEN_SIDES.md`, "Onyx plaque cell") |
| Post of an ear climber | Above the centre of weight or at the lower end (see above). `agent/skills/findings.md:55` repeats the first and names no exception |

One more line may mislead and was not counted: `agent/skills/findings.md:27` sets every brooch pin across the top third. It
says nothing about a long narrow brooch, which carries its pin along its length.

## Ten gaps, ranked

1. **Living form.** Animals and sea creatures beyond the listed ones, a true gait, feathers, insect wings, a face turned
   three quarters, plants and seed heads whose rows are offset and grow in spirals.
2. **What the brief leaves out.** 99 content marks were found by search and do not stand in the brief.
3. **Stones that are not cut to standard.** Rough crystals, carved shell, drilled drops, coins held without heat, stone
   inlay ground flush. Also tilt of side stones, star settings, old cuts, and pave that narrows with its ribbon.
4. **Period and regional types with no page.** Clasped-hand and buckle rings, fibulas, cast discs, coiled-wire work, late
   antique pierced gold, Nordic folk silver, Arabian and Islamic star geometry.
5. **Pattern that must close.** Knots, plaits and interlace: which counts close, strict over and under, how much the
   strands rise at a crossing, how the pattern meets its border.
6. **How long pieces hang and move.** Links that must not turn over, neck-curve shape, clasps and lengths for several rows,
   sliders, the chain order sheet, cufflink mechanisms.
7. **Pieces outside the six families.** Head ornaments, rings over two fingers, cuffs that crack: size, stiffness, comfort,
   weight.
8. **Hollow and heavy work, and weight before design.** Estimating grams first, walls and outlets of large hollow pieces,
   men's wide bands, what to change when it is too much.
9. **Building in parts and in series.** Order of work, how parts find their place, two-tone joints, trees, and the whole
   route from master through rubber mould to thirty equal castings.
10. **Small safe sizes and foreign signs.** Children's plates, letter bridges, fine line patterns below what casts, scripts
    nobody on the bench can read and how the client approves them.

## Compared with round 2

Round 2 gave 64 % with search and 32 % from the brief, on other cases. **The fall to 44 % and 14 % does not show that the
pool got worse:** these cases avoid earlier subjects, more than half come from a second writer, and earlier cases were not
run again. Round 2's bar-head and dome-ring lines are reported fixed; the dome-ring line was checked.

## Method

1. The first 41 cases and the rules were sealed before the pool was opened, and are unchanged: rules
   `e3f6748b9f19c94b5fccfd32fb7a38772b81b37f9cfd3f6928310a87da49c337`, the examiner's cases
   `21028dc70ca1ef7c8e6d6b3352d6e6ecbb0cbf5197af754a439f9431313658a1`, the second writer's
   `bb9c38a251355489a5249fd80d9fc3c0d1aaef2cfad64f6a4e6fe11777081a34`, use cases
   `fdf30e10e3c6b19e314af916733931eb92238554094b04429bf31c94da17c139`. The cases are private.
2. 19 cases that repeated earlier subjects were replaced by the second writer:
   `d6af7251dbb06402fc6b1f0a9f90648bec9f07bc1c56ce865258afb53d9a94eb`. All 19 count, as decided before marking. Three still lie near an earlier
   case; without them the result is 140/317, 44 %.
3. Content: at most 6 questions through `ask` per case, one `brief`, and the pages these name.
4. Use: the brief, the skill pages it orders read whole, and the passages at the places `bench.searches` prints.
5. A mark is given when its core fact reached the builder, and every given mark has a file and line. A script checked that
   each line exists and that the case named its page.

**Limits.**
- One examiner did all the marking, wrote all questions and readings, and knew the pool as it stood in round 2.
- **The questions and readings for the 19 replacements were written after the examiner had worked with this pool.** They
  were written from the cases without looking anything up.
- The 19 were first marked more strictly than the 41. Seven marks that missed only a side detail were then given, to keep
  one standard. Without them the total is 139/335, 41 %.
- **Correction to the partial report:** it said that a mark with two parts needs both. In practice some were given on their
  core fact alone, in both halves. The sealed rule says only "strict", so the true score may be lower than printed, not higher.
- Most marks are trade judgement, so a few points mean nothing. Ten use cases are few: read 38 % as roughly a third to a half.
- Photos were written descriptions, so reading a real photo is not tested.
- Some use cases resemble earlier subjects. That can only flatter the use score.
- Round 2's report is this file at commit `3858cc9`, round 1's at `da8b49c`, the partial round 3 at `dfa9fc4`.
