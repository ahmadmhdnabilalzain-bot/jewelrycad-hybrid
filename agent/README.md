# The jeweller agent

Turns one photo of any jewelry into a castable gold STL, a 3DM and a spec sheet, the way a senior jewelry designer works:
look, measure, build, compare with the photo, correct, sign off against the casting standard (ledger #79).

| Part | What it is |
|---|---|
| [METHOD.md](METHOD.md) | How the agent works, step by step, and when it must stop |
| [CHECKLIST.md](CHECKLIST.md) | The casting standard it signs before a file leaves the bench |
| [KNOWLEDGE.md](KNOWLEDGE.md) | How to ask the trade knowledge, and what wins when sources disagree |
| `skills/` | One page per technique (camera, wires, heads, pavé, relief, figures, chains and findings, pictures), each with a worked example |
| `examples/` | Finished pieces as runnable scripts, photo to signed-off STL |
| [`engine/bench/`](../engine/bench) | The tools in its hand; the CAD, seats, checks and export of `engine/` behind them |
| [`knowledge/`](../knowledge/expert), [`analysis/CONVENTIONS.md`](../analysis/CONVENTIONS.md) | The facts: gauges, settings, stones, casting, findings, designers' own files |
| [`engine/jeweller/`](../engine/jeweller) | The agent on its own: handbook, tools, sandbox, checker, second jeweller, limits, log |
| [`machine/setup.sh`](machine/setup.sh) | Everything it needs on a fresh machine; `python -m jeweller.machine` says what is missing |
| [JUDGE.md](JUDGE.md) | The second jeweller's card: how a build is compared with the photo, the rule, and how it was calibrated |
| [EXAM.md](EXAM.md) | What it must pass before it is switched on |

## One job

    python -m jeweller --photo ring.png --kind ring --diameter 17.35 --out jobs/a1        (from engine/)

Photo and order in; `jobs/a1/handover/try_N/` holds the STL, 3DM, spec sheet, pictures and report of each hand-over, and
`result.json` says how it ended: delivered, needs a better photo, cannot be made, or not finished and why. Nobody has to
be there. The same command again goes on where a stopped machine was. To find out why something happened, read
`log/talk_N.jsonl` from the top: every message, with the minute and the dollars.

Settings are listed in `engine/jeweller/model.py`; `TRIPO_API_KEY` lets it buy rough forms for sculpted parts
(`engine/jeweller/form.py`), which stay in the job folder. Not yet known: whether a rented container allows the sandbox
(`machine` tells); if it does not, the agent does not run there.

**It is not switched on.** Until the exam is passed no API agent runs and no machine is rented. Until then the work
sessions play the agent by hand with exactly these pages and tools: what they cannot do, the agent cannot do either, and
the missing page or tool is written.
