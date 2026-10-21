"""Generate the launch-gate benchmark designs that have no cached Tripo mesh (issue #177, ledger #49/#50).

The launch gate (tools/launch_gate.py) counts a benchmark design without a cached mesh as a FAILURE. This tool pays
for each such design ONCE, in the benchmark setting (analysis/BENCHMARK_POLICY.md §1 rule 3: engine/preprocess.py +
enable_image_autofix, model v3.1-20260211, detailed geometry), through the Tripo cache (tools/tripo_generate.py →
engine/tripo_cache.py), so a re-run, a crash or another workflow never pays for it again.

    uv run python tools/gate_generate.py plan                                  # offline: what is missing, from where
    uv run python tools/gate_generate.py photos   --work W --src S             # resolve the photos from the extracted data
    uv run python tools/gate_generate.py probe    --work W --budget 480        # balance vs need, no credits
    uv run python tools/gate_generate.py generate --work W --budget 480 [--only H4,CB04]
    uv run python tools/gate_generate.py sources  --work W                     # sources.yaml lines for the new meshes
    --regen pavedome (plan/photos): also generate a design that has a mesh again, from a ONE-copy upload (#228)

A photo showing several copies of the piece (reading view.copies >= 2: several views, a pair) is uploaded as ONE copy
(engine/preprocess.py one_copy), so Tripo builds one piece and not the copies fused.

Photos, by benchmark group (never a holdout TARGET: any name containing "target" is refused):
    blind-holdout-v1   holdout_photos.zip, by the file name recorded in analysis/understanding/readings.json
    training-data-v1   training_originals.zip (nested zips extracted), by the photo_sha256 in the same readings
    bench-complex-v1   bench_complex_v1.zip, <id>.<ext>, only when the fetch manifest says the photo is ok
    new                fetched like bench-complex-v1 (analysis/bench_complex/candidates.json, issue #181), same zip,
                       reading in analysis/bench_complex/readings.json
A design whose photo or recorded reading is missing is blocked, not paid for: a mesh the gate can't run is wasted.

Spending (issue #177: at most 1,300 credits in total; BENCHMARK_POLICY.md §2: batches of at most 12 generations):
    --budget is this run's cap; the run also never goes past TOTAL_BUDGET over all runs, counted from the task
    records already on the release (each task's own credits_consumed; a cache hit costs 0). The balance is probed
    before every paid task.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
BENCHMARK = ROOT / 'analysis' / 'benchmark' / 'benchmark.yaml'
SOURCES = ROOT / 'analysis' / 'launch_gate' / 'sources.yaml'
UNDERSTANDING = ROOT / 'analysis' / 'understanding' / 'readings.json'
BENCH_READINGS = ROOT / 'analysis' / 'bench_complex' / 'readings.json'
JUDGMENTS = ROOT / 'analysis' / 'launch_gate' / 'judgments.json'  # recorded vision judgments of the new meshes
RELEASE = 'gate-meshes'
MODEL = 'v3.1-20260211'
AUTOFIX = True                 # the pre-autofix setting: preprocessed upload + enable_image_autofix
CREDITS_PER_DESIGN = 40
TOTAL_BUDGET = 1300            # issue #177
MAX_PER_RUN = 12               # BENCHMARK_POLICY.md §2: batches within the 12-generation cap
GROUP_ORDER = ('blind-holdout-v1', 'bench-complex-v1', 'training-data-v1', 'new')  # holdouts first (blind protocol)
PHOTO_EXT = ('.png', '.jpg', '.jpeg', '.webp')


def _yaml(p):
    return yaml.safe_load(Path(p).read_text())


def _readings(path):
    d = json.loads(Path(path).read_text())
    return d.get('readings', d)


def missing(benchmark=BENCHMARK, sources=SOURCES) -> list[dict]:
    """Benchmark designs with no gate source, in generation order: group (GROUP_ORDER), then benchmark order."""
    have = set(_yaml(sources).get('sources') or {})
    rows = [d for d in _yaml(benchmark)['designs'] if d['id'] not in have]
    return sorted(rows, key=lambda d: GROUP_ORDER.index(d['source']) if d['source'] in GROUP_ORDER else 99)


REGEN_SUFFIX = '_1c'  # a regenerated design's files: <id>_1c.glb …, never over the paid original


def copies_of(reading: dict | None) -> int:
    """view.copies of a recorded reading: how many copies of the piece the photo shows (several views, a pair)."""
    spec = (reading or {}).get('design_spec', (reading or {}).get('spec', reading or {}))
    return int((spec.get('view') or {}).get('copies') or 1)


def plan(benchmark=BENCHMARK, sources=SOURCES, understanding=UNDERSTANDING, bench=BENCH_READINGS,
         regen=()) -> list[dict]:
    """Per missing design: where its photo comes from, which recorded reading the gate will use, or why it is
    blocked. regen: designs that HAVE a gate mesh but are generated again from a ONE-copy upload (#228: pavedome's
    photo shows 3 views, and Tripo fused them into 3 interlocked rings); their row id is <id>_1c, `design` the
    benchmark id."""
    und, ben = _readings(understanding), _readings(bench)
    by_id = {d['id']: d for d in _yaml(benchmark)['designs']}
    todo = missing(benchmark, sources) + [{**by_id[i], 'regen': True} for i in regen]
    out = []
    for d in todo:
        i, g = d['id'], d['source']
        row = {'id': i + REGEN_SUFFIX if d.get('regen') else i, 'group': g, 'desc': d.get('desc'), 'reading': None,
               'photo': None, 'sha256': None, 'blocked': None, 'copies': copies_of(und.get(i) or ben.get(i))}
        if d.get('regen'):
            row['design'] = i
        if g in ('blind-holdout-v1', 'training-data-v1'):
            r = und.get(i)
            if r:
                row |= {'reading': 'understanding', 'photo': r.get('photo'), 'sha256': r.get('photo_sha256')}
        elif g in ('bench-complex-v1', 'new'):  # new public designs are fetched into the bench zip (#181)
            if i in ben:
                row |= {'reading': 'bench', 'photo': f'{i}.*'}
        if row['reading'] is None:
            row['blocked'] = 'no recorded reading (and, for bench-complex-v1 and new, no fetched photo)'
        elif row['photo'] and 'target' in row['photo'].lower():
            row['blocked'] = 'refused: a holdout target is never used'
        out.append(row)
    return out


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def resolve_photos(rows: list[dict], work: Path, src: Path, bench_ok: set | None = None) -> list[dict]:
    """Copy each unblocked design's photo to work/photos/<id><ext>. src holds the extracted data:
    src/holdout (holdout_photos.zip), src/training (training_originals.zip, nested zips extracted), src/bench
    (bench_complex_v1.zip). bench_ok: the bench ids whose fetch status is ok (None = all). Unresolved → blocked."""
    dest = work / 'photos'
    dest.mkdir(parents=True, exist_ok=True)
    by_sha: dict[str, Path] | None = None
    for r in rows:
        if r['blocked']:
            continue
        hit = None
        if r['group'] == 'blind-holdout-v1':
            hit = next((p for p in sorted((src / 'holdout').rglob('*')) if p.name == r['photo']), None)
        elif r['group'] == 'training-data-v1':
            if by_sha is None:  # one pass over the training tree, only when a training design needs it
                by_sha = {}
                for p in sorted((src / 'training').rglob('*')):
                    if p.is_file() and p.suffix.lower() in PHOTO_EXT:
                        by_sha.setdefault(sha256(p), p)
            hit = by_sha.get(r['sha256'] or '')
            if hit is None:  # no recorded hash, or the file was re-saved: the recorded name, if it is unique
                named = [p for p in (src / 'training').rglob('*') if p.name == r['photo']]
                hit = named[0] if len(named) == 1 else None
        elif r['group'] in ('bench-complex-v1', 'new') and (bench_ok is None or r['id'] in bench_ok):
            hit = next((p for p in sorted((src / 'bench').glob(f"{r['id']}.*"))
                        if p.suffix.lower() in PHOTO_EXT), None)
        if hit is None or 'target' in str(hit).lower():
            r['blocked'] = f"photo {r['photo']} not found in the {r['group']} data"
            continue
        out = dest / f"{r['id']}{hit.suffix.lower()}"
        shutil.copyfile(hit, out)
        r['file'] = out.name
    (work / 'photos.json').write_text(json.dumps(rows, indent=1))
    return rows


def task_cost(path: Path) -> float:
    """Credits one task record cost: 0 for a cache hit, else its own credits_consumed, else the nominal price."""
    try:
        t = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return float(CREDITS_PER_DESIGN)
    if t.get('cache_hit'):
        return 0.0
    c = t.get('credits_consumed')
    return float(c) if c is not None else float(CREDITS_PER_DESIGN)


def spent_so_far(out: Path) -> float:
    return sum(task_cost(p) for p in Path(out).glob('*.task.json'))


def allowed(n_new: int, budget: float, spent: float, per_design: float = CREDITS_PER_DESIGN) -> int:
    """How many new paid designs this run may start: within --budget, MAX_PER_RUN and TOTAL_BUDGET - spent."""
    room = min(float(budget), TOTAL_BUDGET - spent)
    return max(0, min(n_new, MAX_PER_RUN, int(room // per_design)))


def queue(work: Path, only=None) -> tuple[list[dict], list[str], list[str]]:
    """(resolved rows, ids still without a GLB, of which ids still unpaid) in generation order."""
    rows = json.loads((work / 'photos.json').read_text())
    out = work / 'tripo'
    ready = [r for r in rows if not r['blocked'] and r.get('file') and (not only or r['id'] in only)]
    todo = [r['id'] for r in ready if not (out / f"{r['id']}.glb").exists()]
    new = [i for i in todo if not (out / f'{i}.task.json').exists()]
    return ready, todo, new


def stage_tripo(work: Path, budget: float, only=None, probe_only=False) -> int:
    import tripo_generate as T
    out = work / 'tripo'
    out.mkdir(parents=True, exist_ok=True)
    rows, todo, new = queue(work, only)
    spent_before = spent_so_far(out)
    keep = allowed(len(new), budget, spent_before)
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    bal = T.balance(base, hdr)
    blocked = [r for r in json.loads((work / 'photos.json').read_text()) if r['blocked']]
    print(f'{len(rows)} ready, {len(todo)} without a GLB, {len(new)} unpaid ≈ {CREDITS_PER_DESIGN * len(new)} '
          f'credits; paid so far {spent_before:.0f} of {TOTAL_BUDGET}; this run may start {keep} '
          f'(budget {budget:.0f}, max {MAX_PER_RUN}); balance {bal}')
    for r in blocked:
        print(f"blocked {r['id']}: {r['blocked']}")
    if probe_only:
        ok = bal >= CREDITS_PER_DESIGN * keep
        print(f'probe: {"OK" if ok else "SHORT"}')
        return 0 if ok else 1
    skipped = new[keep:]
    if skipped:
        print(f'cap: not this run: {skipped}')
    todo = [i for i in todo if i not in skipped]
    by_id = {r['id']: r for r in rows}
    spent, per_design = 0.0, float(CREDITS_PER_DESIGN)
    room = min(float(budget), TOTAL_BUDGET - spent_before)
    for i in todo:
        photo = T.preprocess_photo(i, work / 'photos' / by_id[i]['file'], out,
                                   copies=by_id[i].get('copies', 1))  # several views or a pair: one copy (#228)
        paid = not (out / f'{i}.task.json').exists()
        if paid:
            before = T.balance(base, hdr)
            if before < per_design or spent + per_design > room:
                print(f'stop before {i}: balance {before}, spent {spent:.0f} of {room:.0f}')
                break
        try:
            T.generate(base, i, photo, MODEL, hdr, out, autofix=AUTOFIX)
        except T.TripoError as e:  # moderation or a failed task: record it, go on with the next design
            (out / f'{i}.error.txt').write_text(str(e))
            print(f'{i}: FAILED {e}')
        if paid and (out / f'{i}.task.json').exists():
            cost = task_cost(out / f'{i}.task.json')
            spent, per_design = spent + cost, max(per_design, cost)
            print(f'{i}: cost {cost:.0f}, spent this run {spent:.0f}')
    print(f'spent this run: {spent:.0f} credits; gate total {spent_so_far(out):.0f} of {TOTAL_BUDGET}')
    return 0


def source_lines(work: Path, sources=SOURCES, judgments=JUDGMENTS) -> list[str]:
    """analysis/launch_gate/sources.yaml entries for every new design with a GLB and its uploaded photo. A design
    with a recorded judgment in analysis/launch_gate/judgments.json gets `judgment: gate`, else `none`."""
    have = set(_yaml(sources).get('sources') or {})
    judged = set(json.loads(judgments.read_text()).get('judgments', {})) if judgments.exists() else set()
    rows = json.loads((work / 'photos.json').read_text())
    out = work / 'tripo'
    lines = []
    for r in rows:
        i, key = r['id'], r.get('design', r['id'])  # a regenerated design keeps its benchmark id, new files
        if i in have or not ((out / f'{i}.glb').exists() and (out / f'{i}.input.png').exists()):
            continue
        lines.append(f"  {key}: {{release: {RELEASE}, glb: {i}.glb, photo: {i}.input.png, reading: {r['reading']}, "
                     f"judgment: {'gate' if i in judged else 'none'}}}")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['plan', 'photos', 'probe', 'generate', 'sources'])
    ap.add_argument('--work', default='gategen')
    ap.add_argument('--src', default='gategen/src')
    ap.add_argument('--budget', type=float, default=MAX_PER_RUN * CREDITS_PER_DESIGN)
    ap.add_argument('--only', default='')
    ap.add_argument('--regen', default='', help='ids generated again from a one-copy upload (#228)')
    ap.add_argument('--bench-manifest', default='')
    a = ap.parse_args(argv)
    work, only = Path(a.work), [x for x in a.only.split(',') if x] or None
    regen = [x for x in a.regen.split(',') if x]
    if a.stage == 'plan':
        rows = plan(regen=regen)
        for r in rows:
            print(f"{r['id']:<11} {r['group']:<17} {r['blocked'] or 'ready: ' + str(r['photo'])}")
        n = sum(1 for r in rows if not r['blocked'])
        print(f'{len(rows)} missing, {n} with a photo source and a reading ≈ {n * CREDITS_PER_DESIGN} credits')
        return 0
    if a.stage == 'photos':
        ok = None
        if a.bench_manifest:
            import csv
            with open(a.bench_manifest, encoding='utf-8') as f:
                ok = {r['id'] for r in csv.DictReader(f) if r.get('status') == 'ok'}
        rows = resolve_photos(plan(regen=regen), work, Path(a.src), ok)
        for r in rows:
            print(f"{r['id']:<11} {r['blocked'] or 'photo ' + r['file']}")
        return 0
    if a.stage in ('probe', 'generate'):
        return stage_tripo(work, a.budget, only, probe_only=a.stage == 'probe')
    print('\n'.join(source_lines(work)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
