"""Record blind vision judgments for launch gate part C (ledger #35: Claude-session judgments are data).

The judge sees, per pair, only neutrally named files: fidelity_1/2.jpg (photo + 4 views of each piece), render_1/2.png
(each piece's hero render) and ab.jpg (both pieces, A and B). Which piece is the engine is hidden from it: the 1/2
order is a seeded shuffle kept in a separate key file, and the A/B order is ab_judge.order (decoded by the report).
This script folds the judge's raw output into the files tools/launch_gate_c.py reads:

    judgments.json         {"<pair>:engine" | "<pair>:designer": judge.py rubric}          (fidelity axis)
    render_judgments.json  {"<pair>:engine" | "<pair>:designer": render_judge.py rubric}   (render axis)
    ab_judgments.json      {"ab": {"<pair>": {factory, buyer, finish, reason}}, "house": {...}}

usage:
    uv run python analysis/launch_gate/part_c/record_judgments.py --raw judge_out.json [...] --key blind_key.json \\
        --judge "claude-session blind subagent" --run 39530929612
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))


def load(p):
    return json.loads(Path(p).read_text()) if Path(p).exists() else {}


def record(raws: list[dict], key: dict, judge: str, run: str, out: Path = HERE) -> dict:
    import ab_judge
    import judge as J
    import render_judge as RJ
    fid, ren, ab = load(out / 'judgments.json'), load(out / 'render_judgments.json'), load(out / 'ab_judgments.json')
    fid.setdefault('judgments', {})
    ren.setdefault('judgments', {})
    ab.setdefault('ab', {})
    ab.setdefault('house', {})
    meta = {'judge': judge, 'run': run, 'protocol': 'blind: neutral file names, engine/designer order hidden'}
    n = 0
    for raw in raws:
        for pid, j in raw.items():
            for i in ('1', '2'):
                side = key[pid][i]
                f = j[f'fidelity_{i}'] | meta
                f['verdict'] = f['verdict'].lower()  # judge.py verdicts are lower case
                J.parse_judgment(f)                  # validated before it is recorded
                fid['judgments'][f'{pid}:{side}'] = f
                r = j[f'render_{i}'] | meta
                RJ.parse_render_judgment(r)
                ren['judgments'][f'{pid}:{side}'] = r
            a = j['ab'] | meta
            ab_judge.parse_ab(a)
            ab['ab'][pid] = a
            n += 1
    for name, d in (('judgments.json', fid), ('render_judgments.json', ren), ('ab_judgments.json', ab)):
        (out / name).write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')
    return {'pairs': n}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw', nargs='+', required=True)
    ap.add_argument('--key', required=True)
    ap.add_argument('--judge', required=True)
    ap.add_argument('--run', required=True)
    a = ap.parse_args(argv)
    print(record([load(p) for p in a.raw], load(a.key), a.judge, a.run))
    return 0


if __name__ == '__main__':
    sys.exit(main())
