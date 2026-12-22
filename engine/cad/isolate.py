"""One CAD build in a process of its own: a crash of the CAD kernel, or a build that never ends, becomes a named failure
instead of killing the job (and the next customers' jobs in the same worker).

    mesh, stones, report = isolate.build(intent_dict, karat=18)

The child (`python -P -m cad.isolate intent.json out_dir karat`) runs cad.plan.build and to_mesh and writes the mesh, the
stones and the report; it says on stderr which element it is on (the `cad.plan` logger), so a crash names the element.
A PlanGap in the child is a PlanGap here; anything else is a BuildCrash naming the step, the signal or the error.
"""
from __future__ import annotations

import json
import logging
import os
import pickle
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

from cad.types import PlanGap

ENGINE = Path(__file__).resolve().parents[1]
BUILD_LIMIT_S = 1200  # one build's wall time: a third of the hour a whole design may take
STEP = "cad step: "


class BuildCrash(RuntimeError):
    """The CAD build ended without a ring and without a named gap: the message says where and how."""


def build(intent: dict, karat: int, limit_s: float = BUILD_LIMIT_S) -> tuple[trimesh.Trimesh, list, dict]:
    """(metal mesh, StonePlacements, plan report) of a design intent, built in a child process."""
    with tempfile.TemporaryDirectory(prefix="cad_build_") as tmp:
        out = Path(tmp)
        (out / "intent.json").write_text(json.dumps(intent))
        with open(out / "log.txt", "w") as log:
            try:
                code = subprocess.run([sys.executable, "-P", "-m", "cad.isolate", str(out / "intent.json"), str(out),
                                       str(karat)], cwd=ENGINE, stdout=log, stderr=log, timeout=limit_s,
                                      env={**os.environ, "PYTHONPATH": str(ENGINE)}).returncode
            except subprocess.TimeoutExpired:
                raise BuildCrash(f"the CAD build ran past its {limit_s:.0f} s limit at {_last_step(out)}") from None
        failed = out / "failed.json"
        if failed.exists():
            why = json.loads(failed.read_text())
            if why["type"] == PlanGap.__name__:
                raise PlanGap(why["message"])
            raise BuildCrash(f"{why['type']} at {_last_step(out)}: {why['message']}")
        if code != 0:
            how = signal.Signals(-code).name if code < 0 else f"exit code {code}"
            raise BuildCrash(f"the CAD kernel crashed ({how}) at {_last_step(out)}")
        z = np.load(out / "mesh.npz")
        mesh = trimesh.Trimesh(z["vertices"], z["faces"], process=False)
        return mesh, *pickle.loads((out / "piece.pkl").read_bytes())


def _last_step(out: Path) -> str:
    steps = [line for line in (out / "log.txt").read_text().splitlines() if line.startswith(STEP)]
    return steps[-1].removeprefix(STEP) if steps else "start-up"


def _child(intent_json: str, out_dir: str, karat: str) -> None:
    from cad import plan
    out = Path(out_dir)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format=STEP + "%(message)s")
    try:
        asm, rep = plan.build(json.loads(Path(intent_json).read_text()), karat=int(karat))
        mesh = plan.to_mesh(asm)
    except Exception as e:  # noqa: BLE001 - every failure crosses the process border by name
        logging.exception("failed")
        (out / "failed.json").write_text(json.dumps({"type": type(e).__name__, "message": str(e)}))
        sys.exit(1)
    np.savez(out / "mesh.npz", vertices=mesh.vertices, faces=mesh.faces)
    rep = {**rep, "debris_dropped_mm3": asm.meta.get("debris_mm3", [])}
    (out / "piece.pkl").write_bytes(pickle.dumps((asm.stones(), rep)))


if __name__ == "__main__":
    _child(*sys.argv[1:])
