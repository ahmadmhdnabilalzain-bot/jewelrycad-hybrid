# Handover: the Blender and foliage work (branch `claude/blender-skills`)

No pull request (the lead merged the branch). Code state: commit `0524317`.

## Install

- `uv sync` for the workshop. It does not bring Blender.
- `bash render/setup.sh` once: the `bpy` 5.1.2 wheel into `render/.venv` (Python 3.13, about 1 GB). `engine/render.py`
  `find_blender()` finds it there; `BLENDER` or `JEWELRY_BPY_PYTHON` point elsewhere.
- The jeweller's sandbox needs `bwrap`.
- No Blender add-on and no third-party "Blender skill" repository is installed. Two (scenario-labs/skills,
  EL4CTEO/blender-skills) were refused by the session's permission check and were not fetched any other way.

## Where the skills live

| What | Code | Page for the agent | Test |
|---|---|---|---|
| Blender's modelling tools | `engine/bench/blender.py`, `render/blender_ops.py` | `agent/skills/blender.md` | `engine/bench/test_blender.py` |
| Layered leaves and scrolls | `engine/bench/foliage.py` | `agent/skills/foliage.md` | `engine/bench/test_foliage.py` |
| Live bench (not this session's) | `engine/bench/live.py`, `render/bench_live.py` | `agent/skills/live_bench.md` | `engine/bench/test_live.py` |

Tests, from `engine/`: `uv run python bench/test_blender.py` (22 ok), `bench/test_foliage.py` (22 ok),
`test_bench_brief.py` (ok). The full suite and the GitHub workflows were not run by this session.

## How the agent calls them

- They are wired in `agent/brief_map.yaml` (skills and tools), `agent/METHOD.md` (step table) and `agent/README.md`.
  `test_bench_brief` fails if a `bench` module is not named in the brief map.
- A job script writes `from bench import blender` or `from bench import foliage as F`.
- `bench.blender` starts Blender as a separate program. `bpy` is GPL: never import it in `engine/`.

## Gotchas

- Union, then `simplify(1e-4)` at most. `4e-4` coarsens carved walls and fails the sign-off's facet-turn bar.
- `foliage`: build the traced width, no correction factor; check the trace first with `F.drawn(photo, blades)`.
  `flutes` or a large rim read as stripes in polish. A lip with a short wall needs `ALONG` 0.05 (0.07 gave a 14 degree
  turn against a bar of 5; measured on the trial carving, no unit test pins it).
- Live bench from `engine/`, with `PYTHONPATH=$PWD`: `../.venv/bin/python -m bench.live look build.py photo.png
  [--box x0 y0 x1 y1]`, then `... stop`. About 15 s a look on 4 cores.

## The trial piece

`analysis/foliage/scrollband.py <photo> <out>`: one wing and one fleur on the `scrollband` band, photo from release
`gate-meshes` (`scrollband.input.png`). It passed `sign_off` castable with nothing failing. Its hand engraving note goes
to the spec sheet through `checklist.sign_off(..., remarks=...)`. The lead asked for no further tuning of it.

## Missing

- No Opus judgement of the carving has reached this session.
- No tool for the fine hatching inside leaves (below the casting floor): it is a spec sheet remark instead.
- Depth: designer files with leaf forms measure 0.57 to 0.70 mm relief (whole pieces, not per leaf); the trial was last
  recorded at 0.43 to 0.63 mm, not re-measured after the final changes, perhaps not measured the same way.
- No designer numbers per leaf: blade width, rim radius, midrib height, hollow, tip width, wall angle.
- Small leaves still show faint lines in polish.
- Not tried: these tools inside a real jeweller run (no model was called), so also not Blender from inside `bwrap`.
