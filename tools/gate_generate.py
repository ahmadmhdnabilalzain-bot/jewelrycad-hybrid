"""Generate the launch-gate designs that have no cached Tripo mesh (issue #177, ledger #49/#50).

The launch gate (tools/launch_gate.py) counts a benchmark design without a cached mesh as a FAILURE. This tool pays
for each such design ONCE, in the benchmark setting (analysis/BENCHMARK_POLICY.md §1 rule 3: engine/preprocess.py +
enable_image_autofix, model v3.1-20260211, detailed geometry), through the Tripo cache (tools/tripo_generate.py →
engine/tripo_cache.py), so a re-run, a crash or another workflow never pays for it again.

    uv run python tools/gate_generate.py plan                                  # offline: what is missing, from where
    uv run python tools/gate_generate.py photos   --work W --src S             # resolve the photos from the extracted data
    uv run python tools/gate_generate.py probe    --work W --budget 480        # balance vs need, no credits
    uv run python tools/gate_generate.py generate --work W --budget 480 [--only H4,CB04]
    uv run python tools/gate_generate.py sources  --work W                     # sources.yaml lines for the new meshes
    --set benchmark|pairs|fresh: part A (default), the designer pairs of part C, or the fresh set of part B (SETS)
    --regen pavedome (plan/photos): also generate a design that has a mesh again, from a ONE-copy upload (#228)

A photo showing several copies of the piece (reading view.copies >= 2: several views, a pair) is uploaded as ONE copy
(engine/preprocess.py one_copy), so Tripo builds one piece and not the copies fused.

Photos, by benchmark group (never a holdout TARGET: any name containing "target" is refused):
    blind-holdout-v1   holdout_photos.zip, by the file name recorded in analysis/understanding/readings.json
    training-data-v1   training_originals.zip (nested zips extracted), by the photo_sha256 in the same readings
    bench-complex-v1   bench_complex_v1.zip, <id>.<ext>, only when the fetch manifest says the photo is ok
    new                fetched like bench-complex-v1 (analysis/bench_complex/candidates.json, issue #181), same zip,
                       reading in analysis/bench_complex/readings.json
    fresh              the photos the fresh set was assembled with, <id>.<ext> on its own release
A design whose photo or recorded reading is missing is blocked, not paid for: a mesh the gate can't run is wasted.

Spending (BENCHMARK_POLICY.md §2: batches of at most 12 generations):
    --budget is this run's cap; the run also never goes past the set's total budget over all runs, counted from the task
    records already on the release (each task's own credits_consumed; a cache hit costs 0). The balance is probed
    before every paid task. A task that may have been charged without an answer counts as spent and ends the run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass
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
PAIRS = ROOT / 'analysis' / 'launch_gate' / 'part_c' / 'pairs.yaml'
FRESH = ROOT / 'analysis' / 'launch_gate' / 'fresh_set.yaml'
FRESH_READINGS = ROOT / 'analysis' / 'launch_gate' / 'fresh_readings.json'
MODEL = 'v3.1-20260211'
AUTOFIX = True                 # the pre-autofix setting: preprocessed upload + enable_image_autofix
CREDITS_PER_DESIGN = 40
MAX_PER_RUN = 12               # BENCHMARK_POLICY.md §2: batches within the 12-generation cap
GROUP_ORDER = ('blind-holdout-v1', 'bench-complex-v1', 'training-data-v1', 'new')  # holdouts first (blind protocol)
PHOTO_EXT = ('.png', '.jpg', '.jpeg', '.webp')


@dataclass(frozen=True)
class GateSet:
    """Where a set's meshes go and what it may cost over all runs. 0 credits = the founder has approved none yet: the
    tool plans and probes, and pays for nothing until the approved number is written here with its ledger row."""
    release: str
    credits: int


SETS = {'benchmark': GateSet('gate-meshes', 1300),      # issue #177
        'pairs': GateSet('gate-pair-meshes', 0),
        'fresh': GateSet('launch-gate-fresh', 0)}       # the default `release` of fresh_set.yaml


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


def missing_pairs(pairs=PAIRS) -> list[dict]:
    return [{'id': i, 'source': 'training-data-v1', 'desc': r['piece']} for i, r in _yaml(pairs)['pairs'].items()
            if not r['mesh']]


def missing_fresh(fresh=FRESH) -> list[dict]:
    return [d | {'source': 'fresh'} for d in _yaml(fresh)['designs'] if not d.get('glb')]


def plan(benchmark=BENCHMARK, sources=SOURCES, understanding=UNDERSTANDING, bench=BENCH_READINGS,
         regen=(), which='benchmark') -> list[dict]:
    """Per missing design of the set: where its photo comes from, which recorded reading the gate will use, or why it is
    blocked. regen: designs that HAVE a gate mesh but are generated again from a ONE-copy upload (#228: pavedome's
    photo shows 3 views, and Tripo fused them into 3 interlocked rings); their row id is <id>_1c, `design` the
    benchmark id."""
    readings = {'understanding': _readings(understanding), 'bench': _readings(bench), 'fresh': _readings(FRESH_READINGS)}
    reading_of = {'blind-holdout-v1': 'understanding', 'training-data-v1': 'understanding', 'bench-complex-v1': 'bench',
                  'new': 'bench', 'fresh': 'fresh'}     # new public designs are fetched into the bench zip (#181)
    if which == 'benchmark':
        by_id = {d['id']: d for d in _yaml(benchmark)['designs']}
        todo = missing(benchmark, sources) + [{**by_id[i], 'regen': True} for i in regen]
    else:
        todo = missing_pairs() if which == 'pairs' else missing_fresh()
    out = []
    for d in todo:
        i, g = d['id'], d['source']
        kind = reading_of[g]
        r = readings[kind].get(i)
        row = {'id': i + REGEN_SUFFIX if d.get('regen') else i, 'group': g, 'desc': d.get('desc'), 'reading': None,
               'photo': None, 'sha256': None, 'blocked': None, 'copies': copies_of(r)}
        if d.get('regen'):
            row['design'] = i
        if r and kind == 'understanding':
            row |= {'reading': kind, 'photo': r.get('photo'), 'sha256': r.get('photo_sha256')}
        elif r:
            row |= {'reading': kind, 'photo': f'{i}.*'}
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
    (bench_complex_v1.zip), src/fresh (the fresh release's photos). bench_ok: the bench ids whose fetch status is ok (None = all). Unresolved → blocked."""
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
        elif r['group'] == 'fresh':
            hit = next((p for p in sorted((src / 'fresh').glob(f"{r['id']}.*"))
                        if p.suffix.lower() in PHOTO_EXT and '.input.' not in p.name), None)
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
    """Credits of all runs. A request without an answer (<id>.started.json) counts: it may have been charged."""
    out = Path(out)
    return sum(task_cost(p) for p in out.glob('*.task.json')) \
        + CREDITS_PER_DESIGN * len(list(out.glob('*.started.json')))


def allowed(n_new: int, budget: float, spent: float, total: float, per_design: float = CREDITS_PER_DESIGN) -> int:
    """How many new paid designs this run may start: within --budget, MAX_PER_RUN and the set's total - spent."""
    room = min(float(budget), total - spent)
    return max(0, min(n_new, MAX_PER_RUN, int(room // per_design)))


def queue(work: Path, only=None) -> tuple[list[dict], list[str], list[str]]:
    """(resolved rows, ids still without a GLB, of which ids still unpaid) in generation order."""
    rows = json.loads((work / 'photos.json').read_text())
    out = work / 'tripo'
    ready = [r for r in rows if not r['blocked'] and r.get('file') and (not only or r['id'] in only)]
    todo = [r['id'] for r in ready if not (out / f"{r['id']}.glb").exists()]
    new = [i for i in todo if not (out / f'{i}.task.json').exists()]
    return ready, todo, new


def stage_tripo(work: Path, budget: float, total: float, only=None, probe_only=False) -> int:
    import tripo_generate as T
    out = work / 'tripo'
    out.mkdir(parents=True, exist_ok=True)
    rows, todo, new = queue(work, only)
    spent_before = spent_so_far(out)
    keep = allowed(len(new), budget, spent_before, total)
    hdr = {'Authorization': f'Bearer {T.api_key()}'}
    base = T.pick_base(hdr)
    bal = T.balance(base, hdr)
    blocked = [r for r in json.loads((work / 'photos.json').read_text()) if r['blocked']]
    print(f'{len(rows)} ready, {len(todo)} without a GLB, {len(new)} unpaid ≈ {CREDITS_PER_DESIGN * len(new)} '
          f'credits; paid so far {spent_before:.0f} of {total:.0f}; this run may start {keep} '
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
    room = min(float(budget), total - spent_before)
    code = 0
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
        except T.TripoUnknownCharge as e:  # maybe charged: a person looks before anything else is paid
            print(f'STOP at {i}: {e}')
            code = 1
            break
        except T.TripoError as e:  # moderation or a failed task: record it, go on with the next design
            (out / f'{i}.error.txt').write_text(str(e))
            print(f'{i}: FAILED {e}')
        if paid and (out / f'{i}.task.json').exists():
            cost = task_cost(out / f'{i}.task.json')
            spent, per_design = spent + cost, max(per_design, cost)
            print(f'{i}: cost {cost:.0f}, spent this run {spent:.0f}')
    print(f'spent this run: {spent:.0f} credits; set total {spent_so_far(out):.0f} of {total:.0f}')
    return code


def source_lines(work: Path, which: str = 'benchmark', sources=SOURCES, judgments=JUDGMENTS) -> list[str]:
    """The lines to commit for every new design with a GLB and its uploaded photo: entries of
    analysis/launch_gate/sources.yaml, or the fields to add in part_c/pairs.yaml or fresh_set.yaml. A design with a
    recorded judgment in analysis/launch_gate/judgments.json gets `judgment: gate`, else `none`."""
    have = set(_yaml(sources).get('sources') or {}) if which == 'benchmark' else set()
    judged = set(json.loads(judgments.read_text()).get('judgments', {})) if judgments.exists() else set()
    rows = json.loads((work / 'photos.json').read_text())
    out = work / 'tripo'
    lines = []
    for r in rows:
        i, key = r['id'], r.get('design', r['id'])  # a regenerated design keeps its benchmark id, new files
        glb, photo = out / f'{i}.glb', out / f'{i}.input.png'
        if i in have or not (glb.exists() and photo.exists()):
            continue
        files = f'glb: {glb.name}, photo: {photo.name}, glb_sha256: {sha256(glb)}, photo_sha256: {sha256(photo)}'
        if which == 'pairs':
            lines.append(f'  {key}: mesh: {{release: {SETS[which].release}, {files}}}')
        elif which == 'fresh':
            seconds = json.loads((out / f'{i}.task.json').read_text())['seconds']
            lines.append(f"  {key}: {files}, reading: {r['reading']}, tripo_seconds: {seconds}")
        else:
            lines.append(f"  {key}: {{release: {SETS[which].release}, {files}, reading: {r['reading']}, "
                         f"judgment: {'gate' if i in judged else 'none'}}}")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['release', 'plan', 'photos', 'probe', 'generate', 'sources'])
    ap.add_argument('--set', dest='which', choices=tuple(SETS), default='benchmark')
    ap.add_argument('--work', default='gategen')
    ap.add_argument('--src', default='gategen/src')
    ap.add_argument('--budget', type=float, default=MAX_PER_RUN * CREDITS_PER_DESIGN)
    ap.add_argument('--only', default='')
    ap.add_argument('--regen', default='', help='ids generated again from a one-copy upload (#228)')
    ap.add_argument('--bench-manifest', default='')
    a = ap.parse_args(argv)
    work, only = Path(a.work), [x for x in a.only.split(',') if x] or None
    regen = [x for x in a.regen.split(',') if x]
    if a.stage == 'release':    # where the set's meshes are kept, for the workflow
        print(SETS[a.which].release)
        return 0
    if a.stage == 'plan':
        rows = plan(regen=regen, which=a.which)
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
        rows = resolve_photos(plan(regen=regen, which=a.which), work, Path(a.src), ok)
        for r in rows:
            print(f"{r['id']:<11} {r['blocked'] or 'photo ' + r['file']}")
        return 0
    if a.stage in ('probe', 'generate'):
        return stage_tripo(work, a.budget, SETS[a.which].credits, only, probe_only=a.stage == 'probe')
    print('\n'.join(source_lines(work, a.which)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
