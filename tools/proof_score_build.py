"""Runs the delivered build.py, in a process of its own (tools/proof_score.py starts it) and nowhere near the run: it gets
a copy of the delivery and of the photo in a scratch folder, and hands back the piece as plain data (proof_score_piece).
It is not an OS sandbox. What it opens is watched as tools/bench_exam.py does; the one mesh a build may read is a rough
form (.glb) lying in its own delivery, never its delivered files."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import bench_exam  # noqa: E402
import proof_score_piece  # noqa: E402

DELIVERED = ('standard', 'lightweight')


def forbidden(seen: list[str], delivery: Path) -> list[str]:
    """The guard's finds, less the rough form the delivery brought itself."""
    def own_form(what: str) -> bool:
        if not what.startswith('read ') or not what.lower().endswith('.glb'):
            return False
        path = (ROOT / what[5:]).resolve()              # an absolute path stays itself
        return path.is_relative_to(delivery) and path.relative_to(delivery).parts[0] not in DELIVERED
    return [what for what in seen if not own_form(what)]


def main(argv: list[str]) -> int:
    spec = json.loads(Path(argv[0]).read_text(encoding='utf-8'))
    delivery, photo, out = Path(spec['delivery']).resolve(), Path(spec['photo']), Path(spec['out'])
    guard = bench_exam.Guard(photo)
    guard.install()
    guard.active = True
    try:                                                # build.py's import-time code is watched as well
        piece = bench_exam.load_build(delivery)(photo)
    finally:
        guard.active = False
    proof_score_piece.save(piece, out)
    (out / 'guard.json').write_text(json.dumps(forbidden(guard.seen, delivery)), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
