"""Offline self-check of the picture check (render_judge.matrix_check, render.matrix_verdict, RENDER-02): a correct
picture of each gold passes, and every planted failure of it is blocked. The picture is a polished torus mirroring the
library's own light tent in the library's own gold, developed like a render. Run: python engine/test_render_check.py"""
import itertools
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import render as R  # noqa: E402
import render_judge as RJ  # noqa: E402
import render_schedule as RS  # noqa: E402
from bench import finish  # noqa: E402

SIZE = 512
LIB = R.LIB


def torus(colour: str, karat: str = "18k") -> tuple[np.ndarray, np.ndarray]:
    """(display RGB 0-1, piece mask) of a gold torus seen along its axis."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    r = np.hypot(xx, yy)
    t = (r - 0.32) / 0.06
    piece = np.abs(t) < 1
    rad = np.clip(t, -1, 1)
    n = np.stack([rad * xx / np.maximum(r, 1e-6), -rad * yy / np.maximum(r, 1e-6), np.sqrt(1 - rad ** 2)], -1)
    el = np.radians(LIB.ENV_REF_EL)  # the camera of the tent: on -Y, this far above the horizon
    right, back = np.array([1.0, 0, 0]), np.array([0, -np.cos(el), np.sin(el)])
    axes = np.stack([right, np.cross(back, right), back])
    normal = n @ axes
    out = 2 * (normal @ back)[..., None] * normal - back  # the mirrored direction
    env = LIB.tent_envmap("tent", 1024)[..., 0]
    row = ((np.arcsin(np.clip(out[..., 2], -1, 1)) / np.pi + 0.5) * env.shape[0]).astype(int).clip(0, env.shape[0] - 1)
    col = ((0.5 - np.arctan2(out[..., 1], out[..., 0]) / (2 * np.pi)) * env.shape[1]).astype(int) % env.shape[1]
    linear = env[row, col][..., None] * np.array(LIB.gold(karat, colour)["f0"])
    img = np.full((SIZE, SIZE, 3), LIB.BACKGROUND_DISPLAY)
    img[piece] = R.agx_gold(linear[piece] * 2.0 ** R.sweep_exposure(R.SWEEP_RADIANCE))
    return img, piece


def flat(img, piece, colour):
    out = img.copy()
    out[piece] = np.median(img[piece], axis=0)
    return out


def noisy(img, piece, colour):
    out = img.copy()
    out[piece] += np.random.default_rng(3).normal(0, 0.12, (int(piece.sum()), 1))
    return out


def painted(value):
    def paint(img, piece, colour):
        out = img.copy()
        out[piece] = value
        return out
    return paint


def missing(img, piece, colour):
    return np.full_like(img, LIB.BACKGROUND_DISPLAY)


def half_missing(img, piece, colour):
    out = img.copy()
    out[:, : SIZE // 2] = LIB.BACKGROUND_DISPLAY
    return out


def part_black(img, piece, colour):
    """65 % of the metal black, the rest as it was."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    out = img.copy()
    out[piece & ((np.arctan2(yy, xx) + np.pi) / (2 * np.pi) < 0.65)] = 0.02
    return out


FAILURES = {"most of it black": part_black, "black": painted(0.0), "near black": painted(0.03), "flat": flat, "noisy": noisy, "grey plastic": painted(0.5),
            "missing": missing, "half missing": half_missing}


def plate(colour: str, level: float, boxes, graded: bool = False):
    """The correct torus with flat faces beside it that mirror a `level` of the sweep's white: at 0.15 gold shows as
    (107, 88, 54), the dark olive-brown measured on a face seen straight on into the gap between the tent's cards
    ((102, 88, 60) on the name pendant of 23 December); 1.0 is a lit card. `graded`: the same dark,
    running to light across the face, as a curved surface mirrors a black flag."""
    img, piece = torus(colour)
    img, piece = img.copy(), piece.copy()
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    f0 = np.array(LIB.gold("18k", colour)["f0"])
    for cx, cy, half in boxes:
        m = (np.abs(xx - cx) < half) & (np.abs(yy - cy) < half)
        light = np.full(int(m.sum()), level * LIB.SWEEP_WHITE)
        if graded:
            light = light * 2.0 ** ((xx[m] - cx + half) / (2 * half) * 8.0)
        img[m] = R.agx_gold(light[:, None] * f0 * 2.0 ** R.sweep_exposure(R.SWEEP_RADIANCE))
        piece |= m
    return img, piece


def test_a_dark_flat_face_blocks():
    one, many = [(0.0, 0.0, 0.13)], [(x, y, 0.045) for x in (-0.11, 0.0, 0.11) for y in (-0.11, 0.0, 0.11)]
    for colour in ("yellow", "rose", "white"):
        for name, boxes in (("one face", one), ("many faces", many)):
            c = check(*plate(colour, 0.15, boxes), colour)
            assert [f for f in c.failures if f.startswith("dark_flat")], (colour, name, c.failures, c.values)
            for level, graded in ((1.0, False), (0.15, True)):
                c = check(*plate(colour, level, boxes, graded), colour)
                assert not [f for f in c.failures if f.startswith("dark_flat")], (colour, name, level, graded, c.values)


def test_only_the_flags_behind_the_piece_are_dark_in_the_tent():
    """Gold keeps its hue at any brightness: a face that mirrors a dark part of the tent reads olive-brown. The tent turns
    with the camera, so this holds for every view. Dark is left only behind the piece, low and high, where a face shows
    the lens a grazing edge; everywhere else above the table (itself lit, 1.2) there is light, clear of the horizon."""
    env = LIB.tent_envmap("tent", 720)[..., 0] / LIB.SWEEP_WHITE
    h, w = env.shape
    el = ((np.arange(h) + 0.5) / h * 180 - 90)[:, None] * np.ones((1, w))
    phi = (0.5 - (np.arange(w) + 0.5) / w) * 2 * np.pi
    az = np.degrees(np.arctan2(np.cos(phi), -np.sin(phi)))[None, :] * np.ones((h, 1))   # 0: from the camera
    behind = np.abs((az - 180 + 180) % 360 - 180) < 55
    flagged = behind & ((el < 4) | (el > 47))
    least = float(env[(el > -30) & ~flagged].min())
    assert least >= 0.25, f"a direction of the tent shows {least:.2f} of the sweep's white"
    assert float(env[flagged].min()) < 0.1, "no black flag: polished metal needs its dark edges"


def check(img: np.ndarray, piece: np.ndarray, ordered: str) -> RJ.PreCheck:
    pixels = (np.clip(img, 0, 1) * 255).round().astype(np.uint8)
    return RJ.matrix_check(RJ.look_metrics(pixels, mask=piece, neutral=ordered == "white", metal=piece), ordered)


def test_each_gold_passes_as_itself_only():
    for karat, shown in itertools.product(("14k", "18k", "21k", "22k"), ("yellow", "rose", "white")):
        img, piece = torus(shown, karat)
        for ordered in ("yellow", "rose", "white"):
            c = check(img, piece, ordered)
            assert c.passed == (shown == ordered), (karat, shown, ordered, c.failures, c.values)


def test_every_planted_failure_blocks():
    for colour in ("yellow", "rose", "white"):
        img, piece = torus(colour)
        for name, plant in FAILURES.items():
            c = check(plant(img, piece, colour), piece, colour)
            assert not c.passed, f"{name} {colour} gold passed: {c.values}"


def test_view_verdict_blocks_a_piece_the_camera_did_not_see():
    """matrix_verdict compares what the renderer saw with the posed meshes: a view without the piece used to pass its
    look on whatever was in the frame."""
    img, piece = torus("yellow")
    half = piece.copy()
    half[:, : SIZE // 2] = False
    none = np.zeros_like(piece)
    saved = R.piece_mask, R.seen_masks
    cfg, cam = {"metal": "gold_18k_yellow", "preset": "preview", "objects": []}, {"name": "hero"}
    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / "hero.png"
        Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(png)
        try:
            R.piece_mask = lambda *a: piece
            seen = lambda m: setattr(R, "seen_masks", lambda *a: (none, m)) or R.matrix_verdict(cfg, cam, png, False)  # noqa: E731
            assert not [f for f in seen(piece)["failures"] if f.startswith("seen")]
            assert not [f for f in seen(ndimage.binary_erosion(piece))["failures"] if f.startswith("seen")], "one edge pixel"
            assert [f for f in seen(half)["failures"] if f.startswith("seen")]
        finally:
            R.piece_mask, R.seen_masks = saved


def stone(rgb, spread: float = 0.6) -> np.ndarray:
    """A stone as a picture shows it: facets from bright to dark around `rgb` (0-1)."""
    shade = 1 + spread * (np.random.default_rng(5).random((40, 40, 1)) - 0.5)
    return np.clip(np.array(rgb) * shade, 0, 1)


def test_a_stone_that_lost_its_look_blocks():
    """RJ-08: every stone black, grey or pink was called a catalogue picture."""
    flat_of = lambda rgb: np.full((40, 40, 3), rgb)  # noqa: E731
    good = {"diamond": stone((0.75, 0.76, 0.78)), "ruby": stone((0.75, 0.08, 0.2)), "sapphire": stone((0.15, 0.3, 0.8)),
            "onyx": stone((0.35, 0.35, 0.36), 1.2), "pearl": flat_of((0.95, 0.94, 0.92)),
            "turquoise": flat_of((0.25, 0.8, 0.75))}
    bad = {"black": flat_of((0.02, 0.02, 0.02)), "grey": flat_of((0.5, 0.5, 0.5)), "pink": stone((1.0, 0.41, 0.71))}
    seen = np.ones((40, 40), bool)
    for key, picture in good.items():
        assert not RJ.stone_failures(picture, seen, finish.material(key)), (key, RJ.stone_failures(picture, seen, finish.material(key)))
    for key in good:
        for name, picture in bad.items():
            if (key, name) in (("ruby", "pink"), ("pearl", "grey")):  # a pale ruby; a grey pearl is a pearl
                continue
            assert RJ.stone_failures(picture, seen, finish.material(key)), f"{name} {key} passed"


def test_the_view_verdict_looks_at_each_stone():
    img, piece = torus("yellow")
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    gem = np.hypot(xx, yy + 0.32) < 0.05
    saved = R.piece_mask, R.seen_masks, R.mesh_silhouette, R.object_masks
    cfg = {"metal": "gold_18k_yellow", "preset": "preview", "objects": [{"name": "gem_diamond", "mesh": "stone"}]}
    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / "hero.png"
        img[gem] = 0.0
        Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(png)
        try:
            R.piece_mask = lambda *a: piece
            R.seen_masks = lambda *a: (gem, piece & ~gem)
            R.mesh_silhouette = lambda *a: gem
            R.object_masks = lambda *a: (None, None)
            fails = R.matrix_verdict(cfg, {"name": "hero"}, png, True)["failures"]
        finally:
            R.piece_mask, R.seen_masks, R.mesh_silhouette, R.object_masks = saved
    assert [f for f in fails if f.startswith("diamond stones")], fails


def test_a_mostly_black_ring_blocks():
    img, piece = torus("yellow")
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    black = piece & ((np.arctan2(yy, xx) + np.pi) < 0.65 * 2 * np.pi)
    img[black] = 0.02
    assert [f for f in check(img, piece, "yellow").failures if f.startswith("dark_share")]


def test_a_brooch_is_shown_as_worn_front_and_back():
    plate = trimesh.creation.box([20, 30, 2])
    pin = trimesh.creation.box([1, 20, 1])
    pin.apply_translation([0, 0, -3])
    mesh = trimesh.util.concatenate([plate, pin])
    M = R.pose_matrix(mesh, "brooch")
    face, back = (trimesh.transform_points(m.vertices, M) for m in (plate, pin))
    assert np.allclose(np.ptp(face, axis=0), [20, 2, 30]), "width across, height up, as the file draws it"
    assert back[:, 1].min() > face[:, 1].max(), "the pin is behind: the camera in front is at -Y"
    views = R.VIEWS["brooch"]
    assert len(views) >= 6 and {"front", "back", "back_three_quarter"} <= set(views), views
    for kind_keyed in (R.ALT_VIEWS, R.UNDER_VIEWS, R.HERO_VIEWS, R.TURNTABLE_ELEVATION, RS.CHECK_VIEWS):
        assert "brooch" in kind_keyed


def test_a_stone_in_the_finger_hole_is_not_held():
    """RENDER-03: the hole of a ring used to count as metal."""
    _, band = torus("yellow")
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    loose = np.hypot(xx, yy) < 0.05
    assert RJ.gem_containment(loose, band) == 0.0
    seated = np.hypot(xx, yy + 0.32) < 0.08
    assert RJ.gem_containment(seated & ~band, band) == 1.0


def test_a_vision_reject_blocks_the_view():
    """RENDER-16: the rubric's opinion was not read in the default studio."""
    class Rubric:
        def __init__(self, gems):
            self.gems = gems

        def judge_render(self, image, metal, has_stones, key=None):
            scores = dict.fromkeys(RJ.RENDER_CRITERIA, 5) | {"gem_realism": self.gems}
            return RJ.RenderJudgment(scores, "catalogue", reason="stones missing")

    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / "hero.png"
        Image.new("RGB", (64, 64)).save(png)
        judged = lambda verdict, gems: R.vision_row({"view": "hero", "verdict": verdict, "failures": []},  # noqa: E731
                                                    Rubric(gems), png, "18k yellow gold", True, "t")
        assert judged("catalogue", 5)["verdict"] == "catalogue"
        bad = judged("catalogue", 1)
        assert bad["verdict"] == "reject" and bad["failures"] == ["vision: stones missing"], bad
        assert judged("reject", 5)["verdict"] == "reject", "the rubric never rescues a measured reject"
    views = R.vision_views([{"name": "side"}, {"name": "top"}, {"name": "hero"}], "ring")
    assert views == ["hero", "side"], views

def test_the_piece_mask_is_every_silhouette_and_the_views_keep_their_names():
    """The mask is kept packed to bits for the second check of a view, and views are worked on several at once: neither
    may change a pixel or hand one view another's answer."""
    cam = {"location": [0.0, -50.0, 0.0], "rotation": [[1, 0, 0], [0, 0, -1], [0, 1, 0]], "lens_mm": 100.0,
           "sensor_mm": 36.0, "shift": [0.0, 0.0]}
    with tempfile.TemporaryDirectory() as tmp:
        objects, shape = [], (90, 131)  # not square, and not a whole number of bytes a row
        for i, x in enumerate((-3.0, 4.0)):
            box = trimesh.creation.box((3.0, 3.0, 3.0))
            box.apply_translation((x, 0.0, 0.0))
            path = f"{tmp}/{i}.npz"
            np.savez(path, V=box.vertices, F=box.faces)
            objects.append({"mesh": path})
        each = [R.silhouette_mask(np.load(o["mesh"])["V"], np.load(o["mesh"])["F"], cam, shape) for o in objects]
        assert each[0].any() and each[1].any() and not (each[0] & each[1]).any()
        for _ in range(2):  # the second from the store
            got = R.piece_mask({"objects": objects}, cam, shape)
            assert got.dtype == bool and np.array_equal(got, each[0] | each[1])
    cameras = [{"name": f"v{i}", "wait": (5 - i) / 100} for i in range(6)]  # the last is done first
    done = R.per_view(lambda c: time.sleep(c["wait"]) or c["name"].upper(), cameras)
    assert list(done.items()) == [(f"v{i}", f"V{i}") for i in range(6)]


def test_stones_painted_over_block_the_view():
    """A stone's pixels were never looked at: black, flat grey and pink diamonds passed (RJ-08)."""
    img, piece = torus("yellow")
    yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    stones = np.zeros_like(piece)
    for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):
        stones |= np.hypot(xx - 0.32 * np.cos(a), yy - 0.32 * np.sin(a)) < 0.045
    facets = np.random.default_rng(1).uniform(0.3, 0.95, (SIZE // 8, SIZE // 8)).repeat(8, 0).repeat(8, 1)
    cut = img.copy()
    cut[stones] = facets[stones][:, None]
    one = stones & (np.hypot(xx - 0.32, yy) < 0.045)
    planted = {"black": 0.0, "flat grey": 0.5, "pink": (1.0, 0.1, 0.8)}
    saved = R.piece_mask, R.seen_masks, R.object_masks, R.mesh_silhouette
    cam = {"name": "hero"}
    cfg = {"metal": "gold_18k_yellow", "preset": "preview",
           "objects": [{"name": "gem_diamond", "mesh": "", "material": {"type": "gem"}}]}
    with tempfile.TemporaryDirectory() as d:
        def stone_fails(picture, config=cfg):
            png = Path(d) / "hero.png"
            Image.fromarray((np.clip(picture, 0, 1) * 255).round().astype(np.uint8)).save(png)
            return [f for f in R.matrix_verdict(config, cam, png, True)["failures"] if "stones " in f]
        try:
            R.piece_mask = lambda *a: piece
            R.seen_masks = lambda *a: (stones, piece & ~stones)
            R.object_masks = lambda *a: (stones, piece & ~stones)
            R.mesh_silhouette = lambda *a: stones
            assert not stone_fails(cut)
            for name, value in planted.items():
                out = cut.copy()
                out[stones] = value
                assert stone_fails(out), name
            out = cut.copy()
            out[one] = 0.0
            assert stone_fails(out), "one black stone of twelve"
            ruby = cfg | {"objects": [{"name": "gem_ruby", "mesh": "", "material": {"type": "gem"}}]}
            out[stones] = planted["pink"]
            assert stone_fails(out, ruby), "a ruby painted magenta"
        finally:
            R.piece_mask, R.seen_masks, R.object_masks, R.mesh_silhouette = saved


def test_a_broad_flat_face_is_lit_and_nothing_else_is_relit():
    """A mirror-flat face shows one patch of the tent: on a pendant's hero view that was the black flag (dark .72)."""
    disc = trimesh.creation.cylinder(radius=10, height=1.4, sections=64)
    disc.apply_transform(R.pose_matrix(disc, "pendant"))
    ring = trimesh.creation.torus(9, 1.2, major_sections=64, minor_sections=32)
    cam = lambda mesh, view: R.fit_camera(mesh.vertices, view, *R.VIEWS["pendant"][view], fill=R.MATRIX_FILL,
                                          aspect_range=(1.0, 1.0))
    hero = cam(disc, "hero")
    before = R.face_levels(disc, hero, np.eye(3))
    assert (before < R.FACE_DARK).mean() > .5, "the fault this test is about is gone: look again"
    turn = R.tent_turn(disc, hero)
    after = R.face_levels(disc, hero, turn)
    assert (after < R.FACE_DARK).mean() < .05 and R._spread(after) >= R.FACE_GRADIENT_SET, after
    top = cam(disc, "high")                                                     # one even colour: the white table
    assert R._spread(R.face_levels(disc, top, np.eye(3))) < R.FACE_GRADIENT
    assert R._spread(R.face_levels(disc, top, R.tent_turn(disc, top))) >= R.FACE_GRADIENT_SET
    assert np.allclose(R.tent_turn(disc, cam(disc, "front")), np.eye(3))        # it was lit: left alone
    assert np.allclose(R.tent_turn(ring, cam(ring, "hero")), np.eye(3))         # no broad flat face


if __name__ == "__main__":
    for f in [v for k, v in dict(globals()).items() if k.startswith("test_")]:
        f()
        print(f"ok {f.__name__}")
    print("test_render_check: OK")
