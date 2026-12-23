"""Run: uv run python tools/test_knowledge_agrees.py (the knowledge pages say what the code builds)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import seats  # noqa: E402

TOOLS = yaml.safe_load((ROOT / 'knowledge/expert/cad_workflow/tools.yaml').read_text())


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding='utf-8')


def test_one_pave_gap():
    """TD-12: the gap a new field is laid with is the one the engine builds."""
    gap = seats.RULES['pave_gap']
    surface = TOOLS['ops']['gem_on_surface']['params']['gap']['value']
    assert surface == gap, (surface, gap)
    for rel in ('knowledge/expert/cad_workflow/README.md', 'knowledge/expert/cad_workflow/tools.yaml'):
        assert 'new layouts **0.10**' not in read(rel) and 'new layouts use 0.10' not in read(rel), rel
        assert '= 0.10 for new layouts' not in read(rel), rel


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
