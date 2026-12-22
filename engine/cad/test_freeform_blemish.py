"""cad/freeform_blemish.py on a band with a nick, a step, a pit and a bead put into it, plain asserts, no network.
`uv run python engine/cad/test_freeform_blemish.py`"""
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
# this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from cad import freeform_blemish as B  # noqa: E402

MAJOR, MINOR = 9.5, 1.2


def _band(around: int = 720, across: int = 96, groove: float = 0.0) -> trimesh.Trimesh:
    """A round band about Z; `groove` mm deep around its outer side, as a detail of the design."""
    band = trimesh.creation.torus(MAJOR, MINOR, major_sections=around, minor_sections=across)
    if groove:
        v = np.asarray(band.vertices).copy()
        outward = v - _spine(v)
        outward /= np.linalg.norm(outward, axis=1)[:, None]
        v -= outward * (groove * np.exp(-(v[:, 2] / 0.2) ** 2) * (np.hypot(v[:, 0], v[:, 1]) > MAJOR))[:, None]
        band = trimesh.Trimesh(v, band.faces, process=False)
    return band


def _spine(v: np.ndarray) -> np.ndarray:
    """The nearest point of the band's centre circle."""
    flat = v * [1.0, 1.0, 0.0]
    return MAJOR * flat / np.linalg.norm(flat, axis=1)[:, None]


def _marked(shape) -> trimesh.Trimesh:
    """The band with its vertices moved out by shape(distance from a few places on its outer side), mm."""
    band = _band()
    v = np.asarray(band.vertices).copy()
    outward = v - _spine(v)
    outward /= np.linalg.norm(outward, axis=1)[:, None]
    for turn in (0.3, 1.9, 4.0):
        at = (MAJOR + MINOR) * np.array([np.cos(turn), np.sin(turn), 0.0])
        v += outward * shape(np.linalg.norm(v - at, axis=1))[:, None]
    return trimesh.Trimesh(v, band.faces, process=False)


def _fails(mesh: trimesh.Trimesh, what: str) -> None:
    rep = B.check(mesh, _band())
    assert not rep["pass"] and rep["bad_mm2"] > B.BAD_MM2 and rep["rejects"][0]["check"] == "blemish", (what, rep)
    where = np.array(rep["worst"][0]["at"])
    places = [(MAJOR + MINOR) * np.array([np.cos(t), np.sin(t), 0.0]) for t in (0.3, 1.9, 4.0)]
    assert min(np.linalg.norm(where - p) for p in places) < 1.0, (what, where)


def test_the_quality_gate_fails_a_blemished_rebuild():
    """The finished general body is graded against its sketch; an exact build (no rebuilt_from) is not."""
    from cad import quality as Q
    pitted = _marked(lambda d: -0.6 * np.exp(-(d / 0.25) ** 2))
    graded = Q.gate(pitted, rebuilt_from=_band(), checks=("blemish",))
    assert graded["failing"] == ["blemish"] and graded["rejects"], graded
    assert Q.gate(pitted, checks=("blemish",))["verdict"] == "pass"
    assert Q.gate(_band(), rebuilt_from=_band(), checks=("blemish",))["verdict"] == "pass"


def test_the_same_shape_in_other_triangles_is_clean():
    rep = B.check(_band(540, 72), _band())
    assert rep["pass"] and rep["graded"] and rep["patches"] == 0 and rep["compared_mm2"] > 400, rep


def test_detail_the_sketch_has_is_no_blemish():
    rep = B.check(_band(540, 72, groove=0.25), _band(groove=0.25))
    assert rep["pass"] and rep["bad_mm2"] < 0.1, rep


def test_nicks_fail():
    _fails(_marked(lambda d: -0.2 * np.clip((0.35 - d) / 0.15, 0, 1)), "nick")


def test_stepped_patches_fail():
    _fails(_marked(lambda d: 0.15 * np.clip((0.7 - d) / 0.08, 0, 1)), "step")


def test_pits_fail():
    _fails(_marked(lambda d: -0.6 * np.exp(-(d / 0.25) ** 2)), "pit")


def test_beads_fail():
    _fails(_marked(lambda d: 0.3 * np.sqrt(np.clip(1 - (d / 0.4) ** 2, 0, 1))), "bead")


def test_a_stones_exact_seat_is_no_blemish_but_a_pit_elsewhere_still_is():
    """Seen on rg193: prong heads the sketch never had read as 90 mm2 of blemishes."""
    pitted = _marked(lambda d: -0.6 * np.exp(-(d / 0.25) ** 2))
    places = [(MAJOR + MINOR) * np.array([np.cos(t), np.sin(t), 0.0]) for t in (0.3, 1.9, 4.0)]
    stones = [SimpleNamespace(position=p, direction=p / np.linalg.norm(p), size_mm=(1.0,)) for p in places]
    assert B.check(pitted, _band(), stones)["pass"]
    one_missing = B.check(pitted, _band(), stones[:1])
    assert not one_missing["pass"] and one_missing["patches"] == 2, one_missing


def test_without_a_sketch_nothing_is_graded():
    assert B.check(_band(), None) == {"pass": True, "graded": False}


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
