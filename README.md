# Jewelry from one photo

**Goal:** one photo of any jewelry becomes a castable, checked gold STL (plus 3DM and spec sheet) that is the same piece,
by an agent working alone. No limit of hours; the customer is quoted by the minute (ledger #114).

**Start with [HANDOVER.md](HANDOVER.md):** the current branch, the standing rules, the score and what runs now. Then
[agent/README.md](agent/README.md), how a piece is built, and [the plan of record](analysis/proof_plan/README.md).

## What works, and what does not (2026-12-23)

| Works | Does not yet |
|---|---|
| Pieces built by hand from one photo: a `build.py` in [agent/pieces/](agent/pieces), signed off with `engine/bench/` | A build from a new photo without someone writing it |
| Sign-off for castability, weight, printers and casting machines | The sign-off is being tightened: sign earlier pieces again before anything goes to a caster |
| The web app, end to end on a mock engine | It still starts the older mesh pipeline, not the agent |
| [`engine/jeweller/`](engine/jeweller), the agent, with its offline tests | It has never run live (ledger #79, #95) |

The score and the findings behind this table move daily: HANDOVER section 3 and `analysis/audit_2026-12-23/`.

## Where things are

| What | Where |
|---|---|
| The agent: method, checklist, skills, pieces, exam | [agent/](agent) |
| The engine and the tools in the agent's hand | `engine/`, `engine/cad/`, `engine/bench/` |
| Facts, each with its source | [knowledge/](knowledge/expert), [analysis/CONVENTIONS.md](analysis/CONVENTIONS.md) |
| Web app | [web/](web) |
| Test runner, scoring and exam scripts | `tools/`: `ci_shards.py`, `proof_score.py`, `bench_exam.py`, `photo_bank.py` |

## Run and test

```sh
uv sync                       # Python 3.11 to 3.14
bash render/setup.sh          # Blender, for pictures and the render tests
uv run python tools/ci_shards.py run --shard 1/34      # one of CI's 34 shards; every test_*.py is in one
(cd engine && uv run python bench/test_pave.py)        # one test file: run it from its folder; never put engine/cad on the path
(cd web && npm ci && npm run lint && npm run typecheck && npm test)
```

Workflows start by hand only (ledger #63, #68), and none is run without the founder's yes (#71).

## Rules that protect the repository

- It is public: no customer data, photo, order or key in it (ledger #73, #87).
- Nothing measured from a sealed designer file enters it ([analysis/BLIND_HOLDOUT.md](analysis/BLIND_HOLDOUT.md)); never open
  `holdout_targets.zip`.
- The photo bank is never committed ([photos/README.md](analysis/proof_plan/photos/README.md)).
- The older `engine.yml` job needs the secrets `TRIPO_API_KEY`, `ANTHROPIC_API_KEY` and `ENGINE_CALLBACK_SECRET`; web keys:
  `web/ENV.md`.

Earlier history: [analysis/README_history.md](analysis/README_history.md), [PLAN.md](PLAN.md), [CHECKPOINT.md](CHECKPOINT.md).
