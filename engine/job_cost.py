"""What one design cost, in <job>/cost.json beside times.json: model dollars and tokens by who asked, 3D sketches, the
picture judge, machine minutes, whether the money limit was reached, and what kind of piece it was (engine/estimate.py
reads these records). Written after every model call and again when the run ends, however it ends."""
from __future__ import annotations

import contextlib
import json
import os
import time
from pathlib import Path

from bench import reading
from jeweller.form import Forms
from jeweller.loop import Limits
from jeweller.model import Meter, Model

PICTURE_USAGE = 'JOB_PICTURE_USAGE'            # render_judge writes each paid call's usage to the file named here


def _read(path: Path, default=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else default


def _record(job_dir: Path) -> dict:
    return _read(job_dir / 'cost.json', {'model': {}, 'machine_minutes': 0.0})


def _write(job_dir: Path, cost: dict) -> None:
    (job_dir / 'cost.json').write_text(json.dumps(cost, indent=1), encoding='utf-8')


def metered(model, ask, job_dir: Path):
    """`ask` (the model's say), booked: the designer's turns carry tools, the judge a schema, the coarse reader neither."""
    def say(*a, **k):
        who = 'designer' if len(a) > 2 or k.get('tools') else 'judge' if k.get('schema') is not None else 'coarse_look'
        dollars, tokens = model.meter.dollars, dict(model.meter.tokens)
        try:
            return ask(*a, **k)
        finally:
            cost = _record(job_dir)
            row = cost['model'].setdefault(who, {'calls': 0, 'dollars': 0.0, 'tokens': {}})
            row['calls'] += 1
            row['dollars'] = round(row['dollars'] + model.meter.dollars - dollars, 4)
            for kind, n in model.meter.tokens.items():
                row['tokens'][kind] = row['tokens'].get(kind, 0) + n - tokens.get(kind, 0)
            _write(job_dir, cost)
    return say


def _piece(job_dir: Path, sketches: int) -> dict | None:
    """What an estimate is made from, when the job got far enough to have read the piece."""
    said = job_dir / 'bench' / 'reading.yaml'
    if not said.is_file() or said.is_symlink():
        return None
    try:
        read = reading.load(said)
    except reading.ReadingError:
        return None                                     # a job can end before its reading is one; then none to learn from
    tries = sorted(job_dir.glob('handover/try_*/handover.json'), key=lambda p: int(p.parent.name[4:]))
    told = _read(tries[-1], {}) if tries else {}
    manifest = tries[-1].parent / 'standard' / Path(told['files']['manifest']).name if 'files' in told else None
    size = (told.get('measured') or {}).get('size_mm')
    return {'kind': read.kind, 'stones': read.stones,
            'sculpted': bool(sketches) or any('sculpt' in e.technique for e in read.elements),
            'castings': _read(manifest, {}).get('cast_bodies', 1) if manifest else None,
            'size_mm': max(size) if size else None}


def _close(job_dir: Path, seconds: float) -> None:
    cost, forms = _record(job_dir), Forms(job_dir / 'forms')
    result = _read(job_dir / 'result.json', {})
    state = _read(job_dir / 'state.json', {})
    meter = Meter(Model().meter.prices)
    usage = job_dir / 'picture_usage.jsonl'
    calls = usage.read_text(encoding='utf-8').splitlines() if usage.is_file() else []
    for line in calls:
        meter.add(json.loads(line))
    cost['machine_minutes'] = round(cost['machine_minutes'] + seconds / 60, 2)
    cost['sketch_3d'] = {'count': len(forms.bought()), 'dollars': round(forms.dollars, 4)}
    cost['picture_model'] = {'calls': len(calls), 'dollars': round(meter.dollars, 4)}
    cost['total_dollars'] = round(sum(r['dollars'] for r in cost['model'].values()) + forms.dollars + meter.dollars, 4)
    limit = result.get('limits', {}).get('dollars', Limits.dollars)
    cost['dollar_limit'] = {'dollars': limit, 'reached': result.get('dollars', state.get('dollars', 0)) >= limit}
    cost['outcome'] = result.get('status', 'broke')
    cost['design_minutes'] = result.get('minutes')
    cost['piece'] = _piece(job_dir, len(forms.bought()))
    _write(job_dir, cost)


@contextlib.contextmanager
def counted(job_dir: Path, start: float | None = None):
    """Around one run of the job: what it cost is on record when this ends, also when the run breaks or is cut.
    `start`: when the machine began on it, for the machine minutes."""
    start = start or time.time()
    os.environ[PICTURE_USAGE] = str(job_dir / 'picture_usage.jsonl')
    try:
        yield
    finally:
        os.environ.pop(PICTURE_USAGE, None)
        if job_dir.is_dir():                            # a declined photo starts no job
            _close(job_dir, time.time() - start)
