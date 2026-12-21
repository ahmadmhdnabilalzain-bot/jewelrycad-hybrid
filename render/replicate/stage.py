"""Lay out the Cog build context for jewelrycad-render: this folder's cog.yaml, predict.py, render_bundle.py and requirements.txt at
the top, and the render code it imports at its repo paths (engine/, render/, tools/proof_sheets.py, the knowledge
YAMLs export.py and printers.py read), so engine/render.py's ROOT and render/scene.py resolve as in the repo.

usage: python render/replicate/stage.py DIR    (then: cd DIR && cog build / cog push r8.im/<account>/jewelrycad-render)
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOP = ("cog.yaml", "predict.py", "render_bundle.py", "requirements.txt", ".dockerignore")
TREES = ("engine", "knowledge/expert/gold_production")
FILES = ("render/scene.py", "render/library.py", "render/remote.py", "render/requirements.txt",
         "tools/proof_sheets.py")
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv")


def pin(req: Path, pkg: str) -> str | None:
    for line in req.read_text().splitlines():
        if line.strip().startswith(f"{pkg}=="):
            return line.strip()
    return None


def stage(dest) -> Path:
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    a, b = pin(HERE / "requirements.txt", "bpy"), pin(ROOT / "render" / "requirements.txt", "bpy")
    if a != b:
        raise SystemExit(f"bpy differs: render/replicate/requirements.txt {a} vs render/requirements.txt {b}")
    for f in TOP:
        shutil.copy2(HERE / f, dest / f)
    for t in TREES:
        shutil.copytree(ROOT / t, dest / t, ignore=SKIP)
    for f in FILES:
        (dest / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, dest / f)
    return dest


if __name__ == "__main__":
    print(stage(sys.argv[1] if len(sys.argv) > 1 else ROOT / "build" / "cog"))
