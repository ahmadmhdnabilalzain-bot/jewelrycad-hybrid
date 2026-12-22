"""The launch decision, from what GitHub itself says about one run of the launch-gate workflow.

A report on disk is only text someone could edit. So `final` reads the reports from the artifacts of one run of
.github/workflows/launch-gate.yml, and says PASS only when each of these is proven: the run was the first attempt, on
main, and ended well; both reports say PASS for the engine of its commit; and every other run of the workflow either
tested another engine or did not fail. What cannot be proven is a reason, never skipped. Read-only calls (gh CLI).
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import gate_rules as GR

REPORTS = {'A and B': ('launch-gate-report', 'launch_gate.json'), 'C': ('launch-gate-c-report', 'part_c.json')}
PAGE = 100
DEVELOPMENT_TITLE = 'launch-gate development'  # the workflow's run-name, with its input `mode`
# failures that no judge decides: in a development run only these count, its judges are recordings
JUDGE_FREE_FAILURES = (GR.Outcome.CRASHED, GR.Outcome.NO_OUTPUT, GR.Outcome.BAD_DELIVERY, GR.Outcome.OVER_TIME)


def _api(path: str):
    r = subprocess.run(['gh', 'api', f'repos/{GR.REPO}/{path}'], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'GitHub did not answer for {path}: {r.stderr.strip()}')
    return json.loads(r.stdout)


def pages(path: str, key: str | None = None, api=_api) -> list[dict]:
    """Every row of a paged GitHub list (`key`: the field that holds the rows)."""
    rows, page = [], 1
    while True:
        answer = api(f'{path}?per_page={PAGE}&page={page}')
        got = answer[key] if key else answer
        rows += got
        if len(got) < PAGE:
            break
        page += 1
    if key and len({r['id'] for r in rows}) < answer['total_count']:
        raise SystemExit(f"{path}: GitHub listed {len(rows)} of {answer['total_count']}")
    return rows


def run_info(run_id: str) -> dict:
    return _api(f'actions/runs/{int(run_id)}')


def gate_runs() -> list[dict]:
    return pages(f'actions/workflows/{Path(GR.WORKFLOW).name}/runs', 'workflow_runs')


def tree_of(sha: str) -> str | None:
    """The engine tree of a run's commit ('older engine' when that commit has no such gate); None = unknown."""
    if not GR.is_commit_id(sha):
        return None
    if not GR.has_commit(sha):  # a run on a branch that was deleted since: GitHub still has the commit
        GR.fetch_commit(sha)
    return (GR.engine_tree(sha) or 'older engine') if GR.has_commit(sha) else None


def read_report(run_id: str, part: str) -> dict | None:
    """The report of `part` in the run's artifacts; None only when GitHub lists no such artifact."""
    artifact, name = REPORTS[part]
    listed = pages(f'actions/runs/{int(run_id)}/artifacts', 'artifacts')
    if not any(a['name'] == artifact and not a['expired'] for a in listed):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(['gh', 'run', 'download', str(int(run_id)), '-R', GR.REPO, '-n', artifact, '-D', tmp],
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f'run {run_id}: {artifact} could not be downloaded: {r.stderr.strip()}')
        return json.loads((Path(tmp) / name).read_text())


def other_run_reasons(info: dict, engine_tree: str, tree=tree_of, read=read_report) -> list[str]:
    """Why another run of the workflow stands against a PASS of this engine. Starting again until it is lucky is no pass."""
    name, its_tree = f"run {info['id']}", tree(info['head_sha'])
    if its_tree is None:
        return [f"{name}: its commit {info['head_sha']} cannot be read, so it may have tested this engine"]
    if its_tree != engine_tree:
        return []
    if info['display_title'] == DEVELOPMENT_TITLE:
        rows = [r for part in REPORTS for r in (read(str(info['id']), part) or {}).get('results', [])]
        broken = [f"{r['id']} {r['outcome']}" for r in rows if r['outcome'] in JUDGE_FREE_FAILURES]
        return [f"{name}, a development run of the same engine: {', '.join(broken)}"] if broken else []
    if info['run_attempt'] != 1:
        return [f"{name} of the same engine was re-run (attempt {info['run_attempt']}), which can hide a failure"]
    if info['status'] != 'completed':
        return [f'{name} of the same engine is still {info["status"]}']
    verdicts = {part: (read(str(info['id']), part) or {}).get('verdict') for part in REPORTS}
    return [f'{name} of the same engine, parts {part}: {v or "no report"}' for part, v in verdicts.items()
            if v not in (GR.Verdict.PASS, GR.Verdict.INCOMPLETE)]


def final(run_id: str, info=run_info, runs=gate_runs, tree=tree_of, read=read_report) -> dict:
    """The launch decision for parts A, B and C."""
    run = info(run_id)
    engine = tree(run['head_sha'])
    need = {'path': GR.WORKFLOW, 'head_branch': 'main', 'run_attempt': 1, 'conclusion': 'success'}
    reasons = [f'run {run_id}: {k} is {run.get(k)}, a launch needs {v}' for k, v in need.items() if run.get(k) != v]
    if engine != GR.engine_tree():
        reasons.append(f"run {run_id} tested {run['head_sha']}, not the engine of this checkout")
    verdicts = {}
    for part in REPORTS:
        report = read(run_id, part) or {}
        verdicts[part] = report.get('verdict')
        if verdicts[part] != GR.Verdict.PASS:
            reasons.append(f'parts {part}: {verdicts[part] or "no report"}')
        elif (report.get('run') or {}).get('engine_tree') != engine:
            reasons.append(f'parts {part}: the report is about another engine')
    for other in runs():
        if other['id'] != run['id'] and engine:
            reasons += other_run_reasons(other, engine, tree, read)
    return {'verdict': GR.verdict(int(GR.Verdict.FAIL in verdicts.values()), reasons), 'reasons': reasons}
