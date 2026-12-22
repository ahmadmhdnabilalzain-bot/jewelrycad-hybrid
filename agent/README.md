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
| [EXAM.md](EXAM.md) | What it must pass before it is switched on |

**It is not switched on.** Until the exam is passed no API agent runs and no machine is rented. Until then the work
sessions play the agent by hand with exactly these pages and tools: what they cannot do, the agent cannot do either, and
the missing page or tool is written.
