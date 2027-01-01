# The jeweller agent

Turns one photo of any jewelry into a castable gold STL, a 3DM and a spec sheet, the way a senior jewelry designer works:
look, measure, build, compare with the photo, correct, sign off against the casting standard (ledger #79).

| Part | What it is |
|---|---|
| [METHOD.md](METHOD.md) | How the agent works, step by step, and when it must stop |
| [CHECKLIST.md](CHECKLIST.md) | The casting standard it signs before a file leaves the bench |
| [STANDARD.md](STANDARD.md) | What the designers' files measure, per kind of work; told, never a stop |
| [KNOWLEDGE.md](KNOWLEDGE.md) | How to ask the trade knowledge, and what wins when sources disagree |
| [brief_map.yaml](brief_map.yaml), `examples/readings/` | The design brief of a new piece: a reading of the photo in, every rule, page, tool and similar piece out |
| [`lessons/`](lessons) | What finished jobs taught: each job writes its own, `tools/lessons.py` pools them |
| `skills/` | One page per technique (camera, wires, heads, pavé, relief, figures, chains and findings, pictures, [Blender's modelling tools](skills/blender.md), [layered leaves and scrolls](skills/foliage.md), [the general body](skills/general_body.md)), each with a worked example |
| `examples/` | Finished pieces as runnable scripts, photo to signed-off STL |
| [`engine/bench/`](../engine/bench) | The tools in its hand; the CAD, seats, checks and export of `engine/` behind them |
| [`engine/bench/solids.py`](../engine/bench/solids.py) | Loft, wire sweep, rings, bars, balls, keep-the-one-casting: look here before writing a shape |
| [`knowledge/`](../knowledge/expert), [`analysis/CONVENTIONS.md`](../analysis/CONVENTIONS.md) | The facts: gauges, settings, stones, casting, findings, designers' own files |
| [`engine/jeweller/`](../engine/jeweller) | The agent on its own: handbook, tools, sandbox, checker, second jeweller, limits, log |
| [`machine/setup.sh`](machine/setup.sh) | Everything it needs on a fresh machine; `python -m jeweller.machine` says what is missing |
| [JUDGE.md](JUDGE.md) | The second jeweller's card: how a build is compared with the photo, the rule, and how it was calibrated |
| [EXAM.md](EXAM.md) | What it must pass before it is switched on |

## The brief of a piece

    python -m bench.brief ../agent/examples/readings/ring_halo.yaml        (from engine/; the agent's `brief` tool)

The agent writes `reading.yaml` (kind, how worn, metal, size, the elements with counts: format in
[bench/reading.py](../engine/bench/reading.py), names from the design vocabulary), and the brief quotes each line it
finds with its file and line. [brief_map.yaml](brief_map.yaml) holds pointers only, no facts; what the repository cannot
answer is printed under Gaps. The checker holds the finished piece to the reading (`Piece.built`, stone count).
Tests: `test_bench_brief.py`, `test_bench_finished.py`, `test_bench_lessons.py`.
Score of the hard set, from the sign-offs (never typed by hand): `python -m bench.finished` (from `engine/`).

## One job

    python -m jeweller --photo ring.png --kind ring --karat 18k --diameter 17.35 --out jobs/a1        (from engine/)

Photo and order in; `jobs/a1/handover/try_N/` holds the STL, 3DM, spec sheet, pictures and report of each hand-over, and
`result.json` says how it ended: delivered (both weights), standard only, needs a better photo, cannot be made, or not
finished and why. Nobody has to
be there. The same command again goes on where a stopped machine was. To find out why something happened, read
`log/talk_N.jsonl` from the top: every message, with the minute and the dollars.

Settings are listed in `engine/jeweller/model.py`; `JEWELLER_SHAPE_MAP=1` (off by default) lets it read the shape of the
visible side from the photo with Google's image model ([shape_map.md](skills/shape_map.md), `engine/bench/shape_map.py`;
key `GEMINI_API_KEY` on the runner). It sends the customer's photo to Google: the privacy page must name Google first.
 `TRIPO_API_KEY` lets it buy rough forms for sculpted parts
(`engine/jeweller/form.py`), which stay in the job folder. Not yet known: whether a rented container allows the sandbox
(`machine` tells); if it does not, the agent does not run there.

**It is not switched on.** Until the app fully works no API agent runs and no machine is rented; sessions play the agent.

## A session plays the agent

No key, no paid call; the same pages, tools, checker and handed-over folder. From `engine/`:

    python -m jeweller.play start jobs/a1 --photo ring.png --kind ring --karat 18k --diameter 17.35    # then read jobs/a1/pages.md
    python -m jeweller.play jobs/a1 read '{"path": "reading.yaml"}'                        # any tool of pages.md
    python -m jeweller.play jobs/a1 write - < call.json                                    # long input: from stdin
    python -m jeweller.play jobs/a1 hand_over '{"notes": "..."}'                           # run it in the background

- Pictures a tool returns are written to `jobs/a1/seen/`; open them.
- `coarse_look` and `hand_over` need readers: they print `READER NEEDED` with a `jobs/a1/readers/ask_NNN/prompt.md` and
  wait. Start a **new** session, give it that folder and nothing else, and record its answer:
  `python -m jeweller.play answer jobs/a1/readers/ask_NNN answer.json`. It must not see the build, your notes or an
  earlier verdict.
  A reader on another machine: `python -m jeweller.play ask-pack jobs/a1/readers/ask_NNN <new folder>` (public pieces
  only if the folder goes through git), then `answer` with the file it sends back.
- The clock (`--minutes`, 60) runs from `start`, waiting included. When it ends, `result.json` says so.
- The `form` tool is off: it is a paid call.
- The score of the jobs, every photo of the set counted: `uv run python tools/proof_jobs.py <set.yaml or RUN/run.json>
  <jobs folder>` (from the repo root; the set and the rules are in [tools/proof_jobs.py](../tools/proof_jobs.py)). The jobs of
  [tools/proof_run.py](../tools/proof_run.py) and the launch gate are the older pipeline's.
- Use only these commands on the job. Your session has its own shell and files; `--hide` closes a design to the tools,
  not to you, so an exam also needs a session that has not read it.
