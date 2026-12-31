"""cad/freeform_blemish.py on a band with a nick, a step, a pit and a bead put into it, plain asserts, no network.
`uv run python engine/cad/test_freeform_blemish.py`"""
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
# this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import seats  # noqa: E402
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


def _block(lean: float = 0.0, notch: float = 0.0) -> trimesh.Trimesh:
    """A 10 x 4 x 2 block; `lean`: its sides lean in by this share, so a corner is a hair under 90 degrees, as an
    exact edge comes back from an STL. `notch`: the legs of a 45 degree nick cut along one top edge, mm."""
    block = m3d.Manifold.extrude(m3d.CrossSection.square((10.0, 4.0), True), 2.0, scale_top=(1 - lean, 1 - lean))
    if notch:
        cut = m3d.Manifold.cube((12.0, notch * 2 ** 0.5, notch * 2 ** 0.5), True).rotate((45.0, 0.0, 0.0))
        block -= cut.translate((0.0, 2.0, 2.0))
    return seats.manifold_to_trimesh(block)


def test_a_right_angle_edge_is_no_blemish_however_its_corner_rounds():
    """glbr0031 0.49 mm2, ring008 1.77: the bore's edge, exact on both sides, read as nicks."""
    for lean in (1e-6, -1e-6):
        rep = B.check(_block(lean), _block())
        assert rep["pass"] and rep["bad_mm2"] == 0.0, (lean, rep)


def test_a_nick_cut_into_a_right_angle_edge_still_fails():
    for lean in (0.0, 1e-6):
        rep = B.check(_block(lean, notch=0.3), _block())
        assert not rep["pass"] and rep["bad_mm2"] > B.BAD_MM2, (lean, rep)


def test_a_declared_band_is_judged_as_the_plain_face_it_is_and_only_it():
    """CB03: the band we add is not in the sketch. Declared, it is compared as part of the reference; a step at its
    join, a lump on it and a lump beside it are still refused."""
    r_in = 8.65

    def arc(a0, a1, r_out=r_in + 1.5):
        a = np.radians(np.linspace(a0, a1, int((a1 - a0) * 2) + 1))
        ring = np.r_[r_out * np.c_[np.cos(a), np.sin(a)], r_in * np.c_[np.cos(a), np.sin(a)][::-1]]
        return m3d.CrossSection([ring]).extrude(3.0).translate((0, 0, -1.5))

    mesh = seats.manifold_to_trimesh
    sketch, band = arc(-5, 185), arc(180, 360)
    whole = sketch + band
    clean = B.check(mesh(whole), mesh(sketch), band=mesh(band))
    assert clean['pass'], clean
    at = lambda deg, r: (r * np.cos(np.radians(deg)), r * np.sin(np.radians(deg)), 0.0)
    lump = m3d.Manifold.sphere(0.6, 48)
    for name, bad in (('a 0.05 step at the join', whole + arc(182, 215, r_in + 1.55)),
                      ('a lump on the band', whole + lump.translate(at(270, r_in + 1.5))),
                      ('a lump 3 mm from the join', whole + lump.translate(at(20, r_in + 1.5)))):
        found = B.check(mesh(bad), mesh(sketch), band=mesh(band))
        assert not found['pass'], (name, found)


def _about_y(solid: m3d.Manifold) -> m3d.Manifold:
    return solid.rotate((90.0, 0.0, 0.0))


def _hoop(r_in: float, r_out: float, width: float = 2.4, open_deg: float = 0.0) -> m3d.Manifold:
    """A band about Y (the finger hole's axis, head +Z), open by `open_deg` at the bottom."""
    ring = m3d.Manifold.cylinder(width, r_out, r_out, 360, True) - m3d.Manifold.cylinder(width + 1, r_in, r_in, 360, True)
    if open_deg:                       # before the turn, +y is the side that goes to +Z: the bottom is -y
        half = np.radians(open_deg / 2)
        wedge = [[0.0, 0.0], [-20 * np.sin(half), -20 * np.cos(half)], [20 * np.sin(half), -20 * np.cos(half)]]
        ring -= m3d.CrossSection([wedge]).extrude(width + 1).translate((0, 0, -width / 2 - 0.5))
    return _about_y(ring)


def test_a_band_declared_where_the_sketch_has_none_is_refused():
    """A form with a hole far wider than the finger got a whole band inside it, and the declared band vouched for
    itself: all the gate saw was the noise on the band's two bore edges. A gap the builder may close still passes."""
    mesh = seats.manifold_to_trimesh
    wide, band = _hoop(10.8, 13.2), _hoop(8.5, 11.0)
    rep = B.check(mesh(wide + band), mesh(wide), band=mesh(band))
    assert not rep["pass"] and rep["unbacked_deg"] >= 170, rep
    assert "no band over" in rep["failing"][0] and "mm2 at" in rep["failing"][0], rep
    assert rep["rejects"][0]["check"] == "blemish" and rep["rejects"][0]["where"][2] < 0, rep
    band = _hoop(8.5, 9.7)
    for open_deg, ok in ((24.0, True), (60.0, False)):
        sketch = _hoop(8.5, 9.7, open_deg=open_deg)
        rep = B.check(mesh(sketch + band), mesh(sketch), band=mesh(band))
        assert rep["pass"] is ok, (open_deg, rep)


def test_a_band_laid_across_the_hollow_under_a_head_is_refused():
    """CB13, CB03: a strip of finger hole across the open underside of a head, declared, so nothing read it: the lower
    half was the only one looked at. It is surface the sketch does not have, held to the same BAD_MM2."""
    mesh = seats.manifold_to_trimesh
    band = _hoop(8.5, 9.7)
    below = m3d.Manifold.cube((30.0, 6.0, 15.0)).translate((-15.0, -3.0, -15.0))
    sketch = (_hoop(8.5, 13.2) ^ below) + (_hoop(11.5, 13.2) - below)   # upper half 3 mm off the finger: hollow
    rep = B.check(mesh(sketch + band), mesh(sketch), band=mesh(band))
    assert not rep["pass"] and rep["unbacked_mm2"] > B.BAD_MM2, rep
    assert any("under the head" in w and "mm2 at" in w for w in rep["failing"]), rep
    assert any(r["where"][2] > 0 for r in rep["rejects"]), rep


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
