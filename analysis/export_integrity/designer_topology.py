"""export.stl_topology on the 47 proven designer STLs (training-data-v1): what a reader finds in them, for the
record (EXPORT_INTEGRITY.md §3). Nothing is graded on them: the integrity check grades the engine's delivered file
against its own report; a designer file carries no report.

    uv run python -P analysis/export_integrity/designer_topology.py SET47_DIR out.jsonl
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "analysis" / "finish")]


def main(d, out):
    import calibrate as FC  # the designer units fix
    import export as E
    with open(out, "w") as f:
        for p in sorted(Path(d).glob("*.stl"), key=lambda p: p.stat().st_size):
            t = time.time()
            m, units = FC.load_designer(p)
            topo = E.stl_topology(m)
            row = {"file": p.name, **topo, "clean": not E.stl_ok(topo), "seconds": round(time.time() - t, 1)}
            f.write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
