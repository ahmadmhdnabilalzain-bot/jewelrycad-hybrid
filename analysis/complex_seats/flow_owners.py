"""Attribute a seated run's hot-spot feeders to the form, each pavé field and its lobes (#67).

usage: uv run python analysis/complex_seats/flow_owners.py <out dir>/<id>

Reads the job folder run.py writes (job_report.json's castability step, cast_before.json, seats.json) and
prints complex_seats.hot_spot_owners on the final metal; writes flow_owners.json next to them.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import complex_seats  # noqa: E402


def main(job):
    job = Path(job)
    rep = next(s['report'] for s in json.loads((job / 'job_report.json').read_text())['steps']
               if s['step'] == 'castability')
    before = json.loads((job / 'cast_before.json').read_text())
    fields = {}
    for st in json.loads((job / 'seats.json').read_text()):
        fields.setdefault(st['field'], []).extend(st['centres'])
    flow = rep['checks']['flow']
    res = complex_seats.hot_spot_owners(flow, before['checks']['flow'], fields)
    res['feeders_median'] = flow['extremes']['hot_feeders']
    res['feeders_before'] = before['checks']['flow']['extremes']['hot_feeders']
    (job / 'flow_owners.json').write_text(json.dumps(res, indent=1))
    print('feeders', res['feeders_before'], '->', res['feeders_median'], '| one grid:', res['n'])
    for o, v in res['owners'].items():
        print(f"  {o}: {v['count']} hot spots, {v['lobes']} lobes {v['lobe_sizes']}, "
              f"thickness {v['thickness_mm']}")


if __name__ == '__main__':
    main(sys.argv[1])
