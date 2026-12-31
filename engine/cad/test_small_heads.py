"""Heads for stones of 1.2-10 mm, every cut of engine/cad/heads.py, each cut in its own process: OCC's offset of a tiny
round crashed the interpreter. One body each, in a real seat. The other head checks: test_heads.py.

    uv run python -P engine/cad/test_small_heads.py
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import seats  # noqa: E402
from cad import contour as K, heads as H  # noqa: E402

H.FOLDED_V = True  # as in test_heads.py: every head is proven, the folded claw too


def one_cut(shape: str):
    """Every head of one cut over 1.2-10 mm (its own process, see above)."""
    longs = (1.0,) if shape in H.SQUARE else (1.4, 2.0) if shape in ("pear", "marquise", "baguette") else (1.0, 1.4)
    for W, ratios in ((1.2, longs[-1:]), (2.4, longs[:1]), (10.0, longs)):
        for lw in ratios:
            heads = [("bezel", H.bezel_head(shape, W * lw, W, karat=18))]
            if shape not in ("cabochon", "wedge"):  # no claw head: bezel-held
                heads += [("claws", H.claw_head(shape, W * lw, W, karat=18)), ("double", H.claw_head(shape, W * lw, W, double=True, karat=18))]
            for kind, p in heads:
                metal = p.shape - K.union(p.cutters)
                gem = seats.trimesh_to_manifold(export.gem_mesh(p.stones[0].to_export(), 144))
                bodies = [q for q in metal.decompose() if q.volume() > 0.02]
                share = (gem ^ metal).volume() / gem.volume()
                assert len(bodies) == 1 and share < 0.01, f"{shape} {W * lw:g}x{W:g} {kind}: {len(bodies)} bodies, {share:.3f}"


def cut_run(shape: str) -> bool:
    run = subprocess.run([sys.executable, "-P", __file__, "--cut", shape], capture_output=True, text=True, timeout=900)
    ok = run.returncode == 0
    print(f"  {'ok  ' if ok else 'FAIL'} {shape}: heads for 1.2-10 mm stones (exit {run.returncode}) {run.stderr[-200:]}", flush=True)
    return ok


if __name__ == "__main__":
    if sys.argv[1:2] == ["--cut"]:
        one_cut(sys.argv[2])
        sys.exit(0)
    with ThreadPoolExecutor(3) as pool:  # three cuts at a time: one after the other the file takes a quarter of an hour
        sys.exit(0 if all(list(pool.map(cut_run, H.SHAPES))) else 1)
