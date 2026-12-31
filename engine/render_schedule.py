"""Which pictures a design gets, and when (RENDER-05, RENDER-06: the design time limit, from the photo to a verified STL).

1. CHECK renders, before the verdict: four views at 1024 px, one of them from below. The design judge and the picture
   check read them; a few minutes on a 4-core runner.
2. CATALOGUE renders, after the verified STL exists: the hero at 4000 px, the other views at 3000 px, and a few views of
   the metal alone. Each picture is one Shot that can be rendered on its own: a finished shot is kept (its record holds
   the digest of what was rendered and of the file), so several runners can share the list and a stopped run goes on
   where it was. A shot that fails is tried again, then reported; it never touches the STL.

A job folder that keeps its inputs (engine/job.py step_defer_render) is rendered from the command line:
    python engine/render_schedule.py JOB_DIR --shard 1/4     # this runner's share of the pictures
    python engine/render_schedule.py JOB_DIR --collect       # one report and the customer's files from all shares
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import pickle
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh

import render as R
import render_judge as RJ

WITH_STONES, METAL_ONLY = R.OPTIONS

# the check: the hero, two views that show what the hero hides, and the underside (seats, galleries and drain holes that
# no catalogue view shows; the metal alone, so the design judge never compares it with the photo)
CHECK_VIEWS = {
    "ring": ((WITH_STONES, "hero"), (WITH_STONES, "front"), (WITH_STONES, "top"), (METAL_ONLY, "underside")),
    "bracelet": ((WITH_STONES, "hero"), (WITH_STONES, "front"), (WITH_STONES, "top"), (METAL_ONLY, "underside")),
    "pendant": ((WITH_STONES, "front"), (WITH_STONES, "hero"), (WITH_STONES, "side"), (METAL_ONLY, "underside")),
}
CHECK_VIEWS["earring"] = CHECK_VIEWS["brooch"] = CHECK_VIEWS["pendant"]
METAL_MIN_VIEWS = 2  # catalogue pictures the metal-only set needs, its hero among them
CHECK_PRESET, HERO_PRESET, VIEW_PRESET = "check", "final", "catalogue"
ATTEMPTS = 2  # times a shot is tried before it is reported as failed


@dataclass(frozen=True)
class Shot:
    option: str
    view: str
    preset: str


def check_shots(kind: str) -> list[Shot]:
    return [Shot(option, view, CHECK_PRESET) for option, view in CHECK_VIEWS[kind]]


def catalogue_shots(kind: str, preset: str | None = None, options=R.OPTIONS, views=None) -> list[Shot]:
    """The catalogue set, every view with the stones and without (ledger #53): the hero both ways first, then the rest
    with the stones, then the rest without. `preset`: one preset for every shot (drafts) instead of the schedule's own."""
    opening = R.HERO_VIEWS[kind][0]
    size = lambda view: preset or (HERO_PRESET if view == opening else VIEW_PRESET)  # noqa: E731
    ordered = views or sorted(R.VIEWS[kind], key=lambda v: v != opening)
    return [Shot(o, v, size(v) if o == WITH_STONES else preset or VIEW_PRESET)
            for part in (ordered[:1], ordered[1:]) for o in options for v in part]


def share(shots: list[Shot], index: int, count: int) -> list[Shot]:
    """Runner `index` (from 1) of `count`: every count-th shot. The hero, the slowest, opens the first share."""
    if not 1 <= index <= count:
        raise ValueError(f"share {index}/{count}: the index runs from 1 to {count}")
    return shots[index - 1::count]


@dataclass
class Piece:
    """What is photographed: the delivered mesh, its stones and how it is lit."""
    mesh: trimesh.Trimesh
    stones: list
    metal: str  # a render.METALS key
    kind: str
    name: str = "design"
    exposure: float = 0.0
    reframe: bool = False
    conventional: bool = False
    seats: dict = field(default_factory=lambda: {"seats_found": 0, "stones_placed": 0, "empty_seats": 0})
    inlays: list = field(default_factory=list)  # (render.inlay_key, fill mesh)

    def digest(self) -> str:
        """Everything that changes the picture, as one hash: a stored picture of another build is never reused."""
        h = hashlib.sha256()
        for a in (np.asarray(self.mesh.vertices, np.float32), np.asarray(self.mesh.faces, np.int64)):
            h.update(a.tobytes())
        rows = [(s.shape, tuple(s.dims), tuple(map(float, s.position)), tuple(map(float, s.direction)), s.material)
                for s in self.stones]
        for key, fill in self.inlays:
            h.update(key.encode() + np.asarray(fill.vertices, np.float32).tobytes())
        h.update(repr((rows, self.metal, self.kind, self.exposure, self.reframe, self.conventional)).encode())
        return h.hexdigest()[:16]

    def seat_check(self, option: str) -> RJ.PreCheck:
        return RJ.seat_check(self.seats["seats_found"], self.seats["stones_placed"], self.seats["empty_seats"],
                             with_stones=option == WITH_STONES, faults=self.seats.get("faults", ()))

    def options(self, asked=R.OPTIONS) -> list[str]:
        """A piece with no stone, seat or fill has nothing to leave out: its metal-only pictures would be the same."""
        has = self.stones or self.inlays or self.seats["seats_found"]
        return [o for o in asked if o != METAL_ONLY or has or WITH_STONES not in asked]

    def job(self, option: str, preset: str, views: list[str]) -> R.RenderJob:
        return R.RenderJob(self.mesh, self.stones, self.metal, kind=self.kind, preset=preset, views=views,
                           name=f"{self.name}/{option}", exposure=self.exposure, reframe=self.reframe,
                           show_stones=option == WITH_STONES, conventional=self.conventional, inlays=self.inlays)


# ---------------------------------------------------------------------------------------------------------
# One shot: rendered, recorded, found again
# ---------------------------------------------------------------------------------------------------------

def _record(out_dir: Path, shot: Shot) -> Path:
    return out_dir / shot.option / f"{shot.view}.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stored(piece_digest: str, out_dir: Path, shot: Shot) -> dict | None:
    """The record of a finished shot, or None when it is not there, failed, shows another build or preset, or its
    picture is no longer the file that was judged."""
    f = _record(out_dir, shot)
    if not f.exists():
        return None
    row = json.loads(f.read_text())
    if "error" in row or row["digest"] != piece_digest or row["preset"] != shot.preset:
        return None
    png = f.with_name(row["png"])
    return row if png.is_file() and _sha(png) == row["sha256"] else None


def _render_group(piece: Piece, digest: str, group: list[Shot], out_dir: Path, vision) -> None:
    """The shots of one option and preset in one Blender run."""
    option, preset = group[0].option, group[0].preset
    folder = out_dir / option
    folder.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="shots_"))
    try:
        rep = R.render(piece.job(option, preset, [s.view for s in group]), work, vision=vision)
        for row in rep["views"]:
            shutil.move(work / row["png"], folder / row["png"])
            row |= {"preset": preset, "studio": rep.get("studio"), "device": rep.get("device"), "digest": digest,
                    "sha256": _sha(folder / row["png"])}
            (folder / f"{row['view']}.json").write_text(json.dumps(row, indent=1))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_shots(piece: Piece, shots: list[Shot], out_dir, vision=None, attempts: int = ATTEMPTS) -> dict[Shot, str]:
    """Render every shot that is not stored yet; returns the shots that failed, with Blender's reason (also written as
    the shot's record). First a group per Blender run, then each failed shot on its own."""
    out_dir, digest = Path(out_dir), piece.digest()
    todo = [s for s in shots if stored(digest, out_dir, s) is None]
    errors: dict[Shot, str] = {}
    for attempt in range(attempts):
        # one Blender run per stretch of the list that shares its settings: the pictures appear in the list's order
        groups = [list(g) for _, g in itertools.groupby(todo, lambda s: (s.option, s.preset, s.view if attempt else None))]
        errors = {}
        for group in groups:
            try:
                _render_group(piece, digest, group, out_dir, vision)
            except R.BlenderError as e:
                errors |= {s: str(e) for s in group}
        todo = list(errors)
        if not todo:
            break
    for s, why in errors.items():
        _record(out_dir, s).parent.mkdir(parents=True, exist_ok=True)
        _record(out_dir, s).write_text(json.dumps({"view": s.view, "preset": s.preset, "error": why}, indent=1))
    return errors


# ---------------------------------------------------------------------------------------------------------
# The set: one report from the stored shots
# ---------------------------------------------------------------------------------------------------------

def _gate(views: list[dict], option: str, kind: str, check: bool) -> dict:
    ok = [v["view"] for v in views if v["verdict"] == "catalogue"]
    if check:
        return {"verdict": "catalogue" if views and len(ok) == len(views) else "reject", "approval_views": ok,
                "hero": ok[0] if ok else None, "catalogue_views": len(ok), "rule": "every check view passes"}
    if option == METAL_ONLY:
        hero = next((h for h in R.HERO_VIEWS[kind] if h in ok), None)
        passed = hero is not None and len(ok) >= METAL_MIN_VIEWS
        return {"verdict": "catalogue" if passed else "reject", "hero": hero, "approval_views": ok if passed else [],
                "catalogue_views": len(ok), "rule": f"a hero view and >= {METAL_MIN_VIEWS} catalogue views"}
    return R.job_gate(views, kind)


def collect(piece: Piece, shots: list[Shot], out_dir) -> tuple[list[Path], dict]:
    """(the customer's files, render_job's summary) from the stored shots; also written as render_report.json, one per
    option and one for the set. A shot without a picture is listed under `missing`, and the set is not complete."""
    out_dir, digest = Path(out_dir), piece.digest()
    files, options, missing, rejected, presets = [], {}, [], [], []
    for option in dict.fromkeys(s.option for s in shots):
        mine = [s for s in shots if s.option == option]
        rows = [r for r in (stored(digest, out_dir, s) for s in mine) if r is not None]
        have = {r["view"] for r in rows}
        seat = piece.seat_check(option)
        for s in mine:
            if s.view not in have:
                f = _record(out_dir, s)
                why = json.loads(f.read_text()).get("error") if f.exists() else None
                missing.append({"option": option, "view": s.view,
                                "why": why or "; ".join(seat.failures) or "not rendered yet"})
        for r in rows if not seat.passed else []:  # another runner's pictures of the same build
            r["verdict"], r["failures"] = "reject", r["failures"] + seat.failures
        rep = {"name": f"{piece.name}/{option}", "kind": piece.kind, "metal": piece.metal, "option": option,
               "preset": mine[0].preset, "stones": len(piece.stones),
               "studio": rows[0].get("studio") if rows else None, "views": rows,
               "render_s": round(sum(r.get("seconds") or 0 for r in rows), 1),
               "catalogue": sum(r["verdict"] == "catalogue" for r in rows),
               "gate": _gate(rows, option, piece.kind, mine[0].preset == CHECK_PRESET),
               "seats": piece.seats | {"check": seat.values, "passed": seat.passed}}
        if rows:
            folder = out_dir / option
            for old in folder.glob("render_*.png"):
                old.unlink()
            files += R.job_renders(rep, folder)
            rejected += [f"{option}/{r['file']}" for r in rows if r["verdict"] != "catalogue" and r.get("file")]
            R.contact_sheet([folder / r["png"] for r in rows], folder / "sheet.jpg", labels=[r["view"] for r in rows])
        options[option] = {"gate": rep["gate"]["verdict"], "catalogue_views": rep["gate"]["catalogue_views"],
                           "renders": rep.get("renders", []), "render_s": rep["render_s"]}
        presets += [s.preset for s in mine]
    passed = not missing and all(o["gate"] == "catalogue" for o in options.values())
    summary = {"name": piece.name, "metal": piece.metal, "preset": presets[0] if presets else None,
               "render_s": round(sum(o["render_s"] for o in options.values()), 1), "options": options,
               "seats": piece.seats, "missing": missing, "rejected": rejected, "complete": not missing,
               "stones": [{"shape": s.shape, "size_mm": list(s.dims), "material": s.material} for s in piece.stones][:400],
               "verdict": "catalogue" if passed else "reject"}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "render_report.json").write_text(json.dumps(summary, indent=1))
    return files, summary


def render_checks(piece: Piece, out_dir, vision=None) -> tuple[list[Path], dict]:
    """Stage 1: the check renders of one design. A check view Blender cannot render is an error: no verdict without it.
    So is a seat without its stone, before anything is rendered: no picture of it could pass (RENDER-13)."""
    seats = piece.seat_check(WITH_STONES)
    if not seats.passed:
        raise ValueError(f"not rendered: {'; '.join(seats.failures)}")
    shots = check_shots(piece.kind)
    errors = run_shots(piece, shots, out_dir, vision)
    if errors:
        raise R.BlenderError("; ".join(f"{s.option}/{s.view}: {why}" for s, why in errors.items()))
    return collect(piece, shots, out_dir)


def render_catalogue(piece: Piece, out_dir, vision=None, preset: str | None = None, options=R.OPTIONS, views=None,
                     ) -> tuple[list[Path], dict]:
    """Stage 2 on one machine: every catalogue shot, and the alternate angles when a hero passed but too few views did.
    A set whose seats fail their check is not rendered, only reported (RENDER-13)."""
    shots = catalogue_shots(piece.kind, preset, piece.options(options), views)
    run_shots(piece, [s for s in shots if piece.seat_check(s.option).passed], out_dir, vision)
    files, summary = collect(piece, shots, out_dir)
    first = summary["options"].get(WITH_STONES)
    alternates = list(R.ALT_VIEWS.get(piece.kind, {}))
    if first and first["gate"] != "catalogue" and first["catalogue_views"] and alternates and not views:
        shots += [Shot(WITH_STONES, v, preset or VIEW_PRESET) for v in alternates]
        run_shots(piece, shots, out_dir, vision)
        files, summary = collect(piece, shots, out_dir)
    return files, summary


# ---------------------------------------------------------------------------------------------------------
# Command line: one runner's share of a job
# ---------------------------------------------------------------------------------------------------------

def piece_of_job(job_dir) -> Piece:
    """The Piece of a job folder, from the inputs job.step_defer_render kept (our own file, never a customer's)."""
    import job as J
    a = pickle.loads((Path(job_dir) / J.RENDER_INPUT).read_bytes())
    kw = dict(a["render_kwargs"] or {})
    return R.job_piece(a["mesh"], a["gems"], metal=a["gold_colour"], karat=a["karat"], name=Path(job_dir).name,
                       invent_stones=False, inlays=a.get("inlays", ()), **{k: kw[k] for k in ("exposure", "reframe", "kind", "conventional") if k in kw})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("job_dir")
    ap.add_argument("--shard", default="1/1", help="INDEX/COUNT: this runner's share of the catalogue shots")
    ap.add_argument("--collect", action="store_true", help="only write the reports and the customer's files")
    a = ap.parse_args(argv)
    piece, out = piece_of_job(a.job_dir), Path(a.job_dir) / "renders"
    shots = catalogue_shots(piece.kind, options=piece.options())
    if a.collect:
        _, summary = collect(piece, shots, out)
        print(json.dumps({k: summary[k] for k in ("verdict", "complete", "missing", "render_s")}, indent=1))
        return 0 if summary["complete"] else 1
    index, count = (int(x) for x in a.shard.split("/"))
    errors = run_shots(piece, share(shots, index, count), out, R.vision_provider())
    for s, why in errors.items():
        print(f"FAILED {s.option}/{s.view}: {why}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
