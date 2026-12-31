"""The seat builders' housekeeping: tool meshes no finer than the print needs (STONES-17), the finger hole of the right
piece (STONES-20) and one photo-pose search per detection (STONES-21)."""
import sys
import weakref
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seat_detect as sd
import seat_stones as SS
import seats as S

UP = S.frame_at([0, 0, 0], [0, 0, 1], [1, 0, 0])


def triangles(st):
    return sum(m.num_tri() for part in (st.bases, st.cutters, st.retainers, st.post_cutters) for m in part)


def test_melee_heads_are_light():
    halo = S.halo_head(6.5, 1.2, UP, karat=18)
    assert triangles(halo) < 130_000, triangles(halo)  # 802 k at the centre stone's tessellation
    d = S.bead_diameter(1.2)
    fine = S._cached("bead", d, S.RULES["bead_height"], S.RULES["bead_embed"])
    used = S._cached("bead", d, S.RULES["bead_height"], S.RULES["bead_embed"], tess=S.bead_tess(d))
    assert used.num_tri() < fine.num_tri() / 4
    v = np.asarray(used.to_mesh().vert_properties)[:, :3]
    f = np.asarray(used.to_mesh().tri_verts)
    c = v[f].mean(1)
    side = (np.ptp(v[f][:, :, 2], axis=1) > 0.05) & (np.abs(np.hypot(c[:, 0], c[:, 1]) - d / 2) < 0.02)
    assert side.any() and (d / 2 - np.hypot(c[side, 0], c[side, 1])).max() <= 0.005


def test_bore_belongs_to_its_points():
    """Keyed by a bare id(), 49 of 50 pieces got an earlier piece's bore: a freed array's id goes to the next one."""
    asked = []
    keep = SS.J.find_bore
    SS.J.find_bore = lambda pts: asked.append(len(pts)) or None
    try:
        pts, other = np.zeros((500, 3)), np.zeros((600, 3))
        SS._bore_of(pts), SS._bore_of(pts), SS._bore_of(other)
        assert asked == [500, 600], "once a piece"
        held = weakref.ref(other)
        del other
        assert held() is not None, "the remembered piece's id could be given to another"
    finally:
        SS.J.find_bore = keep


def test_the_photo_pose_is_searched_once():
    ball = trimesh.creation.icosphere(subdivisions=5, radius=6.0)
    F = sd.bump_field(ball)
    sd.texture_energy(F)
    n = len(F.P)
    none = np.zeros(n, bool)
    view = {"pave": none, "metal": none, "seen": none, "info": {}}
    keep = sd.photo_view
    sd.photo_view = lambda *a: (_ for _ in ()).throw(AssertionError("the pose was searched again"))
    try:
        _lab, _info, got = sd.pave_label(ball, F, photo=np.zeros((4, 4, 3), np.uint8), view=view)
    finally:
        sd.photo_view = keep
    assert got is view


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all stone tool checks passed")
