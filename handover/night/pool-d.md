# Pool D, night of 30 December: Turkish, Gulf (GCC) and Islamic jewelry

Branch `claude/night-pool-d`. No pull request.

| field | map | rows | grade A / C | places | closed / weak |
|---|---|---|---|---|---|
| Gulf | map_gulf.yaml | 23 | 0 / 23 | 36 | 0 closed, rest weak |
| Turkish | map_turkish.yaml | 20 | 2 / 18 | 33 | 2 closed, rest weak |
| Islamic | map_islamic.yaml | 25 | 0 / 25 | 36 | 0 closed, rest weak |

Reading pages: `agent/skills/gulf_work.md`, `turkish_work.md`, `islamic_work.md`.

## Self-test (fit / weak / missing of 20 per round; files `pool-d_r*_*.txt`)

| round | Gulf | Turkish | Islamic |
|---|---|---|---|
| 1 | 15 / 1 / 4 | 14 / 2 / 4 | 15 / 1 / 4 |
| 2 | 12 / 1 / 7 | 12 / 3 / 5 | 13 / 1 / 6 |
| 3 | 16 / 3 / 1 | 16 / 1 / 3 | 11 / 4 / 5 |
| 4 | 9 / 3 / 8 | 9 / 3 / 8 | 10 / 3 / 7 |

**The task's stop condition (a round with none missing) is not met.** Stopped after round 4: every round's gaps were
closed, but each new set of questions reaches a new area. Round 4 gaps were mostly rows the pool already had and the maps
did not name; they are linked now and not re-scored. The same writer made rows, questions and verdicts: read the counts
as an upper bound. A session that did not write the rows should score a round.

## Weak
- Grade C almost everywhere; most figures are shop listings, search summaries or our own judgement (each `basis` says which).
- No Gulf standard found for set contents, gram split, bangle size or finish. Widths come from US and Indian shops.
- Ajda, Adana and sarnel sections: no definition found. No published hand-telkari wire sizes.
- Hasir weave bounds come from the citation already in `styles_eastern.md` (TÜRKPATENT site refused; not reopened).
- 21k/22k colour: only yellow is safely sold. 22k white is not made; 21k white listed by one Saudi shop, a Saudi guide
  calls it not standard; no alloy data sheet found for 875/916 rose or white. Keep the app's refusal unless a caster
  names alloy and density.
- Maps grew past "short" with the round 4 links; `bench/test_brief_page.py` still passes.
- Not done: no new markers on the `style.*` rows in `techniques.yaml`; no `brief_map.yaml` pointer to the three pages.

## Refused hosts (left refused, no Firecrawl)
resmigazete.gov.tr, ci.turkpatent.gov.tr, gold.org, en.wikipedia.org, uaelegislation.gov.ae, legor.com,
cooksongold.com, ganoksin.com without www. www.metmuseum.org essay pages returned almost no text.

## Changed outside knowledge
`engine/bench/brief.py`: `LATER` also holds `gulf, turkish, islamic`.
