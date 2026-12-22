"""Brief 16: one ring of each band type, built from a reading at US 7 and measured on the finished solid by the final
check and by a probe of the shape that makes it that type. Plain asserts; run from engine/cad with `python -P`.

    uv run python -P test_shank_types.py
"""
import math
import sys
import time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import design_spec as DS  # noqa: E402
import final_check as FC  # noqa: E402
import weight as W  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan  # noqa: E402

US = 7
CENTRE = {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
          "size_rel": 0.37, "size_ref": "finger_id", "prongs": 4, "colour": "colourless"}


def reading(typ, style, *, profile="profile.d_shape", head=None, stone=False, width="medium", taper="none", notes="",
            techniques=()):
    return DS.finalize(DS.from_dict({
        "piece": {"category": "ring", "type": typ},
        "stones": [CENTRE] if stone else [], "techniques": list(techniques),
        "shank": {"style": style, "profile": profile, "width_class": width, "taper": taper},
        "head": {"style": head or "head.none_band"}, "notes": notes,
        "metal": {"colour": "yellow"}}))


SOLITAIRE = dict(head="head.prong_4", stone=True)
RINGS = {
    "cathedral": reading("ring.solitaire", "shank.cathedral", **SOLITAIRE),
    "split": reading("ring.solitaire", "shank.split", notes="a shank split in two bands each side", **SOLITAIRE),
    "euro": reading("ring.solitaire", "shank.euro", **SOLITAIRE),
    "tapered": reading("ring.solitaire", "shank.tapered", taper="tapered", **SOLITAIRE),
    "twisted": reading("ring.band", "shank.twisted"),
    "rope": reading("ring.band", "shank.twisted", techniques=["twisted_wire.rope"]),
    "knife": reading("ring.band", "shank.knife_edge", profile="profile.knife_edge"),
    "comfort": reading("ring.band", "shank.plain", profile="profile.court"),
    "stacked": reading("ring.stacking", "shank.plain", width="thin", notes="three stacked bands"),
    "two_finger": reading("ring.fashion.motif", "shank.plain", notes="a two-finger ring, a bar across the top"),
    "signet": reading("ring.signet", "shank.plain", head="head.signet_table", notes="an oval signet"),
}


@lru_cache(maxsize=None)
def built(name, band_only=False):
    """(intent, finished mesh, export stones). band_only: without the head, for a probe of the band alone."""
    t0 = time.time()
    it = I.design_intent(RINGS[name], us_size=US, karat=18)
    assert not it.missing, (name, it.missing)
    d = plan.as_dict(it)
    if band_only:
        d["elements"] = [e for e in d["elements"] if e["role"] == "shank"]
        d["stones"], d["counts"] = [], []
    asm, _ = plan.build(d)
    mesh = plan.to_mesh(asm)
    print(f"  built {name}{' (band)' if band_only else ''} in {time.time() - t0:.0f} s, {mesh.volume:.0f} mm3")
    return it, mesh, asm.export_stones()


def expected(it, mesh, spec, second=None):
    volume = float(FC.Shells.of(mesh).volume.sum())
    return FC.Expected(category="ring", bodies=1, inner_diameter_mm=it.id_mm, karat="18k", colour="yellow",
                       stones=[FC.ReadStones(g.role, g.shape, g.count, g.size_rel) for g in spec.stones],
                       grams=W.weight_g(volume, "18k", "yellow"), second_diameter_mm=second)


def passes(name):
    """The finished ring through the final check: closed, one body, the finger's size, its walls and its stones."""
    it, mesh, stones = built(name)
    assert mesh.is_watertight, name
    results = FC.check_mesh(mesh, expected(it, mesh, RINGS[name], it.id_mm if name == "two_finger" else None), stones)
    bad = [r.line() for r in results if not r.ok]
    assert not bad, (name, bad)
    return it, mesh


def at_angle(mesh, deg):
    """The radial metal at `deg` from the head (towards +X): thickness per place along the finger, and those places."""
    band = FC.measure_band(mesh)
    i = int(np.argmin(np.abs(band.theta - (math.pi / 2 - math.radians(deg)))))
    return band, band.thickness[i], band.y


def runs(mesh, deg, y):
    """How many separate pieces of metal a ray from the finger axis at (deg from the head, y) passes."""
    a = math.radians(deg)
    out = np.array([math.sin(a), 0.0, math.cos(a)])
    hits = mesh.ray.intersects_location([[0.0, y, 0.0]], [out])[0]
    return len(hits) // 2


def width(mesh, deg):
    _, row, y = at_angle(mesh, deg)
    on = y[row > 0]
    return float(on.max() - on.min())


def test_every_type_passes_the_final_check():
    for name in RINGS:
        passes(name)


def test_cathedral_arches_stand_open_over_the_band():
    _, mesh = passes("cathedral")
    two = [y for deg in (18, 22) for y in np.arange(-2.0, 2.01, 0.2) if runs(mesh, deg, y) == 2]
    assert min(two, default=0) < 0 < max(two, default=0), "no band, window and arch on both sides"
    two_other = [y for deg in (-18, -22) for y in np.arange(-2.0, 2.01, 0.2) if runs(mesh, deg, y) == 2]
    assert min(two_other, default=0) < 0 < max(two_other, default=0), "an arch is missing on the other side"


def test_split_opens_at_the_head():
    _, mesh, _ = built("split", band_only=True)
    _, row, y = at_angle(mesh, 18)
    assert row[np.abs(y) < 0.5].max() == 0, "the arms closed the opening between them"
    assert row[y > 1.0].max() > 1.0 and row[y < -1.0].max() > 1.0, "an arm is missing"


def test_euro_is_flat_underneath():
    it, mesh, _ = built("euro", band_only=True)
    r0 = it.id_mm / 2
    depth = np.array([-mesh.ray.intersects_location([[x, 0.0, 0.0]], [[0.0, 0.0, -1.0]])[0][:, 2].min()
                      for x in np.linspace(-0.4 * r0, 0.4 * r0, 9)])
    assert depth.max() - depth.min() < 0.08, f"the underside is not flat: {np.round(depth, 2)}"
    assert depth.mean() > r0 + 1.0


def test_tapered_narrows_to_the_head():
    _, mesh, _ = built("tapered", band_only=True)
    assert width(mesh, 5) < 0.8 * width(mesh, 179), (width(mesh, 5), width(mesh, 179))


def test_knife_edge_has_its_ridge():
    _, mesh, _ = built("knife")
    _, row, y = at_angle(mesh, 90)
    on = y[row > 0]
    mid, half = (on.max() + on.min()) / 2, (on.max() - on.min()) / 2
    at = lambda f: float(row[np.argmin(np.abs(y - (mid + f * half)))])  # noqa: E731
    assert at(0.0) - at(0.7) > 0.4 and at(0.0) - at(-0.7) > 0.4, (at(-0.7), at(0.0), at(0.7))
    assert row.max() >= 1.4


def test_comfort_fit_domes_the_inside():
    it, mesh, _ = built("comfort")
    r0, half = it.id_mm / 2, width(mesh, 90) / 2
    inner = lambda y: float(mesh.ray.intersects_location([[0, y, 0]], [[1, 0, 0]])[0][:, 0].min())  # noqa: E731
    assert inner(0.0) - r0 < 0.03 and inner(0.8 * half) - r0 > 0.15, (inner(0.0) - r0, inner(0.8 * half) - r0)
    assert at_angle(mesh, 90)[1].max() >= 1.45


def twists(name):
    """(strands, turns) of a twisted band: its parameters, and the turns read back off the metal."""
    it, mesh, _ = built(name)
    p = next(e for e in it.elements if e.name == "shank").params
    band = FC.measure_band(mesh)
    row = band.thickness[:, int(np.argmin(np.abs(band.y - p["helix_r"])))]
    spectrum = np.abs(np.fft.rfft(row - row.mean()))
    return p, int(np.argmax(spectrum[1:]) + 1)


def test_twisted_and_rope_turn():
    for name, strands in (("twisted", 2), ("rope", 3)):
        p, seen = twists(name)
        assert p["strands"] == strands and seen in (p["turns"], strands * p["turns"]), (name, seen, p)


def test_stacked_shows_three_bands():
    _, mesh, _ = built("stacked")
    _, row, _ = at_angle(mesh, 90)
    on = row[row > 0]
    dips = sum(on[i] < on[i - 1] and on[i] <= on[i + 1] and on.max() - on[i] > 0.15 for i in range(1, len(on) - 1))
    assert dips == 2, (dips, np.round(on, 2))


def test_two_finger_check_measures_both_holes():
    it, mesh, _ = built("two_finger")
    spec = RINGS["two_finger"]
    ok = {r.name: r for r in FC.check_band(mesh, expected(it, mesh, spec, it.id_mm))}
    assert ok["ring.holes"].value == 2 and ok["ring.size"].ok and ok["ring.size.finger2"].ok
    wrong = expected(it, mesh, spec, it.id_mm + 0.5)
    bad = [r.name for r in FC.check_band(mesh, wrong) if not r.ok]
    assert bad == ["ring.size.finger2"], bad
    first = replace(wrong, inner_diameter_mm=it.id_mm + 0.5, second_diameter_mm=it.id_mm)
    assert [r.name for r in FC.check_band(mesh, first) if not r.ok] == ["ring.size"]
    one = built("comfort")[1]  # an ordinary ring ordered as a two-finger one
    lost = FC.check_band(one, expected(it, one, spec, it.id_mm))
    assert [(r.name, r.status, r.value) for r in lost] == [("ring.holes", "fail", 1)], lost


def test_signet_has_a_flat_hollowed_table():
    it, mesh, _ = built("signet")
    table = next(e for e in it.elements if e.name == "signet").params
    top = it.id_mm / 2 + table["top_above_finger"]
    flat = (mesh.face_normals[:, 2] > 0.999) & (np.abs(mesh.triangles_center[:, 2] - top) < 0.02)
    area, oval = float(mesh.area_faces[flat].sum()), math.pi / 4 * table["x"] * table["y"]
    assert 0.95 * oval < area < 1.02 * oval, (area, oval)
    z = np.sort(mesh.ray.intersects_location([[0, 0, 0]], [[0, 0, 1]])[0][:, 2])
    assert abs(float(z[-1] - z[0]) - 1.4) < 0.05 or table["top_above_finger"] - 1.4 > 0.5, z


if __name__ == "__main__":
    t0 = time.time()
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok {name}")
    print(f"all passed in {time.time() - t0:.0f} s")
