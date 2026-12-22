"""Pavé on a sculpted figure surface: cad/sculpt.py builds a synthetic curved organic sheet, surface_pave paves a
region of it, and the finished solid is measured against the sculpted carrier. No network, no Tripo.
Run from engine/:  uv run python cad/test_sculpt_pave.py"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# run from engine/cad: this folder must not shadow the standard library (cad/types.py vs `types`)
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]
sys.path.insert(0, str(HERE.parent))

import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

import export  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402
from cad import quality as Q  # noqa: E402
from cad import sculpt as S  # noqa: E402

D = 1.0
SKIN = 0.8
# A seat must lie on the carrier within this: the bound engine/test_surface_pave.py holds surface_pave to on its
# dome ("seats on the surface", |seat radius - R_OUT| < 0.03). + is floating, - is sunk.
ON_CARRIER_MM = 0.03


def sketch_sheet(nu: int = 201, nv: int = 161, thick: float = 1.6, noise: float = 0.008) -> trimesh.Trimesh:
    """A closed 10 x 8 leaf-like sheet: domed both ways with a gentle wave, lumpy like an AI sketch."""
    u, v = np.meshgrid(np.linspace(-5, 5, nu), np.linspace(-4, 4, nv), indexing="ij")
    z = -(u * u / 18 + v * v / 14) + 0.25 * np.sin(0.9 * u) * np.cos(0.8 * v)
    z = z + np.random.default_rng(0).normal(0, noise, z.shape)
    V = np.concatenate([np.stack([u, v, z], -1).reshape(-1, 3), np.stack([u, v, z - thick], -1).reshape(-1, 3)])
    n = nu * nv
    i = np.arange(n).reshape(nu, nv)
    a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    top = np.concatenate([np.c_[a, b, c], np.c_[a, c, d]])
    loop = np.concatenate([i[:, 0], i[-1, 1:], i[::-1, -1][1:], i[0, ::-1][1:-1]])
    nxt = np.roll(loop, -1)
    sides = np.concatenate([np.c_[nxt, loop, loop + n], np.c_[nxt, loop + n, nxt + n]])
    m = trimesh.Trimesh(V, np.concatenate([top, top[:, ::-1] + n, sides]), process=False)
    assert m.is_watertight and m.is_winding_consistent and m.volume > 0, "the synthetic sketch is not a solid"
    return m


def height_over(carrier: trimesh.Trimesh, pts) -> np.ndarray:
    """Signed distance of each point from the carrier surface (+ outside the metal)."""
    foot, dist, fid = trimesh.proximity.closest_point(carrier, pts)
    return dist * np.sign(np.einsum("ij,ij->i", np.asarray(pts) - foot, carrier.face_normals[fid]))


def metal_top_round_seats(metal, setting, carrier) -> list:
    """Per stone: the finished metal's top just outside the seat cone (radius 0.44 D, clear of bead pins), as its
    height over the carrier. This is the surface the setter sees round each stone."""
    meta = setting.meta
    beads = np.array([f[:3, 3] for f in meta["bead_frames"]])
    axes = np.array([f[:3, 2] for f in meta["bead_frames"]])
    ang = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    out = []
    for k, (f, d) in enumerate(zip(meta["seat_frames"], meta["sizes"])):
        ring = f[:3, 3] + 0.44 * d * (np.cos(ang)[:, None] * f[:3, 0] + np.sin(ang)[:, None] * f[:3, 1])
        rel = ring[:, None] - beads[None]
        lateral = np.linalg.norm(rel - (rel * axes[None]).sum(-1, keepdims=True) * axes[None], axis=2).min(1)
        ring = ring[lateral > meta["bead_d"] / 2 + 0.05]
        assert len(ring) >= 6, f"stone {k}: only {len(ring)} probes clear of its beads"
        n = f[:3, 2]
        iv = sp.metal_intervals(metal, ring + 0.6 * n, np.tile(-n, (len(ring), 1)), reach=2.0)
        bare = sum(not i for i in iv)
        assert not bare, f"stone {k}: no metal under {bare} of {len(ring)} probes round its seat"
        out.append(height_over(carrier, ring + 0.6 * n - np.array([i[0][0] for i in iv])[:, None] * n))
    return out


def test_pave_on_sculpted_sheet():
    t0 = time.time()
    carrier, rep = S.sculpt_mesh(sketch_sheet(), ring=False)
    assert rep["guards"]["ok"], f"sculpt guards: {rep['guards']}"
    print(f"   sculpt {time.time() - t0:.1f}s, {len(carrier.faces)} faces, {rep['guards']}")

    c, nrm = carrier.triangles_center, carrier.face_normals
    mask = (np.abs(c[:, 0]) < 3.6) & (np.abs(c[:, 1]) < 2.8) & (nrm[:, 2] > 0.5)
    t1 = time.time()
    # seat_depth 0: a sculpted surface is the metal itself (surface_pave's docstring)
    # fill_sizes off: surface_pave can leave a small gap-fill stone with beads that do not reach its girdle, with or
    # without sculpting (defect in surface_pave.bead_sites, not this module)
    st = sp.surface_pave(sp.SurfaceRegion(carrier, mask), D, skin=SKIN, seat_depth=0.0, fill_sizes=())
    report = st.meta["report"]
    metal, chips = sp.apply(carrier, [st])
    print(f"   pave {time.time() - t1:.1f}s, chips dropped {chips}, {report}")
    assert report["stones"] >= 20, f"only {report['stones']} stones on a {report['region_area_mm2']} mm² region"

    # closed: one manifold solid
    man = seats.trimesh_to_manifold(metal)
    assert metal.is_watertight and metal.is_winding_consistent, "paved metal is not closed"
    assert man.status() == m3d.Error.NoError and len(man.decompose()) == 1, (man.status(), len(man.decompose()))

    # the delivered stones (girdle position as engine/parts.py hands them to the 3DM)
    stones = [export.Stone("round", (float(d),), tuple(f[:3, 3] + f[:3, 2] * seats.girdle_height(d, kind)),
                           tuple(f[:3, 2]), "pave") for d, f, kind in st.stones]
    lift = np.array([seats.girdle_height(d, kind) for d, _, kind in st.stones])
    h = height_over(carrier, np.array([s.position for s in stones])) - lift
    print(f"   stone height over carrier: min {h.min():+.4f} max {h.max():+.4f} mm (limit ±{ON_CARRIER_MM})")
    bad = np.nonzero(np.abs(h) > ON_CARRIER_MM)[0]
    assert not len(bad), f"{len(bad)} of {len(h)} stones float or sink: {dict(zip(bad.tolist(), h[bad].round(3)))}"

    top = metal_top_round_seats(metal, st, carrier)
    allp = np.concatenate(top)
    print(f"   metal round the seats over carrier: {len(allp)} probes, min {allp.min():+.4f} p50 "
          f"{np.median(allp):+.4f} max {allp.max():+.4f} mm")
    off = {k: round(float(t[np.argmax(np.abs(t))]), 3) for k, t in enumerate(top) if np.abs(t).max() > ON_CARRIER_MM}
    assert not off, f"metal round {len(off)} of {len(top)} seats leaves the carrier by more than {ON_CARRIER_MM}: {off}"

    # the CAD quality gate's grading (sunk, floating, cradled, retained, clashes) and its limits
    g = Q.stone_checks(man, stones, expected=report["stones"])
    shares = [r["metal_share"] for r in g["rows"]]
    print(f"   quality gate: pass {g['pass']}, metal share max {max(shares):.4f} (sunk > {Q.STONE['sunk']}), "
          f"min contacts {min(r['contacts'] for r in g['rows'])}, max gap {max(r['max_gap_deg'] for r in g['rows'])}°, "
          f"clashes {len(g['clashes'])}")
    assert g["pass"], g["problems"][:10]


def main():
    t0 = time.time()
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    for t in tests:
        t1 = time.time()
        t()
        print(f"ok {t.__name__} {time.time() - t1:.1f}s")
    print(f"{len(tests)} passed in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
