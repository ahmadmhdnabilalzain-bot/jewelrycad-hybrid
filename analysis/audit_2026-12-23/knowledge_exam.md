# Knowledge exam, round 2: is the pool enough for senior work?

**Verdict: no.** On 60 new cases the pool gave 198 of 310 marks (64 %) to an agent that searches well, and
**100 of 310 (32 %) in the brief, which is what the agent gets by itself.** No case could be answered in full from the
brief; 9 of 60 could with search. The pool has clearly grown since round 1, and its first six wrong leads are gone.

| | Search and pages | Brief alone |
|---|---|---|
| Marks | 198/310, 64 % | 100/310, 32 % |
| Cases answered in full | 9 of 60 | 0 of 60 |
| Cases under half | 17 | 42 |
| Plainly wrong answers | 2 | 2 (the same) |
| Answers that contradict each other, with no rule to choose | 5 subjects, 6 cases | 0 seen |
| Cases that would lead to a wrong piece | 1 | 1 (the same) |

Pool examined: `7a77d1b1`. `knowledge/exam` was not read. The cases are private. SHA-256, taken before the pool was opened
and unchanged at the end: round 2 cases `9082240f171d9fdd3ffc67d46833e433feea5f82590859d09fee069908a50821`,
round 1 cases `2b52ddc1ab72757a1f0201c08461db45dab9a31c0177f402b53e60a4a5d3e91d`.

## Marks by topic, round 2

| Topic | Search and pages | Brief alone |
|---|---|---|
| Filigree, openwork, granulation | 26/31, 84 % | 16/31, 52 % |
| Shanks, galleries, backs | 24/31, 77 % | 10/31, 32 % |
| Casting, weight, polish | 22/31, 71 % | 9/31, 29 % |
| Completing hidden sides | 13/20, 65 % | 7/20, 35 % |
| Sculpture (animals, figures, plants) | 32/51, 63 % | 15/51, 29 % |
| Stone settings | 32/52, 62 % | 15/52, 29 % |
| Hinges, clasps, findings | 17/32, 53 % | 7/32, 22 % |
| Lettering and relief | 11/21, 52 % | 6/21, 29 % |
| Proportion, period, region | 21/41, 51 % | 15/41, 37 % |

## Has it improved? Round 1's cases, marked again on both pools

Both columns use the new method, with a file and line behind every mark.

| Round 1 cases, 307 marks | Old pool `389ab52` | New pool `7a77d1b1` |
|---|---|---|
| Search and pages | 174, 57 % | 242, 79 % |
| Cases in full | 11 of 60 | 21 of 60 |
| Cases under half | 25 | 6 |
| Brief alone | 65, 21 % | 106, 35 % |

- **Yes, on what round 1 named.** All six lines that led to a wrong piece in round 1 are corrected.
- **Do not read 79 % as the pool's level.** The pool was improved after round 1's gaps were published. Cases nobody had
  seen give 64 %. Round 2's cases were not run on the old pool, so the gain on unseen subjects is not measured.
- **Round 1's published 208 of 307 was too high.** Marked strictly, line by line, the same pool gives 174.

## Wrong answers

| Line | What it says | What goes wrong |
|---|---|---|
| `knowledge/expert/design_vocabulary/taxonomy.yaml:359`, `knowledge/design_grammar/grammar.yaml:135` | A bar head is a straight bar carrying a row of bead-set stones | A bar setting holds each stone between upright bars. The agent builds another ring. **This is the wrong-piece case, and the first line stands in its brief** |
| `knowledge/expert/design_vocabulary/taxonomy.yaml:99` | A dome ring's head is a dome of pave or tiles | A plain polished dome is left out. The photo would correct this, so it is not counted as a wrong piece |

## Answers that contradict each other

| Subject | Values |
|---|---|
| Toggle bar length | 1.5 to 1.7 x the ring's outer diameter (`knowledge/expert/design_vocabulary/design_craft.yaml:118`) or at most about 2 x the inner one (`knowledge/expert/sizing_findings/findings.csv:71`). On a thick ring both cannot hold |
| Cooling with stones in place | Never quench (`agent/skills/stones.md:45`) or quench after 45 to 60 minutes (`knowledge/expert/metals_casting/casting_rules.csv:72`) |
| Emerald in the flask | Allowed to 630 °C (`knowledge/expert/metals_casting/casting_rules.csv:67`), unsuitable (`:70`) or damaged above 350 °C (`:74`). The file names the conflict and does not settle it |
| Wall of a hollow figure | 0.45 to 0.6 (`analysis/CONVENTIONS.md:67`) or 1.1 (`agent/skills/sculpting.md:90`), without saying which piece needs which |
| Smallest opening | 0.2 (`knowledge/expert/gems_settings/settings_pave_channel.csv:122`), 0.35 (`knowledge/expert/bench_setting/rules_casting_design.csv:37`) or 0.4 (`agent/CHECKLIST.md:19`) |

One more is left from round 1: metal under a flush stone, depth + 0.2 (`knowledge/expert/gems_settings/README.md:251`) or
any depth with a through-hole (`knowledge/expert/bench_setting/engine_defaults.yaml:98`). Conflicts that the pool now
explains, such as cast filigree wire and the pave rail, are not counted.

## Gaps, ranked

Subjects only. The order weighs how many marks were lost and how much a customer would see.

1. **The brief leaves out half of what the pool knows.** 98 marks were found by search and did not stand in the brief. An
   element outside the vocabulary gets no rule, no page and no tool, and the brief does not say loudly that it is missing.
   This is the cheapest large gain.
2. **Settings outside the common ones.** Bar settings, plates that enlarge a stone, three-cornered heads, and how a full
   row looks from the side.
3. **Regional and devotional work.** South Arabian amulet work and Indian temple work: construction, order of the design,
   finish.
4. **Suites.** Carrying one design through necklace, ring and earrings.
5. **Moving parts.** Balance, stops and clearance of turning parts, opening pieces with two halves, hanging charms.
6. **Medals, coins and seals.** Laying out a portrait, lettering on a circle, preparing a crest.
7. **Living form.** Hands, single animal and bird types beyond the big cats, complex flowers, branches.
8. **Flat and layered pieces.** Thin flat plates in casting; back frames and total depth of layered brooches.
9. **Reading the photo honestly.** Reflections taken for edges, sides that may differ, how sure the agent is of each part.
10. **Weight, metal and print choices.** What to change when a piece stays too heavy, one model in two metals, print
    supports on hidden faces, period pieces kept light.

## Method

1. 60 cases and their marks were written and hashed before the pool was opened. At most 6 questions through `ask` per case,
   one `brief`, and the pages these name. The examiner's own knowledge did not count.
2. A mark is given or not given; one with two parts needs both. A number passes if it lies in the sourced range, or if the
   pool names its source and the value works in the trade.
3. **New since round 1:** every given mark records its file and line, and a script checked that the line exists and that this
   case's own questions or brief led to it. "Brief alone" counts only what is written in the brief itself.

**Limits.**
- One examiner. 198 of round 2's 310 marks are trade judgement (round 1: 152 of 307), so a few points mean nothing.
- The examiner wrote the readings that feed the briefs. Another agent's reading would change the brief score.
- The examiner knew the round 1 pool when writing round 2's cases.
- The brief scores of round 1's cases had one pass only; take them as good to a few points.
- Round 1's published report is this file at commit `da8b49c`.
