"""How long a design will take, told before the work starts: only from runs that were measured (engine/job_cost.py
records, delivered ones). With too few like this one, no number is given."""
from __future__ import annotations

from statistics import median

from deadline import LIMIT_SECONDS

MIN_RUNS = 5


def estimate(piece: dict, runs: list[dict]) -> dict:
    """piece: {kind, stones, sculpted, castings, size_mm}, as read off the photo. The median design minutes of the
    MIN_RUNS nearest delivered runs of the same kind, sculpted or not."""
    like = [r for r in runs if r.get('outcome') == 'delivered' and r.get('piece')
            and (r['piece']['kind'], r['piece']['sculpted']) == (piece['kind'], piece['sculpted'])]
    if len(like) < MIN_RUNS:
        return {'minutes': None, 'note': 'not enough runs yet'}
    far = lambda r: tuple(abs((r['piece'][k] or 0) - (piece[k] or 0)) for k in ('stones', 'castings', 'size_mm'))
    near = sorted(like, key=far)[:MIN_RUNS]
    return {'minutes': min(round(median(r['design_minutes'] for r in near)), LIMIT_SECONDS // 60), 'runs': len(like)}
