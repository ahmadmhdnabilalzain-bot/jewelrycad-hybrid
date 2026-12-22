"""The workflows (.github/workflows): the known set, started by hand only, on GitHub's own runners, with pinned actions,
least permissions and no input inside a shell line. Run: uv run python test_workflows.py"""
import re
import shutil
import subprocess
from pathlib import Path

import gate_workflow
import yaml

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / '.github' / 'workflows'
NAMES = {'ci', 'engine', 'field-report', 'judge', 'launch-gate', 'regression', 'render', 'tripo'}
ELSEWHERE = {'engine'}       # belongs to the web contract; its own rules are tested there
FLOWS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted(FOLDER.glob('*.y*ml'))}
OURS = {n: w for n, w in FLOWS.items() if n not in ELSEWHERE}
JOBS = [(f'{n}.{j}', job) for n, w in OURS.items() for j, job in w['jobs'].items()]
STEPS = [(name, s) for name, job in JOBS for s in job['steps']]


def test_the_set():
    assert set(FLOWS) == NAMES, f'unexpected or missing: {set(FLOWS) ^ NAMES}'
    assert all(w['name'] == n for n, w in FLOWS.items())


def test_started_by_hand_only():
    for n, w in FLOWS.items():
        assert set(w[True]) == {'workflow_dispatch'}, f'{n}: only workflow_dispatch (ledger #63)'  # YAML reads `on` as True


def test_runners_and_limits():
    for name, job in JOBS:
        assert job['runs-on'] == 'ubuntu-latest', f'{name}: GitHub-hosted runners only (ledger #68)'
        assert job.get('timeout-minutes', 999) <= 240, f'{name}: needs a timeout'
    assert all('concurrency' in w for w in OURS.values())


def test_least_permissions():
    for n, w in OURS.items():
        assert w['permissions'] == {'contents': 'read'}, f'{n}: writing is given to the job that publishes'
    matrix_writers = [name for name, job in JOBS if 'strategy' in job and 'write' in (job.get('permissions') or {}).values()]
    assert not matrix_writers, matrix_writers


def test_actions_are_pinned():
    for name, step in STEPS:
        if 'uses' in step:
            assert re.fullmatch(r'[\w./-]+@[0-9a-f]{40}', step['uses']), f"{name}: {step['uses']}"
        if step.get('uses', '').startswith('actions/checkout@'):
            assert step['with']['persist-credentials'] is False, name


def test_no_input_in_a_shell_line():
    for name, step in STEPS:
        assert '${{' not in step.get('run', ''), f"{name}: pass it through env: {step['run'][:80]}"


def test_shell_lines_parse_and_their_files_exist():
    for name, step in STEPS:
        run = step.get('run', '')
        done = subprocess.run(['bash', '-n'], input=run, text=True, capture_output=True)
        assert not done.returncode, f'{name}: {done.stderr}'
        for path in re.findall(r'(?:python3?|bash)\s+((?:tools|engine|analysis|render)/[\w./-]+)', run):
            assert (ROOT / path).is_file(), f'{name}: {path} does not exist'
        assert 'launch_gate/RUN' not in run, f'{name}: a run is described by its inputs, not by a committed file'
    for script in (ROOT / 'tools').glob('*.sh'):
        assert not subprocess.run(['bash', '-n', str(script)]).returncode, script


def test_renders_have_blender():
    for name in ('launch-gate.design', 'launch-gate.c_pair', 'launch-gate.c_score', 'regression.item',
                 'render.render'):
        runs = [s.get('run', '') for s in dict(JOBS)[name]['steps']]
        assert any('render/setup.sh' in r for r in runs), f'{name} renders: it needs Blender'


def test_one_writer_and_one_spender():
    writers = {name for name, step in STEPS if 'regression_release.py publish' in step.get('run', '')
               or 'upload regression-suite' in step.get('run', '')}
    assert writers == {'launch-gate.publish', 'regression.report'}
    assert all(dict(JOBS)[n]['concurrency']['group'] == 'regression-suite-write' for n in writers)
    spenders = {name.split('.')[0] for name, step in STEPS if 'TRIPO_API_KEY' in (step.get('env') or {})}
    assert spenders == {'tripo'} and OURS['tripo']['concurrency'] == {'group': 'tripo-paid', 'cancel-in-progress': False}


def test_a_casting_report_publishes_nothing():
    steps = [s for name, s in STEPS if name.startswith('field-report.')]
    assert not any('upload-artifact' in s.get('uses', '') or 'cache' in s.get('uses', '') for s in steps)
    said = '\n'.join(s.get('run', '') for s in steps)
    assert not re.search(r'STEP_SUMMARY|release|--suite|--out|\bcat\b', said), "a customer's file or measurement would be public"


def test_only_a_launch_run_uses_up_the_fresh_set():
    gate = OURS['launch-gate']
    assert gate['run-name'] == 'launch-gate ${{ inputs.mode }}' and gate_workflow.DEVELOPMENT_TITLE == 'launch-gate development'
    jobs = gate['jobs']
    assert jobs['mark_fresh_set']['if'] == "needs.plan.outputs.fresh == 'true'"
    plan = next(s for s in jobs['plan']['steps'] if s.get('id') == 'plan')
    assert plan['env']['DEVELOPMENT'] == "${{ inputs.mode == 'development' && '--development' || '' }}"
    assert '--nonce "$nonce" $DEVELOPMENT' in plan['run']
    # no design starts when the marking failed; a run without fresh designs skips it
    assert "contains(fromJSON('[\"success\", \"skipped\"]'), needs.mark_fresh_set.result)" in jobs['design']['if']


def test_the_gate_run_has_both_reports():
    jobs = OURS['launch-gate']['jobs']
    uploads = [s['with']['name'] for s in jobs['report']['steps'] if 'upload-artifact' in s.get('uses', '')]
    assert uploads == [artifact for artifact, _ in gate_workflow.REPORTS.values()]
    assert set(jobs['report']['needs']) == set(jobs) - {'report', 'publish', 'mark_fresh_set'}
    assert '--judgments' in str(jobs['report']['steps']) and set(OURS['launch-gate'][True]['workflow_dispatch']['inputs']) == \
        {'mode', 'only'}, 'there is no way to run one part alone'


if __name__ == '__main__':
    assert shutil.which('bash')
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print(f'test_workflows: OK ({len(FLOWS)} workflows, {len(JOBS)} jobs)')
