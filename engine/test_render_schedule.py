"""Offline self-check of engine/render_schedule.py (RENDER-05, RENDER-06, RENDER-07): what is rendered when, shared by
several runners, resumed after a stop, and reported when a picture fails. Blender's render() is stubbed.
Run: python engine/test_render_schedule.py"""
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import render as R  # noqa: E402
import render_schedule as RS  # noqa: E402


class FakeBlender:
    """render.render(): records every picture it makes; `broken` views crash the Blender run they are in."""

    def __init__(self, broken=(), rejected=()):
        self.calls, self.made, self.broken, self.rejected = [], Counter(), set(broken), set(rejected)

    def __call__(self, job, out_dir, keep_work=False, judge=True, vision=None):
        self.calls.append((job.name.split("/")[-1], job.preset, tuple(job.views)))
        if self.broken & set(job.views):
            raise R.BlenderError(f"Blender stopped with code 139 ({', '.join(job.views)})")
        rows = []
        for v in job.views:
            Image.new("RGB", (64, 64), (214, 170, 80)).save(Path(out_dir) / f"{v}.png")
            self.made[(job.name.split("/")[-1], v, job.preset)] += 1
            bad = v in self.rejected
            rows.append({"view": v, "png": f"{v}.png", "verdict": "reject" if bad else "catalogue", "seconds": 1.0,
                         "failures": ["dark_share 0.9 outside [0.0, 0.7]"] if bad else []})
        return {"views": rows, "studio": "matrix", "device": "CPU"}

    def __enter__(self):
        self.saved, R.render = R.render, self
        return self

    def __exit__(self, *exc):
        R.render = self.saved


def piece(height: float = 2.6) -> RS.Piece:
    return RS.Piece(trimesh.creation.annulus(8.6, 10.4, height), [], "gold_18k_yellow", "ring", "t")


def folder() -> Path:
    return Path(tempfile.mkdtemp())


def test_the_check_is_small_and_looks_from_below():
    for kind in RS.CHECK_VIEWS:
        shots = RS.check_shots(kind)
        assert len(shots) == 4 and {s.preset for s in shots} == {"check"}, shots
        assert shots[0].view in R.HERO_VIEWS[kind], "the hero opens the check"
        assert (RS.METAL_ONLY, "underside") in {(s.option, s.view) for s in shots}
        under = R.UNDER_VIEWS[kind]["underside"]
        assert under[1] < 0, "from below"
        assert "underside" not in {s.view for s in RS.catalogue_shots(kind)}, "for the check, not for the customer"
    assert R.PRESETS["check"]["size"] == 1024 and R.pixel_floors("check") == (768, 640)


def test_the_catalogue_has_one_large_hero():
    for kind in R.VIEWS:
        shots = RS.catalogue_shots(kind)
        assert [s for s in shots if s.preset == "final"] == shots[:1] and shots[0].view == R.HERO_VIEWS[kind][0]
        assert {s.preset for s in shots[1:]} == {"catalogue"}
        # ledger #53: the same views with and without the stones; the hero both ways first, then the rest
        with_stones, metal = ([s.view for s in shots if s.option == o] for o in R.OPTIONS)
        assert with_stones == metal and set(metal) == set(R.VIEWS[kind]), (kind, metal)
        assert [(s.option, s.view) for s in shots[:2]] == [(o, R.HERO_VIEWS[kind][0]) for o in R.OPTIONS], shots
    assert R.PRESETS["final"]["size"] == 4000 and R.PRESETS["catalogue"]["size"] == 3000  # row 53: 3000 px or more
    assert R.pixel_floors("final") == (3000, 2500) and R.pixel_floors("catalogue") == (2250, 1875)


def test_pictures_are_drawn_in_the_order_of_the_list():
    with FakeBlender() as b:
        assert RS.run_shots(piece(), RS.catalogue_shots("ring"), folder()) == {}
    drawn = [(option, view) for option, _, views in b.calls for view in views]
    assert drawn == [(s.option, s.view) for s in RS.catalogue_shots("ring")], drawn


def test_a_piece_with_nothing_to_leave_out_is_drawn_once():
    with FakeBlender():
        _, plain = RS.render_catalogue(piece(), folder())
        with_fill = piece()
        with_fill.inlays = [("enamel:blue", with_fill.mesh)]
        _, filled = RS.render_catalogue(with_fill, folder())
    assert list(plain["options"]) == [RS.WITH_STONES] and plain["verdict"] == "catalogue", plain["options"]
    assert list(filled["options"]) == list(R.OPTIONS), filled["options"]


def test_runners_share_the_list_and_resume():
    p, out, shots = piece(), folder(), RS.catalogue_shots("ring")
    parts = [RS.share(shots, i, 3) for i in (1, 2, 3)]
    assert sorted(sum(parts, []), key=str) == sorted(shots, key=str), "every shot once"
    with FakeBlender() as b:
        assert RS.run_shots(p, parts[0], out) == {}
        _, s = RS.collect(p, shots, out)
        assert not s["complete"] and s["verdict"] == "reject"
        assert {(m["option"], m["view"]) for m in s["missing"]} == {(x.option, x.view) for x in parts[1] + parts[2]}
        RS.run_shots(p, parts[1], out)
        RS.run_shots(p, shots, out)  # what the third runner never did
        assert set(b.made.values()) == {1}, f"a finished picture is not made again: {b.made}"
        _, s = RS.collect(p, shots, out)
        assert s["complete"] and s["verdict"] == "catalogue" and len(b.made) == len(shots)
        # another build, a touched file: made again
        (out / RS.WITH_STONES / "hero.png").write_bytes(b"cut off")
        RS.run_shots(p, shots, out)
        assert b.made[(RS.WITH_STONES, "hero", "final")] == 2 and sum(b.made.values()) == len(shots) + 1
        RS.run_shots(piece(3.0), shots, out)
        assert sum(b.made.values()) == 2 * len(shots) + 1
    for bad in ((0, 3), (4, 3)):
        try:
            RS.share(shots, *bad)
            raise AssertionError("a share outside the list")
        except ValueError:
            pass


def test_a_broken_view_costs_only_itself():
    p, out, shots = piece(), folder(), RS.catalogue_shots("ring")
    with FakeBlender(broken={"side"}) as b:
        errors = RS.run_shots(p, shots, out)
        assert [(s.option, s.view) for s in errors] == [(o, "side") for o in R.OPTIONS], errors
        assert all("code 139" in why for why in errors.values()), errors
        assert all(b.calls.count((o, "catalogue", ("side",))) == 1 for o in R.OPTIONS), "tried again on its own"
        files, s = RS.collect(p, shots, out)
    assert [(m["view"], "139" in m["why"]) for m in s["missing"]] == [("side", True)] * 2 and not s["complete"]
    assert len(files) == len(shots) - 2 and all(f.exists() for f in files)
    with FakeBlender():
        assert RS.run_shots(p, shots, out) == {} and RS.collect(p, shots, out)[1]["complete"], "resumed"


def test_the_check_has_no_verdict_without_all_its_views():
    with FakeBlender(broken={"underside"}):
        try:
            RS.render_checks(piece(), folder())
            raise AssertionError("a check without the view from below")
        except R.BlenderError as e:
            assert "metal_only/underside" in str(e)
    with FakeBlender(rejected={"underside"}):
        _, s = RS.render_checks(piece(), folder())
        assert s["verdict"] == "reject" and s["options"][RS.WITH_STONES]["gate"] == "catalogue"
    with FakeBlender():
        files, s = RS.render_checks(piece(), folder())
        assert s["verdict"] == "catalogue" and len(files) == 4


def test_an_empty_seat_stops_before_the_render():
    p = piece()
    p.seats = {"seats_found": 3, "stones_placed": 2, "empty_seats": 1}
    with FakeBlender() as b:
        try:
            RS.render_checks(p, folder())
            raise AssertionError("a check of a piece with an empty seat")
        except ValueError as e:
            assert "not rendered" in str(e) and not b.calls, e
        _, s = RS.render_catalogue(p, folder())
        assert {c[0] for c in b.calls} == {RS.METAL_ONLY}, "the metal alone has no stones to miss"
    assert s["options"][RS.WITH_STONES]["gate"] == "reject" and s["options"][RS.METAL_ONLY]["gate"] == "catalogue"
    assert all("seat" in m["why"] for m in s["missing"]) and not s["complete"]


def test_command_line_shares_a_job():
    import job as J
    import pickle
    import seat_stones as SS
    fill, SS.fill = SS.fill, lambda mesh, stones, **k: (stones, {"seats_found": 0, "stones_placed": 0, "empty_seats": 0})
    d = folder()
    (d / J.RENDER_INPUT).write_bytes(pickle.dumps({"mesh": piece().mesh, "gems": [], "gold_colour": "rose", "karat": "18k",
                                                   "render_kwargs": {"exposure": 0.5}}))
    with FakeBlender() as b:
        assert RS.main([str(d), "--shard", "1/2"]) == 0 and RS.main([str(d), "--collect"]) == 1
        assert RS.main([str(d), "--shard", "2/2"]) == 0 and RS.main([str(d), "--collect"]) == 0
        assert set(b.made.values()) == {1}
    SS.fill = fill
    rep = json.loads((d / "renders" / "render_report.json").read_text())
    assert rep["metal"] == "gold_18k_rose" and rep["complete"]


if __name__ == "__main__":
    for f in [v for k, v in dict(globals()).items() if k.startswith("test_")]:
        f()
        print(f"ok {f.__name__}")
    print("test_render_schedule: OK")
