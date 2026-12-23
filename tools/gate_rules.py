"""The launch gate's vocabulary, its limits and the identity of a run: one place for parts A, B and C.

Used by tools/launch_gate.py, launch_gate_c.py, launch_gate_local.py and scoreboard.py. The rules (LAUNCH_GATE.md §1):
an outcome is a pass only when it is written here as one; every other word, a missing result, a result of another run
or another engine is a failure; and a run that is dirty, partial or judged from recordings is never a PASS.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import shutil
import subprocess
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = 'ahmadmhdnabilalzain-bot/jewelrycad-hybrid'
WORKFLOW = '.github/workflows/launch-gate.yml'

# ---------------------------------------------------------------------------------------------------------------
# The sets a launch is decided on. A design is added or removed here and in its YAML file, never in one place only.
# ---------------------------------------------------------------------------------------------------------------
BENCHMARK_IDS = tuple("""
    H1 H2 H3 H4 H5 H6 H7 CB01 CB02 CB03 CB04 CB05 CB07 CB08 CB09 CB10 CB11 CB12 CB13 CB14 CB16 CB17 CB18 CB19
    CB20 CB21 CB22 CB23 ring008 rg112 fivestone rg154 rg168 rg173 rg193 rg230 scrollband pavedome mermaid
    glbr0031 neck10010 N1 N2 N3 N4 N5 N6 N7 N8
""".split())
TRAINING_PAIR_IDS = tuple("""
    adcad323 crossrod dragon earring122 fivestone glbr0013 glbr0020 glbr0031 gpd0006 mermaid neck10010 panther
    pavedome r46 rg112 rg154 rg158 rg168 rg173 rg180 rg188 rg190 rg193 rg230 ring008 ring021 scrollband stark
    sunflower
""".split())
# what the app sells (web/lib/types.ts PIECE_TYPES): the fresh set holds at least one design of each
PIECES = ('ring', 'bracelet', 'bangle', 'anklet', 'necklace', 'pendant', 'earrings')
HOLDOUT_IDS = ('H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'H7')


def set_problems(name: str, ids: list[str], expected: tuple[str, ...]) -> list[str]:
    """Why `ids` is not exactly the expected set; [] when it is."""
    missing, extra = sorted(set(expected) - set(ids)), sorted(set(ids) - set(expected))
    twice = sorted({i for i in ids if ids.count(i) > 1})
    return [f'{name}: {what} {", ".join(found)}' for what, found in
            (('missing', missing), ('not in the set', extra), ('listed twice', twice)) if found]


# ---------------------------------------------------------------------------------------------------------------
# Time: at most three hours per design, from the photo to the verified castable STL. The founder's ceiling (replaces the
# one hour of ledger #72): the customer gets an estimate, and no step is stretched to fill the time.
# ---------------------------------------------------------------------------------------------------------------
LIMIT_SECONDS = 3 * 60 * 60
# The gate runs on a cached Tripo mesh, so the customer's generation time is added to the measured time:
# the source's own `tripo_seconds`, or this allowance (slowest of the 53 tasks on the release tripo-cache: 337 s).
TRIPO_ALLOWANCE_SECONDS = 360
NEW_ATTEMPT_SECONDS = LIMIT_SECONDS - 10 * 60   # no new attempt starts after this, so a running one can still end inside the limit
KILL_SECONDS = LIMIT_SECONDS + 5 * 60   # a design still running here is over the limit whatever it would deliver


# ---------------------------------------------------------------------------------------------------------------
# Outcomes
# ---------------------------------------------------------------------------------------------------------------
class Outcome(StrEnum):
    """Every outcome a gate result may carry, from worst to best (`worst` relies on this order)."""
    CRASHED = 'crashed'                # the runner died, exited non-zero or wrote no readable result
    STALE = 'stale'                    # the result belongs to another run or another engine
    NOT_RUNNABLE = 'not_runnable'      # no cached mesh, photo, reading or designer file
    NO_OUTPUT = 'no_output'            # part C: the job wrote no STL to measure
    BAD_DELIVERY = 'bad_delivery'      # "delivered", but the files on disk fail when they are opened again
    ESCALATED = 'escalated'            # the engine could not verify it, even after the escalation
    NOT_DELIVERED = 'not_delivered'    # part C: measured, but the customer would not have received it
    RENDER_PENDING = 'render_pending'  # the catalogue render never ran (final_render=False)
    OVER_TIME = 'over_time'            # delivered after LIMIT_SECONDS
    WORSE = 'worse'                    # part C: worse than the designer on an axis
    DECLINED_PHOTO = 'declined_photo'  # the photo gate declined it; a failure unless a reviewer justified it
    ENGINE_ONLY = 'engine_only'        # part C holdout: the designer side is still to be scored
    PASS = 'pass'


SEVERITY = {o: i for i, o in enumerate(Outcome)}
AB_OUTCOMES = (Outcome.PASS, Outcome.DECLINED_PHOTO, Outcome.ESCALATED, Outcome.RENDER_PENDING, Outcome.OVER_TIME,
               Outcome.BAD_DELIVERY, Outcome.NOT_RUNNABLE, Outcome.STALE, Outcome.CRASHED)
C_OUTCOMES = (Outcome.PASS, Outcome.WORSE, Outcome.ENGINE_ONLY, Outcome.NOT_DELIVERED, Outcome.OVER_TIME,
              Outcome.NO_OUTPUT, Outcome.NOT_RUNNABLE, Outcome.STALE, Outcome.CRASHED)


class Verdict(StrEnum):
    PASS = 'PASS'
    FAIL = 'FAIL'
    INCOMPLETE = 'INCOMPLETE'  # nothing failed, but this run cannot decide a launch (the reasons say why)


def verdict(failures: int, incomplete: list[str]) -> Verdict:
    return Verdict.FAIL if failures else Verdict.INCOMPLETE if incomplete else Verdict.PASS


def checked(result: dict, allowed: tuple[Outcome, ...]) -> dict:
    """The result with an outcome of `allowed`; any other word (or none) is a crash that names the word."""
    word = result.get('outcome')
    if word in allowed:
        return result | {'outcome': Outcome(word)}
    return result | {'outcome': Outcome.CRASHED, 'reason': f'unknown outcome {word!r}'}


def worst(results: list[dict]) -> dict:
    """The worst of several results of one design: a re-run never erases a failure. All outcomes are kept beside it."""
    first = min(results, key=lambda r: SEVERITY[r['outcome']])
    return first if len(results) == 1 else first | {'all_outcomes': [str(r['outcome']) for r in results]}


# ---------------------------------------------------------------------------------------------------------------
# The identity of a run
# ---------------------------------------------------------------------------------------------------------------
# Everything that can change what a gate job builds, reads, judges or reports. Two commits that differ only
# elsewhere (docs, the web app, the committed shard bundles) run the same gate.
CODE_PATHS = (
    'engine', 'knowledge', 'render', 'pyproject.toml', 'uv.lock',
    'tools/gate_rules.py', 'tools/launch_gate.py', 'tools/launch_gate_c.py', 'tools/launch_gate_local.py',
    'tools/launch_gate_judge.py', 'tools/gate_workflow.py', 'tools/known_inputs.py', WORKFLOW,
    'tools/score_phase0.py', 'tools/tripo_generate.py',  # imported by engine/inlays.py and engine/tripo_cache.py
    'tools/bench_exam.py', 'tools/proof_run.py',         # by engine/bench/coarse_look.py and quick_check.py
)
INPUT_PATHS = (
    'analysis/benchmark', 'analysis/understanding', 'analysis/design_intent',
    'analysis/bench_complex/readings.json', 'analysis/bench_complex/judgments.json',
    'analysis/compare/answers.json', 'analysis/fine_detail/readings.json', 'analysis/phase0b/judge_key.json', 'analysis/phase0b/judgments.json',
    'analysis/launch_gate/sources.yaml', 'analysis/launch_gate/fresh_set.yaml',
    'analysis/launch_gate/fresh_readings.json', 'analysis/launch_gate/justified_declines.yaml',
    'analysis/launch_gate/known_inputs.json', 'analysis/launch_gate/judgments.json',
    'analysis/launch_gate/part_c/pairs.yaml', 'analysis/launch_gate/part_c/judgments.json',
    'analysis/launch_gate/part_c/render_judgments.json', 'analysis/launch_gate/part_c/ab_judgments.json',
    'analysis/launch_gate/part_c/house_reference.yaml',
)
ENGINE_PATHS = CODE_PATHS + INPUT_PATHS


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)


def engine_tree(rev: str = 'HEAD', paths: tuple[str, ...] = ENGINE_PATHS) -> str | None:
    """One hash over the git objects of `paths` at rev; None when rev, or one of the paths in it, is missing."""
    r = _git('rev-parse', *(f'{rev}:{p}' for p in paths))
    ids = r.stdout.split()
    if r.returncode or len(ids) != len(paths):
        return None
    return hashlib.sha256('\n'.join(ids).encode()).hexdigest()[:16]


@dataclass(frozen=True)
class RunIdentity:
    """Which run made a result, on which engine. Every result and every plan carries one."""
    nonce: str
    engine_sha: str
    engine_tree: str
    dirty: bool

    def as_dict(self) -> dict:
        return asdict(self)


def is_commit_id(rev) -> bool:
    """A full commit id. A branch, a tag or HEAD moves, so it can never say what was frozen."""
    return isinstance(rev, str) and re.fullmatch(r'[0-9a-f]{40}', rev) is not None


def has_commit(sha: str) -> bool:
    return _git('cat-file', '-e', f'{sha}^{{commit}}').returncode == 0


def fetch_commit(sha: str) -> None:
    _git('fetch', '--quiet', '--no-tags', f'https://github.com/{REPO}', sha)


def is_ancestor(rev: str) -> bool:
    return _git('merge-base', '--is-ancestor', rev, 'HEAD').returncode == 0


def new_nonce() -> str:
    return secrets.token_hex(8)


def uncommitted(paths: tuple[str, ...]) -> list[str]:
    """Changed, new and git-ignored files under `paths` (an ignored module is still imported), without bytecode."""
    status = _git('status', '--porcelain', '--ignored', '--untracked-files=all', '--', *paths)
    if status.returncode:
        raise RuntimeError(f'git status failed, cannot tell whether the engine is committed: {status.stderr.strip()}')
    return [line for line in status.stdout.splitlines() if '__pycache__' not in line]


def identity(nonce: str | None = None) -> RunIdentity:
    """This checkout's identity. dirty: a tracked or a new file under ENGINE_PATHS is not committed."""
    sha = _git('rev-parse', 'HEAD')
    tree = engine_tree()
    if sha.returncode or tree is None:
        raise RuntimeError(f'the launch gate needs a git checkout that has every ENGINE_PATHS entry: {sha.stderr.strip()}')
    return RunIdentity(nonce or new_nonce(), sha.stdout.strip(), tree, bool(uncommitted(ENGINE_PATHS)))


def mismatch(run: dict | None, expected: dict) -> str | None:
    """Why a result's `run` block is not from the expected run (None = it is). A result without one is not."""
    if not run:
        return 'the result does not say which run and engine made it'
    if run.get('nonce') != expected['nonce']:
        return f"the result is from another run ({run.get('nonce')}, this run is {expected['nonce']})"
    if run.get('engine_tree') != expected['engine_tree']:
        return (f"the result is from another engine ({run.get('engine_sha')}, this run tests "
                f"{expected['engine_sha']})")
    return None


def bound(result: dict, expected: dict) -> dict:
    """The result, or a `stale` one when it was not made by the expected run."""
    why = mismatch(result.get('run'), expected)
    return result if why is None else result | {'outcome': Outcome.STALE, 'reason': why}


def load_results(results_dir: Path, run: dict | None, allowed: tuple[Outcome, ...]) -> dict[str, dict]:
    """{id: result}. Every */result.json counts: several results of one design give its worst one, a result of
    another run is `stale`, and an outcome word outside `allowed` is `crashed`."""
    by_id: dict[str, list[dict]] = {}
    for f in sorted(Path(results_dir).glob('*/result.json')):
        r = checked(json.loads(f.read_text()), allowed)
        by_id.setdefault(r['id'], []).append(bound(r, run) if run else r)
    return {i: worst(rs) for i, rs in by_id.items()}


# ---------------------------------------------------------------------------------------------------------------
# How a job was run, and what a launch run needs
# ---------------------------------------------------------------------------------------------------------------
CAD_JOB = {'cad': True, 'cad_only': True}   # run_job arguments of the product's path: full CAD (ledger #59, #66)
LAUNCH_CONDITIONS = {'reading': 'anthropic', 'judge': 'anthropic', 'construction': 'cad', 'overrides': 'none'}
# engine settings that the environment can change without a commit (engine/render.py, engine/job.py)
OVERRIDE_PREFIXES = ('JOB_RENDER_', 'JEWELRY_HDRI', 'JEWELRY_STUDIO_HDRI', 'FINISH_')


def overrides() -> str:
    return ', '.join(sorted(k for k in os.environ if k.startswith(OVERRIDE_PREFIXES))) or 'none'


def job_conditions(vision: str, reading: str, job_kwargs: dict) -> tuple[dict, dict]:
    """(run_job arguments, the conditions a result records). A live run also uses the live photo-vs-CAD judge inside
    the CAD path; a job whose CAD judge is switched off or recorded is not a live one."""
    kw = dict(job_kwargs)
    if vision == 'anthropic' and kw.get('cad'):
        kw.setdefault('judge', 'anthropic')
    judge = vision if not kw.get('cad') or kw.get('judge') == vision else str(kw.get('judge', 'session') or 'none')
    construction = 'cad' if kw.get('cad') and kw.get('cad_only') else 'cad with a mesh fallback' if kw.get('cad') \
        else 'mesh'
    return kw, {'reading': reading, 'judge': judge, 'construction': construction,
                'overrides': overrides()}


def made_elsewhere() -> list[str]:
    """A report decides a launch only when the first attempt of the launch-gate workflow on main wrote it: elsewhere
    its inputs are files that anyone could have edited. One rule for in-session merges, branches and re-runs."""
    ref, attempt = os.environ.get('GITHUB_WORKFLOW_REF'), os.environ.get('GITHUB_RUN_ATTEMPT')
    if ref == f'{REPO}/{WORKFLOW}@refs/heads/main' and attempt == '1':
        return []
    return [f'evidence only: not written by the first attempt of {WORKFLOW} on main']


def run_problems(plan: dict, rows: list[dict], good: tuple[Outcome, ...] = (Outcome.PASS,)) -> list[str]:
    """Why this run cannot decide a launch even with zero failures; [] for a full, clean, live run."""
    run, out = plan.get('run') or {}, made_elsewhere()
    if not run:
        out.append('the plan does not say which run and engine it belongs to')
    if run.get('dirty') or any((r.get('run') or {}).get('dirty') for r in rows):
        out.append('uncommitted engine or gate files')
    if plan.get('only'):
        out.append(f"partial run: only {', '.join(plan['only'])}")
    for key, need in LAUNCH_CONDITIONS.items():
        got = [(r.get('conditions') or {}).get(key) for r in rows if r['outcome'] in good]
        n = sum(g != need for g in got)
        if n:
            used = ', '.join(sorted({str(g) for g in got if g != need}))
            out.append(f'{n} passed designs used {key} = {used} (a launch run needs {need})')
    return out + list(plan.get('incomplete') or [])


def timed_outcome(outcome: Outcome, job_seconds: float, tripo_seconds: float | None) -> tuple[Outcome, dict]:
    """The one-hour limit on a delivered design: the measured job plus the generation of its cached mesh. A pass stays
    one only when both times are real and their sum is inside the limit."""
    tripo = float(TRIPO_ALLOWANCE_SECONDS if tripo_seconds is None else tripo_seconds)
    total = float(job_seconds) + tripo
    times = {'job_seconds': round(job_seconds, 1), 'tripo_seconds': tripo, 'total_seconds': round(total, 1),
             'limit_seconds': LIMIT_SECONDS}
    in_time = all(math.isfinite(s) and s > 0 for s in (job_seconds, tripo)) and total <= LIMIT_SECONDS
    return outcome if outcome != Outcome.PASS or in_time else Outcome.OVER_TIME, times


# ---------------------------------------------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------------------------------------------
def fresh_dir(path: Path, made_by: tuple[str, ...]) -> Path:
    """An empty output folder. One left by an earlier run (it holds one of the `made_by` names) is deleted first; a
    folder with other content is refused, so a wrong --out never deletes someone's files."""
    if path.exists():
        names = {p.name for p in path.iterdir()}
        if names and not names & set(made_by):
            raise SystemExit(f'{path} is not empty and is not a launch-gate output folder: choose another --out')
        shutil.rmtree(path)
    path.mkdir(parents=True)
    return path


def write_json(path: Path, data) -> None:
    """Atomic: a reader, or a killed writer, never leaves half a result behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    tmp.write_text(json.dumps(data, indent=1, default=str))
    os.replace(tmp, path)


def file_sha256(path: Path) -> str:
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def is_sha256(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def input_problem(source: dict, folder: Path) -> str | None:
    """Why the mesh and the photo in `folder` are not the ones the committed plan names (None = they are)."""
    for kind in ('glb', 'photo'):
        want, f = source.get(f'{kind}_sha256'), folder / source[kind]
        if not is_sha256(want):
            return f'{f.name}: the plan has no {kind}_sha256 of 64 hex digits'
        if not f.exists():
            return f'cached {f.name} missing in {folder}'
        got = file_sha256(f)
        if got != want:
            return f'{f.name} is another file than the plan names (sha256 {got[:12]}, expected {want[:12]})'
    return None


def is_live(judge: str | None) -> bool:
    """Whether a judge or reader name is the API provider of the launch run, not a recording or a session."""
    return (judge or '').startswith(('anthropic:', 'anthropic-v3:'))
