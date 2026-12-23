"""Which holdout designs may still be called blind (analysis/BLIND_HOLDOUT.md).

A set is blind once: from the day it is sealed until its first reveal. `reveal` refuses a spent set and writes the
reveal to analysis/holdout_reveals.json BEFORE the designer files are opened; commit that file.

    uv run python tools/holdout.py reveal --set S2 --ids K1,K2 --archive sealed.zip --engine <frozen commit>
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate_rules as GR  # noqa: E402

REVEALS = GR.ROOT / 'analysis' / 'holdout_reveals.json'


def spent(ids) -> dict[str, str]:
    """{id: why} for the ids whose designer file development has already seen."""
    return {i: f"set {r['set']} was revealed on {r['date']}: {r['why']}"
            for r in json.loads(REVEALS.read_text())['reveals'] for i in r['ids'] if i in set(ids)}


def require_blind(ids) -> None:
    used = spent(ids)
    if used:
        raise SystemExit('not blind: ' + '; '.join(f'{i} ({why})' for i, why in sorted(used.items())))


def reveal(set_name: str, ids: list[str], archive: Path, engine_sha: str) -> dict:
    """Record the one reveal of a sealed set, bound to the frozen engine commit and the exact archive."""
    require_blind(ids)
    if not GR.has_commit(engine_sha):
        raise SystemExit(f'{engine_sha}: the frozen engine is not a commit of this repository')
    ledger = json.loads(REVEALS.read_text())
    if set_name in {r['set'] for r in ledger['reveals']}:
        raise SystemExit(f'not blind: set {set_name} has been revealed already')
    row = {'set': set_name, 'ids': ids, 'date': datetime.now(timezone.utc).date().isoformat(), 'engine_sha': engine_sha,
           'archive_sha256': GR.file_sha256(archive), 'why': 'the blind test of this engine commit'}
    ledger['reveals'].append(row)
    GR.write_json(REVEALS, ledger)
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=('reveal',))
    ap.add_argument('--set', required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--archive', required=True, type=Path)
    ap.add_argument('--engine', required=True)
    a = ap.parse_args(argv)
    print(json.dumps(reveal(a.set, [i for i in a.ids.split(',') if i], a.archive, a.engine), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
