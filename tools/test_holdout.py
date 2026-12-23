"""H1-H7 are never blind again, a set is revealed once, and nothing measured from a sealed file sits in the engine.
Run: uv run python test_holdout.py"""
import json
import subprocess
import tempfile
from pathlib import Path

import gate_rules as GR
import holdout as H
from score_phase0 import TARGET


def refused(f, *a) -> str:
    try:
        f(*a)
    except SystemExit as e:
        return str(e)
    raise AssertionError(f'{f.__name__}{a} must be refused')


def test_spent_designs_are_not_blind():
    for i in GR.HOLDOUT_IDS:
        assert 'not blind' in refused(H.require_blind, [i])
    H.require_blind(['K1', 'K2'])


def test_a_set_is_revealed_once():
    committed = H.REVEALS
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=GR.ROOT, check=True, capture_output=True, text=True).stdout.strip()
    with tempfile.TemporaryDirectory() as tmp:
        H.REVEALS = Path(tmp) / 'reveals.json'
        H.REVEALS.write_text(committed.read_text())
        archive = Path(tmp) / 'sealed.zip'
        archive.write_bytes(b'sealed')
        try:
            assert 'not a commit' in refused(H.reveal, 'S2', ['K1'], archive, 'f' * 40)
            assert 'not blind' in refused(H.reveal, 'S2', ['K1', 'H1'], archive, head)
            row = H.reveal('S2', ['K1', 'K2'], archive, head)
            assert row['archive_sha256'] == GR.file_sha256(archive) and row['engine_sha'] == head
            assert 'not blind' in refused(H.reveal, 'S3', ['K2'], archive, head)
            assert 'revealed already' in refused(H.reveal, 'S2', ['K3'], archive, head)
        finally:
            H.REVEALS = committed
    assert len(json.loads(committed.read_text())['reveals']) == 1


def test_no_rule_names_a_sealed_file():
    for name in TARGET.values():
        hits = subprocess.run(['git', 'grep', '-lF', name, '--', 'engine', 'knowledge'], cwd=GR.ROOT, capture_output=True,
                              text=True).stdout.split()
        assert not hits, f'{name}: {hits}'
    assert not (GR.ROOT / 'knowledge' / 'design_grammar' / 'holdout_rings.json').exists()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print('test_holdout: OK')
