"""The regression suite on its release (`regression-suite`: one <id>.zip per item, suite.json = the index of all items).
Three workflows add to it; each does so through `publish`, in one job of the concurrency group regression-suite-write.

    uv run python tools/regression_release.py plan                            # the item ids, for the job matrix
    uv run python tools/regression_release.py publish --suite items           # add the item folders under `items`
    uv run python tools/regression_release.py merge --results dl --ids '[…]' --out reg   # one report of the item jobs
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
import regression as R  # noqa: E402

INDEX = 'suite.json'


def gh(*args: str) -> str:
    return subprocess.run(['gh', *args], check=True, capture_output=True, text=True).stdout


def item_ids(assets: list[str], index: dict) -> list[str]:
    """Every item of the suite. An item the index names without its zip is an error: the suite must never shrink."""
    ids = sorted(a.removesuffix('.zip') for a in assets if a.endswith('.zip'))
    lost = sorted({i['id'] for i in index['items']} - set(ids))
    if lost:
        raise SystemExit(f'{R.RELEASE}: {INDEX} lists items without a zip: {", ".join(lost)}')
    return ids


def merged_index(old: dict, new: dict) -> dict:
    ids = {i['id'] for i in new['items']}
    return {'release': R.RELEASE, 'items': [i for i in old['items'] if i['id'] not in ids] + new['items']}


def merged_results(results: Path, ids: list[str]) -> dict:
    """One result per planned item; an item job that left none counts as regressed (its files were not delivered)."""
    parts = [json.loads(f.read_text()) for f in sorted(results.rglob('results.json'))]
    rows = {r['id']: r for part in parts for r in part['results']}
    lost = {'design': None, 'baseline': 'unknown', 'status': 'no result', 'outcome': 'regressed',
            'failing': ['the item job left no result'], 'attempts': 0, 'vision': 'none'}
    rows = [rows.get(i, {'id': i} | lost) for i in ids]
    counts = {k: sum(r['outcome'] == k for r in rows) for k in ('ok', 'fixed', 'still_failing', 'regressed')}
    return {'summary': {'items': len(rows), **counts}, 'results': rows, 'engine_sha': os.environ.get('GITHUB_SHA'),
            'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}


def assets() -> list[str]:
    return [a['name'] for a in json.loads(gh('release', 'view', R.RELEASE, '--json', 'assets'))['assets']]


def index(names: list[str], tmp: Path) -> dict:
    if INDEX not in names:
        return {'items': []}
    gh('release', 'download', R.RELEASE, '-p', INDEX, '-D', str(tmp), '--clobber')
    return json.loads((tmp / INDEX).read_text())


def publish(suite: Path) -> int:
    if not R.load_items(suite):
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        new_index = R.pack(suite, Path(tmp) / 'new')
        merged = merged_index(index(assets(), Path(tmp)), json.loads(new_index.read_text()))
        new_index.write_text(json.dumps(merged, indent=1))
        zips = sorted(str(z) for z in new_index.parent.glob('*.zip'))
        gh('release', 'upload', R.RELEASE, *zips, str(new_index), '--clobber')
    return len(zips)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('plan')
    p = sub.add_parser('publish')
    p.add_argument('--suite', required=True, type=Path)
    m = sub.add_parser('merge')
    m.add_argument('--results', required=True, type=Path)
    m.add_argument('--ids', required=True, type=json.loads)
    m.add_argument('--out', required=True, type=Path)
    a = ap.parse_args(argv)
    if a.cmd == 'plan':
        with tempfile.TemporaryDirectory() as tmp:
            names = assets()
            print(json.dumps(item_ids(names, index(names, Path(tmp)))))
    elif a.cmd == 'publish':
        print(f'{publish(a.suite)} items published on {R.RELEASE}')
    else:
        res = merged_results(a.results, a.ids)
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / 'results.json').write_text(json.dumps(res, indent=1))
        (a.out / 'issues.json').write_text(json.dumps(R.follow_up_issues(res), indent=1))
        (a.out / 'RESULTS.md').write_text(R.results_table(res))
        return 1 if res['summary']['regressed'] else 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
