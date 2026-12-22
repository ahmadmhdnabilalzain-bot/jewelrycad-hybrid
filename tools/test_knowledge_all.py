"""Every knowledge folder's own check passes, and none is forgotten. Run: uv run python test_knowledge_all.py"""
import subprocess
import sys
from pathlib import Path

EXPERT = Path(__file__).resolve().parents[1] / 'knowledge' / 'expert'
CHECKS = ('bench_setting/check_rules.py', 'cad_workflow/check_recipes.py', 'design_vocabulary/check_vocabulary.py',
          'gems_settings/check_tables.py', 'gold_production/validate.py', 'metals_casting/validate.py',
          'sizing_findings/check_sizing_findings.py')
CHECKED_BY_THE_ENGINE = {'stone_types'}     # engine/test_stone_policy.py reads every rule

if __name__ == '__main__':
    folders = {p.name for p in EXPERT.iterdir() if p.is_dir() and not p.name.startswith(('.', '_'))}
    unchecked = folders - {c.split('/')[0] for c in CHECKS} - CHECKED_BY_THE_ENGINE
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
