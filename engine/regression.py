"""The learning loop (founder ledger #49): every hard customer job becomes a regression test.

A job that needed a retry, or escalated (internal, ledger #50), is saved by engine/retry.py as one item:

    <suite>/<id>/item.json        photo hash, order, first and final failing checks, strategies tried, statuses
    <suite>/<id>/photo.<ext>      the customer's photo
    <suite>/<id>/<sha12>.glb      the cached Tripo mesh(es): re-runs never call Tripo
    <suite>/<id>/job_report.json  the guarded job report (every attempt, every check, every reason)
    <suite>/<id>/judgment.json    the recorded vision judgment, when the job was judged from recordings

The suite lives on the release `regression-suite` (one <id>.zip per item + suite.json) and is listed in
analysis/REGRESSION_SUITE.md. `.github/workflows/regression.yml` re-runs every item on GitHub Actions on every engine
change, for free (cached meshes, max 0 Tripo calls), and opens a `follow-up` issue for each item that fails.

usage:
    uv run python engine/regression.py run   --suite regression/items --out regression/results [--vision recorded]
    uv run python engine/regression.py pack  --suite regression/items --out regression/release
    uv run python engine/regression.py table --index regression/release/suite.json
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))

SUITE = Path(os.environ.get('REGRESSION_SUITE_DIR') or ROOT / 'regression' / 'items')
RELEASE = 'regression-suite'


def _sha(path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def item_id(photo_sha: str, order: dict) -> str:
    o = hashlib.sha256(json.dumps(order, sort_keys=True, default=str).encode()).hexdigest()[:6]
    return f'{photo_sha[:12]}-{o}'


def record(job_dir, report: dict, photo, glbs=(), judgment=None, suite=None) -> str:
    """Save a hard job as a regression item (idempotent: the same photo + order overwrites its item)."""
    suite = Path(suite or SUITE)
    photo = Path(photo)
    psha = report.get('photo_sha256') or _sha(photo)
    iid = item_id(psha, report.get('order', {}))
    d = suite / iid
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(photo, d / f'photo{photo.suffix.lower() or ".png"}')
    old = json.loads((d / 'item.json').read_text()) if (d / 'item.json').exists() else {}
    meshes = list(old.get('meshes', []))  # a re-recorded item keeps the meshes it already has
    for g in glbs:
        g = Path(g)
        if g.exists():
            name = f'{_sha(g)[:12]}.glb'
            if not (d / name).exists():
                shutil.copy(g, d / name)
            if name not in meshes:
                meshes.append(name)
    attempts = [a for a in report.get('attempts', []) if a.get('verify')]
    (d / 'job_report.json').write_text(json.dumps(report, indent=1, default=str))
    if judgment is not None:
        (d / 'judgment.json').write_text(json.dumps({'judgments': {iid: judgment}}, indent=1))
    item = {'id': iid, 'photo_sha256': psha, 'photo': f'photo{photo.suffix.lower() or ".png"}',
            'design': report.get('design'), 'order': report.get('order', {}),
            'job_kwargs': report.get('job_kwargs', {}), 'meshes': meshes,
            'tripo_cache_keys': [x.get('cache_key') for x in (report.get('tripo') or {}).get('log', [])],
            'status': report.get('status'), 'attempts': len(report.get('attempts', [])),
            'strategies': [a['strategy'] for a in report.get('attempts', [])[1:]],
            'failing_first': attempts[0]['verify']['failing'] if attempts else [],
            'failing_final': report.get('failing', []) if report.get('status') != 'delivered' else [],
            'judged_from_recording': (d / 'judgment.json').exists(),
            'recorded_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    (d / 'item.json').write_text(json.dumps(item, indent=1))
    return iid


def load_items(suite) -> list[dict]:
    return [json.loads(p.read_text()) | {'_dir': str(p.parent)} for p in sorted(Path(suite).glob('*/item.json'))]


def rerun_item(item: dict, out_dir, vision_mode='recorded', guarded=None) -> dict:
    """Run the item again through the whole guarded job on its cached mesh (0 Tripo calls). A factory field
    report (kind `field_report`, engine/field_report.py) re-checks its delivered STL instead."""
    if item.get('kind') == 'field_report':
        import field_report
        return field_report.rerun_case(item)
    import retry
    d = Path(item['_dir'])
    guarded = guarded or retry.guarded_job
    vision = None
    if vision_mode == 'anthropic':
        import judge
        vision = judge.AnthropicVisionProvider()
    elif vision_mode == 'recorded' and (d / 'judgment.json').exists():
        import judge
        vision = judge.RecordedVisionProvider(d / 'judgment.json')
    o = item['order']
    meshes = [d / m for m in item.get('meshes', [])]
    t0 = time.time()
    try:
        rep = guarded(d / item['photo'], o['ring_size'], o['karat'], o['weight_version'], o['stone_type'],
                      Path(out_dir) / item['id'], glb=meshes[-1] if meshes else None, vision=vision,
                      vision_key=item['id'], max_tripo_calls=0, record_regression=False, **item.get('job_kwargs', {}))
        status, failing = rep['status'], rep.get('failing', [])
    except Exception as e:  # a crash is a failure of the engine, recorded as such
        status, failing, rep = 'crashed', [f'{type(e).__name__}: {e}'[:300]], {}
    baseline = item.get('status')
    outcome = ('ok' if baseline == 'delivered' else 'fixed') if status == 'delivered' else \
        ('regressed' if baseline == 'delivered' else 'still_failing')
    return {'id': item['id'], 'design': item.get('design'), 'baseline': baseline, 'status': status,
            'outcome': outcome, 'failing': failing, 'attempts': len(rep.get('attempts', [])),
            'vision': vision_mode if vision is not None else 'none', 'seconds': round(time.time() - t0, 1)}


def run_suite(suite, out_dir, vision_mode='recorded', guarded=None) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = [rerun_item(it, out_dir / 'jobs', vision_mode, guarded) for it in load_items(suite)]
    summary = {'items': len(results), **{k: sum(r['outcome'] == k for r in results)
                                         for k in ('ok', 'fixed', 'still_failing', 'regressed')}}
    res = {'summary': summary, 'results': results,
           'engine_sha': os.environ.get('GITHUB_SHA'), 'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    (out_dir / 'results.json').write_text(json.dumps(res, indent=1))
    (out_dir / 'issues.json').write_text(json.dumps(follow_up_issues(res), indent=1))
    (out_dir / 'RESULTS.md').write_text(results_table(res))
    return res


def follow_up_issues(res: dict) -> list[dict]:
    """One `follow-up` issue per failing item; the title is stable, so the workflow can skip an open duplicate."""
    out = []
    for r in res['results']:
        if r['outcome'] not in ('still_failing', 'regressed'):
            continue
        what = 'REGRESSED (was delivered)' if r['outcome'] == 'regressed' else 'still escalated'
        out.append({'title': f"regression-suite: {r['id']} {what}",
                    'labels': ['follow-up', 'regression'],
                    'body': (f"Regression item `{r['id']}` ({r.get('design')}) {what} on engine "
                             f"`{res.get('engine_sha') or 'local'}`.\n\nFailing checks: "
                             f"{', '.join(r['failing']) or '—'}\n\nRe-run status: {r['status']} after "
                             f"{r['attempts']} attempts (cached mesh, 0 Tripo calls, vision: {r['vision']}).\n\n"
                             f"Item: release `{RELEASE}`, asset `{r['id']}.zip` (item.json, job_report.json).\n"
                             "Fix the engine step behind the failing check; the item passes when the next "
                             "`regression` run delivers it.")})
    return out


def results_table(res: dict) -> str:
    s = res['summary']
    lines = [f"Regression run {res.get('at')} on `{res.get('engine_sha') or 'local'}`: {s['items']} items, "
             f"{s['ok']} ok, {s['fixed']} fixed, {s['still_failing']} still failing, {s['regressed']} regressed.", '',
             '| item | design | baseline | now | outcome | failing | attempts | vision |', '|---|---|---|---|---|---|---|---|']
    for r in res['results']:
        lines.append(f"| `{r['id']}` | {r.get('design')} | {r['baseline']} | {r['status']} | {r['outcome']} | "
                     f"{', '.join(r['failing']) or '—'} | {r['attempts']} | {r['vision']} |")
    return '\n'.join(lines) + '\n'


def pack(suite, out_dir) -> Path:
    """<id>.zip per item + suite.json (the index) for the `regression-suite` release."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for it in load_items(suite):
        d = Path(it.pop('_dir'))
        with zipfile.ZipFile(out_dir / f"{it['id']}.zip", 'w', zipfile.ZIP_DEFLATED) as z:
            for f in sorted(d.rglob('*')):
                if f.is_file():
                    z.write(f, f.relative_to(d))
        index.append(it)
    p = out_dir / 'suite.json'
    p.write_text(json.dumps({'release': RELEASE, 'items': index}, indent=1))
    return p


def unpack(release_dir, suite) -> int:
    """The release assets (<id>.zip) → <suite>/<id>/."""
    n = 0
    for z in sorted(Path(release_dir).glob('*.zip')):
        dst = Path(suite) / z.stem
        dst.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as f:
            for m in f.namelist():  # item files only, flat, never outside the item folder
                if '..' in Path(m).parts or Path(m).is_absolute():
                    raise ValueError(f'{z.name}: bad member {m}')
            f.extractall(dst)
        n += 1
    return n


def suite_table(index: dict) -> str:
    lines = ['| item | design | order | first failing | strategies | final | meshes |', '|---|---|---|---|---|---|---|']
    for it in index['items']:
        o = it['order']
        lines.append(f"| `{it['id']}` | {it.get('design')} | {o.get('karat')} {o.get('weight_version')} "
                     f"{o.get('stone_type')} | {', '.join(it['failing_first']) or '—'} | "
                     f"{', '.join(it['strategies']) or '—'} | {it['status']} | {len(it['meshes'])} |")
    return '\n'.join(lines) + '\n'


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='Regression suite of hard jobs (ledger #49).')
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--suite', default=str(SUITE))
    r.add_argument('--out', required=True)
    r.add_argument('--vision', choices=('recorded', 'anthropic', 'none'), default='recorded')
    p = sub.add_parser('pack')
    p.add_argument('--suite', default=str(SUITE))
    p.add_argument('--out', required=True)
    u = sub.add_parser('unpack')
    u.add_argument('--release-dir', required=True)
    u.add_argument('--suite', default=str(SUITE))
    t = sub.add_parser('table')
    t.add_argument('--index', required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'run':
        res = run_suite(a.suite, a.out, a.vision)
        print(results_table(res))
        return 1 if res['summary']['regressed'] else 0
    if a.cmd == 'pack':
        print(pack(a.suite, a.out))
    elif a.cmd == 'unpack':
        print(f'{unpack(a.release_dir, a.suite)} items')
    else:
        print(suite_table(json.loads(Path(a.index).read_text())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
