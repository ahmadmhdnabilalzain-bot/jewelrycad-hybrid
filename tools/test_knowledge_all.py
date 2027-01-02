"""Every knowledge folder's own check passes, and none is forgotten. Run: uv run python test_knowledge_all.py"""
import subprocess
import sys
from pathlib import Path

EXPERT = Path(__file__).resolve().parents[1] / 'knowledge' / 'expert'
CHECKS = ('bench_setting/check_rules.py', 'cad_workflow/check_recipes.py', 'design_vocabulary/check_vocabulary.py',
          'gems_settings/check_tables.py', 'gold_production/validate.py', 'metals_casting/validate.py',
          'sizing_findings/check_sizing_findings.py')
CHECKED_BY_THE_ENGINE = {'stone_types'}     # engine/test_stone_policy.py reads every rule
CHECKED_BY_THE_TOOLS = {'workshop_process'}     # tools/test_workshop_steps.py reads every step

if __name__ == '__main__':
    folders = {p.name for p in EXPERT.iterdir() if p.is_dir() and not p.name.startswith(('.', '_'))}
    unchecked = folders - {c.split('/')[0] for c in CHECKS} - CHECKED_BY_THE_ENGINE - CHECKED_BY_THE_TOOLS
    assert not unchecked, f'knowledge folders without a check: {sorted(unchecked)}'
    failed = []
    for check in CHECKS:
        script = EXPERT / check
        run = subprocess.run([sys.executable, script.name], cwd=script.parent, capture_output=True, text=True)
        print(f"{'ok  ' if run.returncode == 0 else 'FAIL'} {check}")
        if run.returncode:
            failed.append(check)
            print(run.stdout + run.stderr)
    assert not failed, failed

    # CS-15: a printer limit cited from another machine's row, or from another build of it, is refused
    sys.path.insert(0, str(EXPERT / 'gold_production'))
    from validate import check_printers
    rows = {'printer.other_x.layer': {'value_min': '', 'value_max': ''},
            'printer.mine.xy': {'value_min': '62', 'value_max': '62'}}
    mine = {'xy_um': 65, 'rows': ['printer.other_x.layer', 'printer.mine.xy']}
    assert len(check_printers({'mine': mine}, rows)) == 2, check_printers({'mine': mine}, rows)
    told = {**mine, 'xy_um': 62, 'note': 'layer from printer.other_x.layer'}
    assert not check_printers({'mine': told}, rows)
    print('ok   check_printers')
