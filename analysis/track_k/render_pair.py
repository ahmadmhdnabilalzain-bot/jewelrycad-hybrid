"""Side-by-side renders for track K: the repo renderer (engine/render.py, Blender Cycles on the CPU), metal only,
the same views on both meshes, each already posed in the same frame (conventional=True: no pose guess).

    python analysis/track_k/render_pair.py OUT name_a.stl name_b.stl [--views top,hero] [--preset preview]
"""
import argparse
import sys
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import render as R  # noqa: E402


def render_one(mesh_path, out, views, preset="preview", metal="gold_yellow"):
    m = trimesh.load(mesh_path, process=False, force="mesh")
    job = R.RenderJob(m, [], metal, kind="bracelet", preset=preset, views=views, show_stones=False,
                      conventional=True, name=Path(mesh_path).stem)
    return R.render(job, out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("meshes", nargs="+")
    ap.add_argument("--views", default="top,hero")
    ap.add_argument("--preset", default="preview")
    a = ap.parse_args(argv)
    views = a.views.split(",")
    cells, labels = [], []
    for p in a.meshes:
        d = Path(a.out) / Path(p).stem
        rep = render_one(p, d, views, a.preset)
        for v in rep["views"]:
            cells.append(d / v["png"])
            labels.append(f"{Path(p).stem} {v['view']}")
    R.contact_sheet(cells, Path(a.out) / "pair.jpg", labels=labels, cell=640, background=True)
    print(Path(a.out) / "pair.jpg")


if __name__ == "__main__":
    main()
