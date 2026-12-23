"""Build the bangle with the cage head and sign it off (standard weight). About 15 minutes, 7 GB.

    python analysis/cage_proof/sign.py out/
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'bangle'))
import build as B                                   # puts engine/ and the old build on the path
from bench import checklist

t0 = time.time()
out = Path(sys.argv[1])
piece = B.build(HERE)
built = time.time() - t0
piece.metal.export(out / 'bangle_built.stl')
rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out / 'signoff', findings=piece.findings,
                         assembly=piece.assembly, photo_stones=[])
keep = {k: rep[k] for k in ('castable', 'failing', 'notes', 'grams', 'size_mm', 'faces') if k in rep}
keep |= {'build_seconds': round(built), 'seconds': round(time.time() - t0)}
(HERE / 'sign_off.json').write_text(json.dumps(keep, indent=1) + '\n')
print(json.dumps(keep, indent=1))
