"""What GitHub itself says about a launch-gate workflow run, so that a launch never rests on a file someone could edit.

A report, a bundle or a judgment file on disk is only text. A PASS therefore counts only when it is read from the
artifact of a run of .github/workflows/launch-gate.yml, on main, first attempt, on the tested engine; and only when no
earlier run of that same engine failed. Read-only GitHub calls (gh CLI, `actions: read`).
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import gate_rules as GR

REPO = 'ahmadmhdnabilalzain-bot/jewelrycad-hybrid'
WORKFLOW = '.github/workflows/launch-gate.yml'
REPORTS = {'ab': ('launch-gate-report', 'launch_gate.json'), 'c': ('launch-gate-c-report', 'part_c.json')}
JUDGMENTS_ARTIFACT = 'launch-gate-c-judgments'
JUDGMENT_FILES = ('judgments.json', 'render_judgments.json', 'ab_judgments.json')


def _api(path: str) -> dict:
    r = subprocess.run(['gh', 'api', f'repos/{REPO}/{path}'], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'GitHub did not answer for {path}: {r.stderr.strip()}')
    return json.loads(r.stdout)


def run_info(run_id: str) -> dict:
    return _api(f'actions/runs/{int(run_id)}')


def gate_runs() -> list[dict]:
    """The latest 100 runs of the launch-gate workflow, newest first."""
    return _api(f'actions/workflows/{Path(WORKFLOW).name}/runs?per_page=100')['workflow_runs']


def download(run_id: str, artifact: str, dest: Path) -> Path | None:
    """The artifact of that run in `dest`; None when the run has none (it died, or the artifact expired)."""
    r = subprocess.run(['gh', 'run', 'download', str(int(run_id)), '-R', REPO, '-n', artifact, '-D', str(dest)],
                       capture_output=True, text=True)
    return dest if r.returncode == 0 else None


def run_problems(info: dict, engine_tree: str | None, finished: bool) -> list[str]:
    """Why a run cannot carry a launch decision for this engine; [] when it can. `finished`: it must have ended well."""
    name = f"run {info.get('id')}"
    out = []
    if info.get('path') != WORKFLOW:
        out.append(f"{name} is a run of {info.get('path')}, not of {WORKFLOW}")
    if info.get('head_branch') != 'main':
        out.append(f"{name} ran on {info.get('head_branch')}, not on main")
    if info.get('run_attempt') != 1:
        out.append(f"{name} was re-run (attempt {info.get('run_attempt')}): a re-run can replace a failed job")
    if not engine_tree or GR.engine_tree(info.get('head_sha') or '') != engine_tree:
        out.append(f"{name} tested another engine ({info.get('head_sha')})")
    if finished and info.get('conclusion') != 'success':
        out.append(f"{name} ended {info.get('conclusion') or info.get('status')}")
    return out


def read_report(run_id: str, part: str) -> dict | None:
    artifact, name = REPORTS[part]
    with tempfile.TemporaryDirectory() as tmp:
        folder = download(run_id, artifact, Path(tmp))
        return json.loads((folder / name).read_text()) if folder and (folder / name).exists() else None


def earlier_failures(engine_tree: str, runs: list[dict], used: set[str], read=read_report) -> list[str]:
    """Other finished runs of this engine that failed, or left no report to show that they did not. Starting the gate
    again until it is lucky is not a pass."""
    out = []
    for info in runs:
        rid = str(info['id'])
        if rid in used or info.get('status') != 'completed' or GR.engine_tree(info['head_sha']) != engine_tree:
            continue
        verdicts = {p: (read(rid, p) or {}).get('verdict') for p in REPORTS}
        if GR.Verdict.FAIL in verdicts.values():
            out.append(f'run {rid} of the same engine says FAIL')
        elif not any(verdicts.values()) and info.get('conclusion') != 'cancelled':
            out.append(f'run {rid} of the same engine ended {info.get("conclusion")} without a report')
    return out


def judgments_of(run_id: str, dest: Path) -> tuple[Path, dict]:
    """(the three judgment files of the judge job of that run, the record the part C report keeps about them)."""
    info = run_info(run_id)
    folder = download(run_id, JUDGMENTS_ARTIFACT, dest)
    if folder is None:
        raise SystemExit(f'run {run_id} has no artifact {JUDGMENTS_ARTIFACT}')
    return folder, {'run_id': str(run_id), 'head_sha': info.get('head_sha'), 'info': {
        k: info.get(k) for k in ('id', 'path', 'head_branch', 'head_sha', 'run_attempt', 'conclusion', 'status')}}


def final(ab_run: str, c_run: str, info=run_info, read=read_report, runs=gate_runs) -> dict:
    """The launch decision for parts A, B and C, from the runs themselves."""
    reports = {'ab': read(ab_run, 'ab'), 'c': read(c_run, 'c')}
    verdicts = {p: (r or {}).get('verdict') for p, r in reports.items()}
    trees = {((r or {}).get('run') or {}).get('engine_tree') for r in reports.values()}
    reasons = [f'part {"A/B" if p == "ab" else "C"}: {v or "no report"}' for p, v in verdicts.items()
               if v != GR.Verdict.PASS]
    tree = trees.pop() if len(trees) == 1 else None
    if tree is None:
        reasons.append('the reports are not of one engine')
    for rid in dict.fromkeys((str(ab_run), str(c_run))):
        reasons += run_problems(info(rid), tree, finished=True)
    if tree:
        reasons += earlier_failures(tree, runs(), {str(ab_run), str(c_run)}, read)
    return {'verdict': GR.verdict(int(GR.Verdict.FAIL in verdicts.values()), reasons), 'reasons': reasons}
