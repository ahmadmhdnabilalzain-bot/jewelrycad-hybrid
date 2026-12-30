"""The three pictures and the text for a fresh reader (agent/JUDGE.md), made on the reader's own machine: nothing goes into
git, because most customer photos have no licence for that.

    uv run python tools/judge_pack.py rg154 --out ~/judge/rg154 [--lens]

It signs the piece from its build.py (tools/sign_record.py), draws the STANDARD weight's written STL and prints the text."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import bench_exam  # noqa: E402
import sign_record  # noqa: E402
from bench import judging  # noqa: E402

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('id')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--photo', type=Path, help='for a piece without a photo row')
    p.add_argument('--lens', action='store_true', help='the photo gets softer with depth (bench.lens)')
    a = p.parse_args()
    if a.out.resolve().is_relative_to(ROOT):
        raise SystemExit(f'{a.out} lies in the repository: give a folder outside it')
    record = sign_record.sign(a.id, a.photo)
    print(f"{a.id}: castable {record['castable']}, failing {record['failing']}", file=sys.stderr)
    photo = sign_record._photo(a.id, a.photo)
    piece = bench_exam.load_build(sign_record.PIECES / a.id)(photo)
    stl = sign_record.OUT / a.id / 'standard' / record['files']['stl']
    print(judging.pack(photo, piece, a.out, written=str(stl), fit_lens=a.lens))
