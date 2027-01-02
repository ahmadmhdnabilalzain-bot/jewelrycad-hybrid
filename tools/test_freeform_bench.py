"""tools/freeform_bench.py: a build the job's own gate refuses is not reported as solid.
`uv run python tools/test_freeform_bench.py`"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import trimesh

import freeform_bench as B


def test_a_file_the_blemish_gate_refuses_is_not_ok():
    """CB03, rg154 and a chain built as rods were all reported "solid" (FF-10): closed is not the same piece."""
    ring = trimesh.creation.torus(9.6, 0.5, major_sections=120, minor_sections=32)
    two = trimesh.boolean.union([ring.copy().apply_translation((0, 0, z)) for z in (-1.2, 1.2)] +
                                [trimesh.creation.box((1, 1, 3.4)).apply_translation((9.6, 0, 0))], engine="manifold")
    filled = two.convex_hull.difference(trimesh.creation.cylinder(9.1, 10), engine="manifold")
    with tempfile.TemporaryDirectory() as tmp:
        stl = Path(tmp) / "filled.stl"
        filled.export(stl)
        refused = B.check_stl(stl, 1, placed=two)
        two.export(stl)
        same = B.check_stl(stl, 1, placed=two)
    assert refused["closed"] and not refused["ok"] and refused["blemish"]["bad_mm2"] > 0.4, refused
    assert same["ok"], same


def test_a_file_the_caster_refuses_is_not_ok():
    """A wire too thin to cast is the same shape as its sketch and still no solid build (FF-10)."""
    thin = trimesh.creation.torus(9.6, 0.15, major_sections=240, minor_sections=24)
    with tempfile.TemporaryDirectory() as tmp:
        stl = Path(tmp) / "thin.stl"
        thin.export(stl)
        got = B.check_stl(stl, 1, placed=thin)
    assert got["closed"] and got["blemish"]["pass"] and got["castability"] == "fail", got
    assert not got["ok"], got


def test_fetch_uses_the_rest_api():
    """`gh release download` asks GraphQL, which a cloud session refuses (FF-10)."""
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if "stdout" in kw:
            kw["stdout"].write(b"glb")
        return type("R", (), {"stdout": '{"assets": [{"name": "a.glb", "id": 7}]}'})()

    keep = B.subprocess.run, B.manifest
    B.subprocess.run, B.manifest = run, lambda: {"a": {"release": "r", "asset": "a.glb"}}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            B.fetch(Path(tmp))
            assert (Path(tmp) / "a.glb").read_bytes() == b"glb"
    finally:
        B.subprocess.run, B.manifest = keep
    assert all(c[:2] == ["gh", "api"] for c in calls), calls


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
