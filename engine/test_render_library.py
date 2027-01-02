"""Self-check of render/library.py and render/scene.py: gold at every angle (RENDER-12), a material for every stone the
shop sells (RENDER-09), the settings of every camera (RENDER-01, RENDER-08) and of the device (RENDER-04).
The parts that need Blender are skipped without it. Run: python engine/test_render_library.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import job as JOB  # noqa: E402
import render as R  # noqa: E402
import stone_policy as SP  # noqa: E402

L = R.LIB


def band() -> trimesh.Trimesh:
    b = trimesh.creation.annulus(8.6, 10.4, 2.6, sections=96)
    b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return b


def raises(error, call, *words) -> None:
    try:
        call()
    except error as e:
        assert all(w in str(e) for w in words), e
        return
    raise AssertionError(f"no {error.__name__}")


def test_gold_keeps_its_colour_at_grazing_angles():
    """RENDER-12. Given the wanted reflectance as its tint, the F82 metal multiplied it into Schlick's curve once more and
    every edge of the piece went brown."""
    for metal in ("au", "rh"):  # the renderer's model against the real metal's Fresnel curve, at every angle
        n, k = L.NK[metal]
        f0, tint = L.conductor_fresnel(n, k, 0.0), L.edge_tint(metal)
        for deg in (0, 30, 50, 60, 70, 75, 80, 82, 85):
            model, real = L.f82_reflectance(f0, tint, np.cos(np.radians(deg))), L.conductor_fresnel(n, k, deg)
            assert np.abs(model - real).max() < 0.03, (metal, deg, model, real)
    for karat in ("14k", "18k", "22k"):
        for colour in ("yellow", "rose", "white"):
            g = L.gold(karat, colour)
            at82 = L.f82_reflectance(g["f0"], g["edge_tint"], L.F82_COS)
            assert np.allclose(at82, g["f82"], atol=0.001), (karat, colour, at82, g["f82"])
            assert np.ptp(at82) <= np.ptp(g["f0"]) + 1e-6, "gold pales towards the edge, it never browns"
            assert colour == "white" or at82[0] > at82[1] > at82[2], f"a violet rim on {karat} {colour}: {at82}"


def test_every_stone_sold_has_its_own_material():
    seen = {}
    for stone, row in SP.STONE_TYPES.items():
        for colour in [c for c in row["colours"] if c != "any"]:
            key = L.gem_key(JOB.gem_material(stone, colour))
            assert key in L.GEMS, (stone, colour, key)
            seen[stone, colour] = key
            assert ("diamond" in key) == (row["family"] == "diamond"), f"{colour} {stone} rendered as {key}"
            tint = L.GEMS[key].get("body") or L.GEMS[key]["absorb"]
            assert colour != "colourless" or np.ptp(tint) < 0.05, f"a colourless {stone} rendered as {key}"
    assert seen["garnet", "red"] == "garnet" and seen["garnet", "red"] != seen["garnet", "green"]
    for name in ("onyx", "pearl", "garnet", "opal", "turquoise"):
        assert L.gem_key(name) == name, name
    assert "body" in L.gem("onyx") and "body" in L.gem("pearl"), "opaque stones are not glass"
    raises(ValueError, lambda: L.gem_key("unobtainium"), "unobtainium")


def test_every_camera_has_what_the_scene_reads():
    """A turntable camera lacked the sweep's pose and Blender stopped on it (RENDER-08); a camera under the floor showed
    the inside of the white sweep and nothing of the piece (RENDER-01)."""
    with tempfile.TemporaryDirectory() as d:
        views = [*R.VIEWS["ring"], *R.UNDER_VIEWS["ring"]]
        cfg = R.build_scene(R.RenderJob(band(), [], "gold_18k_yellow", kind="ring", preset="check", views=views, turntable=3),
                            Path(d) / "w", Path(d) / "o")
        json.dumps(cfg)
        assert len(cfg["cameras"]) == len(views) + 3
        for c in cfg["cameras"]:
            assert np.shape(c["cyc_matrix"]) == (4, 4) and np.shape(c["world_rotation"]) == (3, 3), c["name"]
        hidden = {c["name"] for c in cfg["cameras"] if not c["sweep"]}
        assert hidden == set(R.UNDER_VIEWS["ring"]), hidden


def test_the_device_is_a_setting():
    keep = {k: os.environ.pop(k, None) for k in ("JEWELRY_CYCLES_DEVICE", "JEWELRY_RENDER_THREADS")}
    try:
        assert R.render_device() == "CPU" and R.render_threads() == 0, "never a GPU unless someone asks for it"
        os.environ["JEWELRY_CYCLES_DEVICE"] = "gpu"
        assert R.render_device() == "GPU"
        os.environ["JEWELRY_CYCLES_DEVICE"] = "tpu"
        raises(ValueError, R.render_device, "TPU")
    finally:
        os.environ.pop("JEWELRY_CYCLES_DEVICE", None)
        os.environ.update({k: v for k, v in keep.items() if v is not None})


def test_a_failed_blender_run_says_why():
    with tempfile.TemporaryDirectory() as d:
        cfg = {"name": "ring", "cameras": [{"name": "hero"}]}
        crash = [sys.executable, "-c", "import sys; print('out of memory in kernel'); sys.exit(3)"]
        raises(R.BlenderError, lambda: R.run_scene(crash, cfg, Path(d)), "ring", "hero", "code 3", "out of memory")


def test_a_flat_piece_in_the_cad_frame_stands_up_facing_the_camera():
    """A CAD necklace (front +Z, top +Y: cad/necklaces.py) was drawn lying on its back: conventional=True skipped the pose."""
    plate = trimesh.creation.box((10.0, 6.0, 1.0))
    face = trimesh.creation.box((1.0, 1.0, 1.0)).apply_translation([0, 0, 1.0])       # a mark on the front
    bail = trimesh.creation.box((2.0, 2.0, 1.0)).apply_translation([0, 4.0, 0])       # and one at the top
    mesh = trimesh.util.concatenate([plate, face, bail])
    n = len(plate.vertices)

    def drawn(kind):
        with tempfile.TemporaryDirectory() as d:
            R.build_scene(R.RenderJob(mesh, [], "gold_18k_yellow", kind=kind, preset="preview", views=["front"],
                                      conventional=True), Path(d) / "work", Path(d) / "out")
            V = np.load(Path(d) / "work" / "metal.npz")["V"].astype(float)
        return V[:n].mean(0), V[n:n + len(face.vertices)].mean(0), V[n + len(face.vertices):].mean(0), V

    for kind in ("pendant", "earring", "brooch"):
        at, front, top, V = drawn(kind)
        assert np.allclose(front - at, [0, -1, 0], atol=1e-4), (kind, "the front looks at the camera (-Y)", front - at)
        assert np.allclose(top - at, [0, 0, 4], atol=1e-4), (kind, "the top is up", top - at)
        assert abs(V[:, 2].min()) < 1e-4, (kind, "it stands on the floor")
    for kind in ("ring", "bracelet"):        # a ring is in the frame already, a bracelet lies flat: neither is turned
        at, front, top, _ = drawn(kind)
        assert np.allclose(front - at, [0, 0, 1], atol=1e-4) and np.allclose(top - at, [0, 4, 0], atol=1e-4), kind


# --- with Blender ------------------------------------------------------------------------------------------------

def small(views, turntable=0, **preset) -> R.RenderJob:
    R.PRESETS["preview"] = {**R.PRESETS["preview"], "size": 160, "samples": 8, **preset}
    return R.RenderJob(band(), [], "gold_18k_yellow", kind="ring", preset="preview", views=views, name="t",
                       conventional=True, turntable=turntable)


def blender_view_from_below_shows_the_piece():
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        row = R.render(small(["underside"]), Path(d))["views"][0]
        assert row["look"]["seen"] > R.MIN_SEEN and row["look"]["outline"] > 0.9, row
        im = np.asarray(Image.open(Path(d) / row["png"]).convert("RGB"), float) / 255
        assert np.ptp(im.mean(-1)) > 0.3, "a blank picture"


def blender_turntable_runs():
    with tempfile.TemporaryDirectory() as d:
        rep = R.render(small(["hero"], turntable=2), Path(d), judge=False)
        assert (Path(d) / rep["turntable"]["gif"]).stat().st_size > 0


def blender_says_when_the_gpu_is_missing():
    os.environ["JEWELRY_CYCLES_DEVICE"] = "GPU"
    try:
        with tempfile.TemporaryDirectory() as d:
            raises(R.BlenderError, lambda: R.render(small(["hero"]), Path(d)), "GPU")
    finally:
        del os.environ["JEWELRY_CYCLES_DEVICE"]



if __name__ == "__main__":
    here = dict(globals())
    for f in [v for k, v in here.items() if k.startswith("test_")]:
        f()
        print(f"ok {f.__name__}")
    if R.find_blender() is None:
        assert not os.environ.get("REQUIRE_BLENDER"), "CI installs Blender for this test, and it was not found"
        print("Blender not available: 3 render checks skipped (run render/setup.sh to enable)")
    else:
        for f in [v for k, v in here.items() if k.startswith("blender_")]:
            f()
            print(f"ok {f.__name__}")
    print("test_render_library: OK")
