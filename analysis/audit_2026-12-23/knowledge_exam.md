# Knowledge exam, round 3: is the pool enough for senior work?

**Verdict: no.** The bar was 95 % of the marks. The pool holds 53 % of what the new cases ask, and a builder with only
the brief and the agent's own search tool gets 38 %.

**This result is partial: 41 of the 60 content cases.** 19 were taken out because they repeated earlier subjects, and
their replacements have not arrived. Even full marks on all of them could not lift the total to 95 %.

| | Content: search and pages | Content: brief alone | Use: brief and `bench.searches` |
|---|---|---|---|
| Marks | **117/221, 53 %** | 44/221, 20 % | **23/60, 38 %** |
| Cases answered in full | 1 of 41 | 0 of 41 | 0 of 10 |
| Cases under half | 15 | 37 | 6 |
| Contradictions with no rule to choose | 4 subjects | not counted apart | 1 subject |
| Cases that would lead to a wrong piece | 0 | 1 | 0 |

| Bar | Content | Use |
|---|---|---|
| 95 % of the marks | not met | not met |
| No wrong answer | met with search, not met from the brief alone | met |
| No contradiction without a rule | not met | not met |
| No wrong piece | met with search, not met from the brief alone | met |

Pool examined: `1703983a`, frozen. `knowledge/exam` was not read. Rows marked UNCONFIRMED counted as not known; no given
mark rests on one. The step that forces a search at each part's gate is not wired in this pool, so "use" is without it.

## (a) Content: is the answer in the pool?

| Topic | Search and pages | Brief alone |
|---|---|---|
| Views and hidden sides | 17/22, 77 % | 8/22, 36 % |
| Working, casting, metal | 20/27, 74 % | 4/27, 15 % |
| Filigree, openwork, chain weave | 9/15, 60 % | 5/15, 33 % |
| Lettering | 6/10, 60 % | 2/10, 20 % |
| Stones and settings | 15/26, 58 % | 4/26, 15 % |
| Bands and rings | 11/22, 50 % | 4/22, 18 % |
| Hanging parts, findings, joints | 10/22, 45 % | 3/22, 14 % |
| Period and regional style | 15/33, 45 % | 5/33, 15 % |
| Carving and figures | 14/44, 32 % | 9/44, 20 % |

Two people wrote the cases. The examiner's half gives 90 of 155 (58 %), the second writer's 27 of 66 (41 %). The second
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

## Wrong piece

`knowledge/expert/design_vocabulary/design_craft.yaml:88` puts every earring's post above the centre of weight, about the
upper third. An ear climber sits on a post at its lower end (`engine/cad/earring_hoop.py:197`). The brief for a climber gives
the first line and not the second, so from the brief alone the piece is built wrong. Search returns both.

## Contradictions with no rule to choose

| Subject | Values |
|---|---|
| Smallest opening in a plate | 0.35 with `bench.flat_plate` (`agent/skills/flat_layered.md:8`), but that tool refuses under 0.4 (`agent/skills/pendants.md:158`) and `agent/CHECKLIST.md:19` allows 0.35 only for a seat's light hole. Its page is named in 11 content cases and 2 use cases |
| Polish allowance | Never add it to gauges (`knowledge/expert/design_vocabulary/techniques.yaml:28`), or add it where detail matters (`agent/skills/finish_plan.md:29`), or on every part drawn at its floor (`agent/skills/metal_choice.md:21`). `knowledge/expert/metals_casting/vs_designer_files.csv:32` settles it, but the pages do not point there |
| Shrinkage for gold, when asked | 1.02 (`agent/skills/metal_choice.md:18`) or about 1 % (`agent/skills/stones.md:26`) |
| Post of an ear climber | Above the centre of weight or at the lower end (see above). `agent/skills/findings.md:55` repeats the first and names no exception |

One more line may mislead and was not counted: `agent/skills/findings.md:27` sets every brooch pin across the top third. It
says nothing about a long narrow brooch, which carries its pin along its length.

## Ten gaps, ranked

1. **Living form.** Animals and birds beyond the listed ones, a true gait, single feathers, insect wings, a face turned
   three quarters, flowers whose rows are offset and vary.
2. **What the brief leaves out.** 73 content marks were found by search and do not stand in the brief.
3. **Period and regional types with no page.** Clasped-hand and buckle rings, fibulas, cast discs, coiled-wire work,
   Central Arabian geometry.
4. **How long pieces hang and move.** Links that must not turn over, neck-curve shape, ends for several rows, sliders,
   the chain order sheet.
5. **Stones in their setting.** Tilt of side stones, gaps between neighbours, star settings, old cuts, corner and period
   claws, pave that narrows with its ribbon, drilled stones.
6. **Hollow and heavy work.** Wall and weight of large hollow pieces, outlets and how they are closed, sleeves between
   cast parts.
7. **Weight before design.** Estimating grams for bands, hoops and large pieces, and what to change when it is too much.
8. **Bands.** Men's wide bands, edges, fit beside another ring, a heavy ring's shank, coiled rings that must not pinch.
9. **Building in parts.** What is set and polished apart, how parts find their place, two-tone joints, trees that feed
   thick and thin.
10. **Small safe sizes.** Children's plates, letter bridges, engraving depth against wall, openwork that narrows toward the
    finger.

## Compared with round 2

Round 2 gave 64 % with search and 32 % from the brief, on other cases. **The fall to 53 % and 20 % does not show that the
pool got worse:** these cases avoid every earlier subject, half come from a second writer, and earlier cases were not run
again. Round 2's bar-head and dome-ring lines are reported fixed; the dome-ring line was checked.

## Method

1. Cases and rules were sealed before the pool was opened, and are unchanged: rules
   `e3f6748b9f19c94b5fccfd32fb7a38772b81b37f9cfd3f6928310a87da49c337`, the examiner's cases
   `21028dc70ca1ef7c8e6d6b3352d6e6ecbb0cbf5197af754a439f9431313658a1`, use cases
   `fdf30e10e3c6b19e314af916733931eb92238554094b04429bf31c94da17c139`. The cases are private.
2. Content: at most 6 questions through `ask` per case, one `brief`, and the pages these name.
3. Use: the brief, the skill pages it orders read whole, and the passages at the places `bench.searches` prints.
4. A mark is given or not given; one with two parts needs both. Every given mark has a file and line, and a script checked
   that each line exists.

**Limits.**
- One examiner did all the marking, wrote all questions and readings, and knew the pool as it stood in round 2.
- Most marks are trade judgement, so a few points mean nothing. Ten use cases are few: read 38 % as roughly a third to a half.
- Photos were written descriptions, so reading a real photo is not tested.
- Some use cases resemble earlier subjects. That can only flatter the use score.
- Round 2's report is this file at commit `3858cc9`, round 1's at `da8b49c`.
