#!/usr/bin/env python3
"""The mends of TD-09, TD-10 and TD-11 are words in pages: these hold them. Run: python tools/test_docs_current.py"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding='utf-8')


def test_the_readme_is_a_short_page_whose_links_and_secrets_are_true():
    text = read('README.md')
    assert len(text.splitlines()) <= 80, 'TD-10: the README is the short newcomer page'
    for link in re.findall(r'\]\((?!https?:|#)([^)#]+)', text):
        assert (ROOT / link).exists(), f'the README points at {link}, which is not there'
    for secret in set(re.findall(r'secrets\.(\w+)', read('.github/workflows/engine.yml'))) - {'GITHUB_TOKEN'}:
        assert secret in text, f'engine.yml needs {secret} and the README does not say so'


def test_the_rules_send_a_session_to_the_branch_the_handover_names():
    assert re.search(r'The one branch that counts: `claude/[\w-]+`', read('HANDOVER.md')), 'TD-09'
    rules = read('analysis/proof_plan/RULES.md')
    assert 'named at the top of [HANDOVER.md]' in rules, 'TD-09: one place names the branch'
    assert not re.search(r'`claude/[\w-]+-[a-z0-9]{6}`', rules), 'TD-09: the rules name a branch of their own'


def test_the_superseded_pages_say_so_at_the_top():
    for page in ('PLAN.md', 'CHECKPOINT.md'):
        head = ' '.join(read(page).splitlines()[:4])
        assert re.search(r'Superseded|History', head), f'TD-11: {page} reads as current'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
