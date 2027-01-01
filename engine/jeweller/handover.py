"""The only way out: a piece leaves when the workshop's own checker, not the agent, says so.

    1. rebuild   build.py runs once more, alone, in the sandbox, from the photo; it leaves plain geometry and numbers
    2. order     metal, size and kind are the customer's, whatever the script says
    3. standard  bench.versions on files written here, outside the agent's reach, with their checks and weight
    4. pictures  drawn here from those files' geometry
    5. judge     a jeweller who did not build it and sees only the photo, the pictures and the measurements. What the
                 judges name stays open (bench.judging): a closing judge answers each remark by itself on a changed build,
                 and only then do fresh judges see the whole piece again
    6. lighter   build(photo, light=True), the same way: the same order, stones and camera, signed off with its own files.
                 An accepted standard is kept: a next try that changes only the lighter version is not judged again

The agent's code never runs in this process: it could otherwise change the checks that grade it. What comes back from the
sandbox is read as data (no pickles) and refused when it does not fit.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import shutil
import signal
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image

import seats
import text_shape
from bench import checklist, closures, corrections, follow, in_solid, judging, look, reading, side_by_side, sizes, trace, versions, words
from bench.camera import Camera, photo_mask
from bench.pin_catch import PinBack
from bench.piece import Piece, own_lighter
from bench import split
from bench.split import AS_BUILT
from cad.bracelets import model
import joints as J
import preprocess

from . import factory, likeness, misses

MAX_FACES = 12_000_000
MAX_CASTINGS = 200                                 # files one piece may be cast as; each at most this many times over
CASTING_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,59}')      # becomes a file name
REBUILD_MINUTES = 30                               # the checker's own run of build.py: a guard against a hang
STEP_MINUTES = 60                                  # any one step of a hand-over: a guard against a hang, not a budget
TAKEN = 'taken.json'                               # the rows of sizes.yaml that the build took
SEATS = 'seats.json'                               # each version's seat record, in its folder
NAMED = ('findings', 'fills', 'plated', 'element_metal', 'parts')   # groups of (name, mesh) in a Piece
LIGHT_GB_PER_MFACE = 3.0                           # the lighter sign-off beside (measured: rehearsal_r5, 1.4 M faces)
LIGHT_WAIT_S = 1800.0                              # a whole sign-off: 7 minutes on that bangle
# Every field of a Piece and of its assembly crosses to the grader, or is named here (test_handover_fields)
STAYS_BEHIND = {'assembly.stones': "the Piece's own stones are what is checked"}
CHARTS = {'Flat': trace.Flat, 'Finger': trace.Finger}
# without it no gem can be held against its seat, and a gem of the wrong size or height would leave as an open line
LOST_RECORD = ('setting record lost: build() cut library seats, but the metal it hands over carries no record of any of '
               'them. A step after the cutting rebuilt the mesh (trimesh.util.concatenate, a new trimesh.Trimesh, a '
               "remesh) and dropped metal.metadata['seats']: join bodies with seats.join, keep a solid as a Manifold, "
               'and remesh before the seats are cut, not after')


# ---- inside the sandbox ------------------------------------------------------------------------------------------
def pack(script: Path, photo: Path, out: Path, light: bool = False) -> None:
    """Run build(photo) and leave its Piece as geometry and numbers; nothing when it has no `light` switch."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('piece_build', script)
    module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)   # dataclass looks itself up there
    spec.loader.exec_module(module)
    tagged = len(seats.CUTS)                     # seat cutters this build makes, to hold its record against
    piece = own_lighter(module.build, photo) if light else module.build(photo)
    if light and piece is None:
        return
    if not isinstance(piece, Piece):
        raise TypeError(f'build(photo) returned {type(piece).__name__}, not bench.piece.Piece')
    if piece.photo_stones is None:
        raise ValueError('photo_stones is None: count the stones on the photo ([] for none)')
    solids = {'metal': piece.metal} | {f'{group}_{i}': m for group in NAMED for i, (_, m) in enumerate(getattr(piece, group))}
    if piece.as_set is not None:
        solids['as_set'] = piece.as_set
    castings = piece.castings
    if castings != AS_BUILT:
        rows = []
        for i, (name, mesh, *more) in enumerate(castings):
            added = more[1] if len(more) > 1 else ()
            solids |= {f'casting_{i}': mesh} | {f'casting_{i}_{j}': m for j, (_, m) in enumerate(added)}
            rows.append({'name': name, 'times': more[0] if more else 1, 'added': [what for what, _ in added]})
        castings = rows
    linked = piece.assembly
    if linked is not None:
        for group in ('parts', 'hardware'):
            solids |= {f'assembly_{group}_{i}': seats.manifold_to_trimesh(m) for i, (_, m) in enumerate(getattr(linked, group))}
        solids |= {f'hinge_{i}_{j}': seats.manifold_to_trimesh(m) for i, h in enumerate(linked.hinges)
                   for j, (_, m) in enumerate(h.pressed)}
        solids |= {f'closure_{i}_{j}': seats.manifold_to_trimesh(m) for i, c in enumerate(linked.closures)
                   for j, (_, m) in enumerate(c.pressed)}
    cuts = [c for m in (piece.metal, piece.as_set) if m is not None for c in m.metadata.get('seats', ())]
    if linked is not None:
        cuts += [c for _, m in linked.parts for c in seats.read_seats(m)]
    if piece.stones and len(seats.CUTS) > tagged and not cuts:
        raise ValueError(LOST_RECORD)
    np.savez(out / 'solids.npz', **{f'{n}.{k}': v for n, m in solids.items()
                                    for k, v in (('v', np.asarray(m.vertices, float)), ('f', np.asarray(m.faces, np.int64)))})
    written = [{**{k: getattr(w, k) for k in ('text', 'mode', 'height', 'at', 'font', 'mirror')},
                'chart': [type(w.chart).__name__, *asdict(w.chart).values()]} for w in piece.words]
    facts = {'words': written, 'remarks': piece.remarks, 'shut_mm': piece.shut_mm, 'as_set': piece.as_set is not None,
             'seats': _rows(cuts),
             'order': asdict(piece.order), 'camera': piece.camera.to_dict(), 'stones': [asdict(s) for s in piece.stones],
             'photo_stones': [asdict(s) for s in piece.photo_stones], 'built': piece.built, **{group: [n for n, _ in getattr(piece, group)] for group in NAMED},
             'poses': [np.asarray(p, float).tolist() for p in piece.poses], 'castings': castings,
             'metals': {f'{group}_{i}': str(m.metadata['metal']) for group in NAMED
                        for i, (_, m) in enumerate(getattr(piece, group)) if 'metal' in m.metadata},
             'assembly': None if linked is None else {
                 'kind': linked.kind, 'size_mm': linked.size_mm, 'target_mm': linked.target_mm, 'links': linked.links,
                 'joints': linked.joints, 'castings': linked.castings, 'soldered': linked.soldered,
                 'hinges': [{'motion': asdict(h.motion), 'moves': h.moves, 'removed': h.removed,
                             'pressed': [n for n, _ in h.pressed], 'mouth_at': h.mouth_at, 'mouth_mm': h.mouth_mm}
                            for h in linked.hinges],
                 'closures': [closures.to_plain(c) for c in linked.closures], 'pins': [closures.to_plain(p) for p in linked.pins],
                 'parts': [n for n, _ in linked.parts], 'hardware': [n for n, _ in linked.hardware],
                 'bought': linked.bought, 'notes': linked.notes, 'heads': sorted(linked.heads)}}
    (out / 'piece.json').write_text(json.dumps(facts, default=_plain), encoding='utf-8')
    (out / TAKEN).write_text(json.dumps(sorted(sizes.TAKEN)), encoding='utf-8')


def _rows(cuts: list) -> list:
    """Seat records as plain data: where to look, never a verdict."""
    return [[*spec[:4], spec[4], pose.tolist()] for spec, pose in cuts]


def keep_seats(folder: Path, metal: trimesh.Trimesh) -> None:
    """The seats this metal records, beside its files: the STL keeps none, and the pictures ask each for its stone."""
    (folder / SEATS).write_text(json.dumps(_rows(metal.metadata.get('seats', ())), default=_plain), encoding='utf-8')


def _plain(x):
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    raise TypeError(f'{type(x).__name__} in the piece is not a plain value')


# ---- in the workshop's own process -------------------------------------------------------------------------------
def _words(rows: list) -> tuple:
    out = []
    for row in rows:
        try:
            name, *chart = row['chart']
            w = words.Words(str(row['text']), str(row['mode']), float(row['height']), CHARTS[name](*map(float, chart)),
                            tuple(map(float, row['at'])), str(row['font']), bool(row['mirror']))
            sound = (0 < len(w.text) <= 200 and w.mode in ('raised', 'engraved') and w.font in text_shape.FONTS
                     and len(w.at) == 2 and np.isfinite([w.height, *w.at, *map(float, chart)]).all())
        except (KeyError, TypeError, ValueError):
            sound = False
        if not sound:
            raise ValueError(f'the words of the piece are not a text, a mode, a height and a chart: {str(row)[:120]}')
        out.append(w)
    return tuple(out)


def _hinge(row: dict, pressed: list) -> model.Hinge:
    """A declared hinge from plain numbers; what bench.hinge turns is checked there."""
    m = row['motion']
    motion = J.Motion(str(m['kind']), tuple(map(float, m['axis'])), float(m['lo']), float(m['hi']), tuple(map(float, m['origin'])))
    if not (len(motion.axis) == 3 == len(motion.origin) and np.isfinite([*motion.axis, *motion.origin, motion.hi]).all()
            and any(motion.axis)):
        raise ValueError(f'a hinge is not an axis, a place and an opening: {str(row)[:120]}')
    at, wide = row['mouth_at'], row['mouth_mm']
    return model.Hinge(motion, tuple(map(str, row['moves'])), tuple(map(str, row['removed'])),
                       tuple(zip(map(str, row['pressed']), pressed)), None if at is None else tuple(map(float, at)),
                       None if wide is None else float(wide))


def _castings(rows, solid):
    """Piece.castings from plain rows: a short name, a whole number of casts and closed meshes, or nothing is read."""
    if rows == AS_BUILT:
        return AS_BUILT
    if not isinstance(rows, list) or len(rows) > MAX_CASTINGS:
        raise ValueError(f'castings: {str(rows)[:80]!r} is not {AS_BUILT!r} or a list of at most {MAX_CASTINGS}')

    def closed(key):
        try:
            mesh = solid(key)
        except (KeyError, ValueError) as e:
            raise ValueError(f'casting {key}: its mesh is lost or not a mesh') from e
        whole = mesh.copy()
        whole.merge_vertices()                       # a triangle soup of a closed body is closed
        if not whole.is_watertight:
            raise ValueError(f'casting {key}: its mesh is not closed')
        return mesh

    out = []
    for i, row in enumerate(rows):
        try:
            name, times, added = row['name'], row['times'], row['added']
            sound = (isinstance(name, str) and CASTING_NAME.fullmatch(name) and type(times) is int
                     and 1 <= times <= MAX_CASTINGS and isinstance(added, list) and len(added) <= MAX_CASTINGS
                     and all(isinstance(what, str) and 0 < len(what) <= 200 for what in added))
        except (KeyError, TypeError):
            sound = False
        if not sound:
            raise ValueError(f'a casting is not a short name, a whole number of casts and what was added: {str(row)[:120]}')
        extra = tuple((what, closed(f'casting_{i}_{j}')) for j, what in enumerate(added))
        out.append((name, closed(f'casting_{i}'), times, *([extra] if extra else [])))
    return tuple(out)


def unpack(folder: Path, photo_size: tuple[int, int]) -> Piece:
    import export
    import final_check
    facts = json.loads((folder / 'piece.json').read_text(encoding='utf-8'))
    with np.load(folder / 'solids.npz', allow_pickle=False) as data:
        def solid(name):
            v, f = data[f'{name}.v'], data[f'{name}.f']
            if not (v.ndim == 2 and v.shape[1] == 3 and np.isfinite(v).all() and f.ndim == 2 and f.shape[1] == 3
                    and 0 < len(f) <= MAX_FACES and f.min() >= 0 and f.max() < len(v)):
                raise ValueError(f'{name} is not a mesh of finite points')
            mesh = trimesh.Trimesh(v, f, process=False)
            mesh.remove_unreferenced_vertices()          # no metal, yet they would count in every size and middle
            return mesh
        metal = solid('metal')
        as_set = solid('as_set') if facts['as_set'] else None
        castings = _castings(facts['castings'], solid)
        named = {g: tuple((str(n), solid(f'{g}_{i}')) for i, n in enumerate(facts[g])) for g in NAMED}
        _metals(facts['metals'], {f'{g}_{i}': mesh for g in NAMED for i, (_, mesh) in enumerate(named[g])})
        linked = facts['assembly']
        if linked:
            bodies = {g: [(n, solid(f'assembly_{g}_{i}')) for i, n in enumerate(linked.pop(g))] for g in ('parts', 'hardware')}
            hinges = [_hinge(row, [seats.trimesh_to_manifold(solid(f'hinge_{i}_{j}')) for j in range(len(row['pressed']))])
                      for i, row in enumerate(linked.pop('hinges'))]
            declared = [closures.closure_from(row, [seats.trimesh_to_manifold(solid(f'closure_{i}_{j}'))
                                                    for j in range(len(row['pressed']))])
                        for i, row in enumerate(linked.pop('closures'))]
            linked['pins'] = [closures.pin_from(row) for row in linked['pins']]
            metal = trimesh.util.concatenate([m for _, m in bodies['parts']])        # what is checked is what is cast
            linked |= {'bought': [{str(k)[:80]: v if isinstance(v, (int, float)) else str(v)[:500] for k, v in row.items()}
                                  for row in linked['bought']],
                       'notes': [str(n)[:500] for n in linked['notes']], 'heads': {str(h)[:80] for h in linked['heads']}}
            linked = model.Piece(**linked | {'links': [tuple(x) for x in linked['links']],
                                             'joints': [(str(a), str(b), tuple(map(float, c))) for a, b, c in linked['joints']],
                                             'soldered': [(str(a), str(b)) for a, b in linked['soldered']],
                                             'hinges': hinges, 'closures': declared,
                                             'castings': tuple(tuple(map(str, c)) for c in linked['castings'])},
                                 **{g: [(n, seats.trimesh_to_manifold(m)) for n, m in b] for g, b in bodies.items()})
    metal.metadata['seats'] = seats.seats_from_data(facts['seats'])      # a list, empty when the build cut none
    known = {f.name for f in fields(export.Stone)}
    stones = [export.Stone(**{k: tuple(v) if isinstance(v, list) else v for k, v in s.items() if k in known})
              for s in facts['stones']]
    cam, order = _camera(facts['camera'], photo_size), _order(facts['order'])
    order = replace(order, design=re.sub(r'[^A-Za-z0-9-]', '_', order.design)[:40] or 'design')      # becomes a file name
    shut = float(facts['shut_mm'])
    if not 0 <= shut <= 100:
        raise ValueError(f'shut_mm {shut} is not a lid\'s lift in mm')
    return Piece(metal, stones, order, cam,
                 [final_check.ReadStones(**s) for s in facts['photo_stones']], assembly=linked or None,
                 poses=tuple(np.array(p, float) for p in facts['poses']),
                 built=tuple((str(n), int(c)) for n, c in facts['built']), as_set=as_set,
                 words=_words(facts['words']), castings=castings, remarks=(wrote := tuple(str(r)[:500] for r in facts['remarks'])), builder_remarks=wrote,
                 shut_mm=shut, **named)


def _metals(said, meshes: dict) -> None:
    """A part that is not the order's gold keeps saying so (bench.split.bought_parts), or a steel spring is weighed and
    priced as gold on this side. Only a metal of known density, of a part that crossed, is taken."""
    import export
    known = set(export.DENSITY) | set(split.OTHER_DENSITY) if isinstance(said, dict) else set()
    if not (isinstance(said, dict) and all(k in meshes and isinstance(v, str) and v in known for k, v in said.items())):
        raise ValueError(f'the metal of a part is not a known metal of a part of this piece: {str(said)[:120]}')
    for key, metal in said.items():
        meshes[key].metadata['metal'] = metal


def _camera(facts: dict, photo_size: tuple[int, int]) -> Camera:
    """The script's camera, held to the customer's photo: every comparison with it trusts these numbers."""
    cam = Camera(**{**facts, 'rot': np.array(facts['rot'], float)})
    wrong = cam.faults()
    if (cam.width, cam.height) != tuple(photo_size):
        wrong.append(f'the camera is for a picture of {cam.width} x {cam.height} px, the photo has {photo_size[0]} x {photo_size[1]}')
    if wrong:
        raise ValueError('; '.join(wrong))
    return cam


def _order(facts: dict) -> checklist.Order:
    hung, pin = facts.get('bail'), facts.get('pin')
    return checklist.Order(**facts | {'bail': hung and checklist.Bail(**hung | {'centre': tuple(hung['centre'])}),
                                      'pin': pin and PinBack(**pin),           # PinBack checks its own numbers
                                      'closed_by': tuple(tuple(c) for c in facts.get('closed_by', ()))})


def order_differences(asked: dict, built: checklist.Order) -> list[str]:
    """Where the script's order is not the customer's. `asked`: the fields of checklist.Order the customer gave."""
    return [f'the order says {k.replace("_", " ")} {v}, the piece was built for {getattr(built, k)}'
            for k, v in asked.items() if v is not None and hasattr(built, k) and getattr(built, k) != v]


def locket_failures(said: str, piece: Piece) -> list[str]:
    """A locket (the reading says so, or the piece gives shut_mm) must shut; [] for every other piece."""
    if 'locket' not in said.lower() and not piece.shut_mm:
        return []
    from cad import locket
    return locket.closing_failures(piece.metal, piece.shut_mm)


class StepHung(BaseException):
    """A step of the hand-over hung. Not an Exception, so that no handler takes it for a failed piece and goes on."""


class Refused(Exception):
    """What the agent is told instead of an acceptance: the reasons, and what else goes into the report."""

    def __init__(self, *reasons: str, **more):
        super().__init__(*reasons)
        self.reasons, self.more = list(reasons), more


FLAGGED = 'flagged.json'


def _open(key: str) -> str:
    return (f'open remark of the second jeweller: the line applied.yaml names for {key} does not bear on this piece. Name '
            'another line that does, change the decision, or add to it why this one bears')


KEPT = 'standard.json'                 # in the folder of a try: the accepted standard version, before the lighter one
LEDGER = 'remarks.json'                # beside the tries, outside the agent's reach: judging's block, each remark's rounds in it
ANOTHER_WAY, HELD = 2, 4               # times one remark comes back STILL THERE


@dataclass
class Handover:
    """Called by the agent's `hand_over` tool; a try that fails costs the agent nothing but its time."""
    workshop: object
    photo: Path                            # the customer's, outside the agent's folder
    order: dict                            # fields of checklist.Order as the customer gave them
    out: Path                              # outside the agent's folder
    judge: object                          # callable(photo, pictures, facts) -> verdict
    tries: int = 0
    seconds: dict = field(default_factory=dict)   # what each stage of the last try took
    _own: object = None                           # the lighter build, started beside the pictures
    _light: tuple | None = None                   # the lighter version's (report, why not), signed beside the judge
    wishes: list = field(default_factory=list)    # what the customer asked to be changed, in their words
    records: object = dict                        # callable() -> what the job knows and the try's record keeps
    closer: object = None                         # callable(sheet, remark, measure) -> "GONE ..", see judge.close
    answered: list = field(default_factory=list)  # the builder's answers to the open remarks, this try

    @contextlib.contextmanager
    def _timed(self, stage: str):
        """One step of a hand-over, timed, and stopped with StepHung after STEP_MINUTES: most steps run in this process,
        and nothing else would end one that hangs (#114). A single call into native code ends first."""
        def hung(*_):
            raise StepHung(f'hand_over: the step {stage} did not end in {STEP_MINUTES:g} minutes')
        start = time.monotonic()
        before = signal.signal(signal.SIGALRM, hung)
        signal.setitimer(signal.ITIMER_REAL, STEP_MINUTES * 60)
        try:
            yield
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, before)
            self.seconds[stage] = round(time.monotonic() - start, 1)
            print(f'hand_over {self.tries}: {stage} {self.seconds[stage]} s', file=sys.stderr, flush=True)

    def __call__(self, notes: str, changes: list = (), remarks: list = ()) -> dict:
        self.tries += 1
        self.seconds, self._own, self._light, self.answered = {}, None, None, list(remarks)
        while (out := self.out / f'try_{self.tries}').exists():   # a run that stopped inside its hand-over left one
            self.tries += 1
        out.mkdir(parents=True)
        rep = self.check(out, notes)
        if rep['accepted']:                              # what is delivered is what was signed off, for this order
            rep['sizes'] = sizes.read(out / sizes.FILE)
            files = [(v, Path(f)) for v, told in (('standard', rep), ('lightweight', rep['lightweight']))
                     for f in told['files'].values()]
            rep |= {'order': self.order, 'applied': self.workshop.named(), 'pool_gaps': self.workshop.gaps(),
                    'sha256': {f'{v}/{f.name}': hashlib.sha256(f.read_bytes()).hexdigest() for v, f in files}}
        rep |= {'folder': str(out), 'notes_for_the_factory': notes, 'seconds': self.seconds, **self.records()}
        if self.wishes:                                  # a wish the jeweller does not name is not made
            said = {c['text'].strip(): c for c in changes}
            rep['changes'] = [{'text': w} | {k: v for k, v in said.get(w.strip(), {
                'applied': False, 'note': 'the jeweller did not say it was made'}).items() if k in ('applied', 'note')}
                for w in self.wishes]
        record = self.workshop.folder.parent / 'knowledge.json'
        if rep['accepted'] and record.is_file():          # what the agent looked up goes with the piece
            shutil.copy(record, out / record.name)
        job = self.workshop.folder.parent
        if (job / misses.FILE).is_file():                # for us, never the customer: what the pool could not answer
            misses.settled(job, self.workshop.all_said())
            shutil.copy(job / misses.FILE, out / misses.FILE)
            if line := misses.to_us(job):
                rep = {'to_us': line} | rep
        (out / 'handover.json').write_text(json.dumps(rep, indent=1), encoding='utf-8')
        return rep

    def check(self, out: Path, notes: str) -> dict:
        def no(*reasons, **more):
            return {'accepted': False, 'reasons': list(reasons), **more}
        script, photo = self.workshop.folder / 'build.py', self.workshop.folder / 'photo.png'
        said = self.workshop.folder / 'reading.yaml'
        # the agent's folder can hold links its scripts planted; this process follows none of them
        if script.is_symlink() or not script.is_file():
            return no('build.py must be a file of its own, not a link')
        shutil.copy(script, out / 'build.py')                                  # what runs is what is kept
        if said.is_symlink() or not said.is_file():
            return no('reading.yaml is missing: write what you saw on the photo and ask for the brief')
        shutil.copy(said, out / 'reading.yaml')
        try:
            seen = reading.load(out / 'reading.yaml')
        except reading.ReadingError as e:
            return no(str(e))
        seen = replace(seen, corrections=corrections.agreed(seen.corrections, self.order))
        if asked := corrections.unagreed(seen.corrections):
            return no(*asked)
        if seen.corrections:                    # how much of the photo may be left out of the checks: held first
            try:
                shown = photo_mask(self.photo)
                if wide := corrections.faults(seen.corrections, shown):
                    return no(*wide)
                seen = replace(seen, corrections=corrections.held(seen.corrections, shown))
            except ValueError as e:
                return no(str(e))
        if photo.is_dir() and not photo.is_symlink():
            shutil.rmtree(photo)
        photo.unlink(missing_ok=True)
        shutil.copy(self.photo, photo)                                         # the customer's, whatever became of it
        if self.photo.with_name('photo_sent.png').is_file() and preprocess.open_photo(self.photo).mode != 'RGBA':
            return no('photo.png is not cut out yet: trace the piece with the `cut` tool, then hand over')
        listed = self.workshop.folder / sizes.FILE
        if not listed.is_symlink() and listed.is_file():
            shutil.copy(listed, out / sizes.FILE)
        try:
            with self._timed('rebuild'):
                piece, digest, taken = self._rebuilt(out)
        except Refused as e:
            return no(str(e))
        piece = replace(piece, remarks=(*piece.remarks, *follow.said(self.workshop.folder)))
        wrong = order_differences(self.order, piece.order)
        wrong += reading.differences(seen, piece.order.kind, piece.built, sum(s.count for s in piece.photo_stones))
        wrong += self._unsized(out, piece, taken)
        wrong += corrections.unmade(seen.corrections, [name for name, _ in piece.parts])
        wrong += corrections.links_wrong(seen.corrections, piece.metal)
        lettered = piece.words or any('motif.lettering' in (e.name, e.technique) for e in seen.elements)
        if lettered and not self.order.get('ordered_text'):
            wrong.append('the photo shows lettering and the order has no words for it: do not read them off the photo; '
                         'ask the customer with `stop`, reason "photo", needed "Type the words exactly as they should '
                         'read on the piece, and say if it is a seal."')
        wrong += locket_failures((out / 'reading.yaml').read_text(encoding='utf-8'), piece)
        if wrong:
            return no(*wrong)
        built = digest                                                                 # the piece alone, for the remarks
        try:
            self._unproven = [*likeness.measured_with(self.photo, piece), *likeness.camera_open(self.photo, piece, corrections=seen.corrections),
                              *likeness.unproven_angles(self.photo, piece)]
        except ValueError as e:                              # no cut-out to hold the camera against
            return no(str(e))
        piece = replace(piece, remarks=(*piece.remarks, *self._unproven))
        digest += hashlib.sha256((out / 'reading.yaml').read_bytes()).hexdigest()     # another reading, another check
        digest += ''.join(follow.said(self.workshop.folder))                           # a new line, a new sheet
        if before := self._kept_as(digest, out):
            rep, more = before['report'], before['more']
        else:
            try:
                rep, more = self._standard(piece, seen, out, built)
            except Refused as e:
                return no(*e.reasons, **e.more)
            (out / KEPT).write_text(json.dumps({'digest': digest, 'report': rep, 'more': more}, default=str), encoding='utf-8')
        return self._both(piece, seen, rep, more, out, notes)

    def _unsized(self, out: Path, piece: Piece, taken: set) -> list[str]:
        """Why the sizes that decide this piece are not on record."""
        if not (out / sizes.FILE).is_file():
            return [f'{sizes.FILE} is missing: write the sizes that decide the piece, each with its source, and take them '
                    'in build.py with bench.sizes.size("name")']
        record = self.workshop.folder.parent / 'knowledge.json'
        try:
            return sizes.faults(sizes.read(out / sizes.FILE), taken, piece.order.kind, bool(piece.stones),
                                json.loads(record.read_text(encoding='utf-8')) if record.is_file() else [])
        except (ValueError, yaml.YAMLError) as e:
            return [str(e)]

    def _standard(self, piece: Piece, seen: reading.Reading, out: Path, digest: str) -> tuple[dict, dict]:
        """(sign-off, what the report shows) of a standard version that is castable and the same piece."""
        try:
            with self._timed('likeness'):
                wrong, overlay = likeness.against_photo(self.photo, piece, corrections=seen.corrections)
        except ValueError as e:
            raise Refused(str(e)) from e
        if wrong:
            overlay.save(out / 'likeness.png')
            raise Refused(wrong, sheet=str(out / 'likeness.png'))
        if why := likeness.camera_unproven(self.photo, piece):
            raise Refused(why)
        if asked := reading.open_lines(seen, piece.order.ordered_text):
            piece = replace(piece, remarks=(*piece.remarks, *asked))
        try:
            with self._timed('sign_off'):
                rep = versions.standard(piece, out, self.photo, seen.elements, seen.corrections)
        except Exception as e:  # noqa: BLE001 - geometry no check can measure is a failed piece, not a failed job
            (out / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
            raise Refused(f'the standard could not be measured on this geometry: {type(e).__name__}: {e}')
        measured = {k: rep[k] for k in ('castable', 'failing', 'notes', 'grams', 'size_mm', 'weight')}
        drawn = replace(piece, metal=trimesh.load(rep['files']['stl'], force='mesh'))  # what the customer gets, not memory
        try:
            with self._timed('sheet'):
                sheet, pictures = look.beside_photo(self.photo, drawn, out / 'pictures')
        except ValueError as e:                              # poses that do not fit the castings
            raise Refused(str(e), measured=measured)
        sheet.save(out / 'sheet.png')
        more = {'measured': measured, 'sheet': str(out / 'sheet.png'), 'files': rep['files']}
        absent = _absent(seen, piece, rep)
        if not rep['castable'] or absent:          # nobody judges the looks of a piece that cannot be cast or lacks a part
            raise Refused(*rep['failing'], *absent, **more)
        with ThreadPoolExecutor(1) as beside:                   # a program of its own, so it costs no time of its own
            self._own = beside.submit(self._rebuilt, out, True)
            with self._timed('matt'):
                pictures |= look.matt(drawn, out / 'pictures')      # a mirror polish hides how deep the relief is
            with self._timed('lighter_build'):                  # what is left of it: it takes longer than the pictures
                wait([self._own])                               # whatever it raised is _lighter's to read
        flagged, answers = self._flagged(), {}
        if still := [k for k, said in flagged.items() if self.workshop.said(k) == said]:
            raise Refused(*(_open(k) for k in still), **more)
        for key, before in flagged.items():                  # settled by another line, or by why this one bears
            answers[key] = self.workshop.said(key)
        ledger = self.out / LEDGER
        if ledger.is_file():                                 # an open remark is closed first, only by a closing judge
            with self._timed('close'):
                self._close(ledger, digest, pictures, out, more, seen.corrections)
        # the judge only waits for its answer: the lighter version is signed off meanwhile, where there is memory for
        # it (else afterwards), and dropped with the block when the judge refuses
        with side_by_side.start(lambda: self._lighter(piece, seen, rep, out), 'the lighter version',
                                LIGHT_GB_PER_MFACE * len(piece.metal.faces) / 1e6, LIGHT_WAIT_S) as light:
            with self._timed('judge'):
                verdict = self.judge(self.photo, pictures,
                                     measured | {'stones': _count(piece.stones), 'rules_named': self.workshop.named()}
                                     | ({'answers': answers} if answers else {})
                                     | ({'declared': seen.corrections} if seen.corrections else {}))
            doubted = {k: self.workshop.said(k) for k in verdict.get('unrelated', ())}
            piece_kind = self.workshop._kind()
            for named in (self.workshop.named() if doubted else ()):      # the second jeweller: beside the point
                if named['search'] in doubted:
                    misses.note(self.workshop.folder.parent, named['question'], 'strong', piece_kind, named['search'], why='beside')
            (self.out / FLAGGED).write_text(json.dumps(doubted), encoding='utf-8')     # outside the agent's folder
            if not verdict['same_piece'] and 'readings' in verdict:
                counted = judging.tally(verdict['readings'])
                if counted['of'] >= judging.NEEDED:                  # opened here, closed only by _close
                    if not ledger.is_file():
                        ledger.write_text('{}', encoding='utf-8')
                    judged = judging.record(ledger, counted, round=self.tries, build=digest, finish='as delivered')
                    verdict = verdict | {'differences': judging.open_remarks(judged)}
            if not verdict['same_piece']:
                raise Refused(f'the second jeweller says it is not the same piece. Worst: {verdict["worst_difference"]}',
                              *map(_named, verdict['differences']), f'workmanship: {verdict["workmanship"]}',
                              verdict=verdict, **more)
            if doubted:
                raise Refused(*(_open(k) for k in doubted), verdict=verdict, **more)
            with self._timed('lighter'):
                self._light = light.result()
        return rep, more | {'verdict': verdict}

    def _flagged(self) -> dict:
        """The lines the second jeweller doubted at the last reading, with what applied.yaml said of each then."""
        kept = self.out / FLAGGED
        return json.loads(kept.read_text(encoding='utf-8')) if kept.is_file() else {}

    def _close(self, ledger: Path, digest: str, pictures: dict, out: Path, more: dict, declared: tuple = ()) -> None:
        """Every open remark is put to a closing judge, alone, on the same place of the photo and of this build. Raises
        Refused while one stays open. A remark closed on an earlier build is open again and looked at in the same place."""
        judged = json.loads(ledger.read_text(encoding='utf-8'))['judged']
        standing = judging.open_remarks(judged | {'build': digest})
        if not standing:
            return
        photo = preprocess.open_photo(self.photo)
        said = {c['remark']: c for c in self.answered if isinstance(c, dict) and _usable(c, photo.size)}
        looked = {r['id']: said.get(r['id']) or (r['rounds'][-1] if r.get('closed') else None) for r in standing}
        owed = [r for r in standing if looked[r['id']] is None or r['on'] == digest]
        if owed:
            raise Refused('change what these remarks name, then give hand_over `remarks`, one entry for each: {"remark": '
                          'its number, "box": [left, top, right, bottom] in photo pixels round the place, "before": the '
                          'measure it had, "after": the measure it has now}', *map(_named, owed), **more)
        for r in standing:
            change, started = looked[r['id']], time.monotonic()
            sheet = out / f'close_{len(list(out.glob("close_*.png"))) + 1}.png'
            _same_place(photo, pictures['photo'], change['box'], declared).save(sheet)
            measure = {k: change[k] for k in ('before', 'after')}
            said_of = corrections.for_judge(declared, photo.size, framed=True)
            reply = self.closer(sheet, r, measure, *([said_of] if said_of else []))
            judged = judging.settle(ledger, r['id'], reply, build=digest, shown=str(sheet))
            next(x for x in judged['remarks'] if x['id'] == r['id']).setdefault('rounds', []).append(
                measure | {'box': change['box'], 'build': digest, 'answer': reply,
                           'seconds': round(time.monotonic() - started, 1)})
            ledger.write_text(json.dumps({'judged': judged}, indent=1), encoding='utf-8')
        left = judging.open_remarks(judged)
        if not left:
            return
        still = {r['id']: sum(x['answer'].startswith('STILL') for x in r.get('rounds', [])) for r in left}
        if max(still.values()) >= HELD:
            why = f'held for the lead: a remark came back {HELD} times. ' + '; '.join(_named(r) for r in left)
            self.workshop.outcome = {'status': 'not_finished', 'why': why}
            raise Refused(why, **more)
        raise Refused(*(_named(r) + (' (still there again: build this part another way, not the same again)'
                                     if still[r['id']] >= ANOTHER_WAY else '') for r in left), **more)

    def _both(self, piece: Piece, seen: reading.Reading, rep: dict, more: dict, out: Path, notes: str) -> dict:
        """The accepted standard with its lighter version. The look is the same, so the judgement holds for both."""
        if self._light is None:                              # a standard kept from an earlier try
            with self._timed('lighter'):
                self._light = self._lighter(piece, seen, rep, out)
        light, why_not = self._light
        keep_seats(out / 'standard', piece.metal)
        changed = corrections.for_customer(seen.corrections)
        more |= {'shut_mm': piece.shut_mm,
                 'photo_stones': sum(s.count for s in piece.photo_stones),  # the pictures hold the manifest's to it
                 'corrections': corrections.record(seen.corrections),       # each with the sentence read before paying
                 'lightweight': {k: light[k] for k in ('weight', 'lightening', 'notes', 'files')} if light else None,
                 'lightweight_reason': why_not}
        if light is None:                                  # both weights are owed on every order
            return {'accepted': False, 'standard_accepted': True, **more, 'reasons': [
                'the standard version is accepted and kept: change nothing that build(photo) makes',
                f'the lighter version, build(photo, light=True), is still owed: {why_not}']}
        (out / 'FACTORY.md').write_text(factory.page(piece, rep, light, why_not, notes, changed), encoding='utf-8')
        return {'accepted': True, 'reasons': [], **more}

    def _lighter(self, piece: Piece, seen: reading.Reading, rep: dict, out: Path) -> tuple[dict | None, str | None]:
        """(report, None) or (None, why not): the builder's own, or what the checker can take out of thick backs."""
        try:
            own = self._own.result() if self._own else self._rebuilt(out, light=True)
            lighter = own and own[0]
            listed = sizes.read(out / sizes.FILE)
            if unused := [r['name'] for r in listed if r['name'].startswith('light') and r['name'] not in (own[2] if own else ())]:
                return None, f'{sizes.FILE} lists {", ".join(unused)}, never taken by build(photo, light=True)'
            if lighter and (other := _differs(piece, lighter)):
                return None, f'it has {other} than the standard'
            if lighter and (other := likeness.other_shape(piece, lighter)):
                return None, other
            if lighter and (piece.shut_mm or lighter.shut_mm):     # one shut_mm pictures and checks both weights
                if lighter.shut_mm != piece.shut_mm:
                    return None, f'the lighter locket lays its lid {lighter.shut_mm} mm clear, the standard {piece.shut_mm}'
                if bad := locket_failures('locket', lighter):
                    return None, '; '.join(bad)
            if lighter:
                lighter = replace(lighter, remarks=(*lighter.remarks, *self._unproven))
            light, why_not = versions.lightweight(piece, rep, out, lighter, self.photo, seen.elements,
                                                  seen.corrections)
            # the checker's own hollowing takes only hidden metal; a builder's lighter build is held to the reading
            if light and lighter and (absent := _absent(seen, lighter, light)):
                return None, '; '.join(absent)
            if light:      # the checker's own hollowing takes only hidden metal: the standard's seats stay
                keep_seats(out / 'lightweight', (lighter or piece).metal)
            return light, why_not
        except (Refused, ValueError) as e:                   # ValueError: other stones than the standard's
            return None, str(e)

    def _rebuilt(self, out: Path, light: bool = False) -> tuple[Piece, str, set] | None:
        """(the Piece that build.py makes in the sandbox, a digest of all of it, the sizes it took); None when it knows
        no `light`."""
        packed = out / 'packed'
        packed.mkdir()
        code, said, _ = self.workshop.program([sys.executable, '-m', 'jeweller.handover', 'build.py', 'photo.png', str(packed),
                                               *(['light'] if light else [])], REBUILD_MINUTES, writable=packed)
        try:
            if code != 0:
                raise Refused(f'build.py {"ran out of time" if code is None else "failed"}: {said[-1500:]}')
            if any(p.is_symlink() or not p.is_file() for p in packed.iterdir()):
                raise Refused('the script left links in place of the piece')
            if light and not any(packed.iterdir()):
                return None
            taken = set(json.loads((packed / TAKEN).read_text(encoding='utf-8')))
            return unpack(packed, preprocess.open_photo(self.photo).size), _digest(packed), taken
        except (OSError, ValueError, TypeError, KeyError) as e:
            raise Refused(f'the piece could not be read: {type(e).__name__}: {e}') from e
        finally:
            shutil.rmtree(packed)

    def kept(self) -> dict | None:
        """The last accepted standard version: {'folder', 'digest', 'report', 'more'}."""
        tries = sorted(self.out.glob(f'try_*/{KEPT}'), key=lambda f: int(f.parent.name.removeprefix('try_')))
        return json.loads(tries[-1].read_text(encoding='utf-8')) | {'folder': str(tries[-1].parent)} if tries else None

    def _kept_as(self, digest: str, out: Path) -> dict | None:
        """The accepted standard, moved into this try, when this one is the same to the last number."""
        last = self.kept()
        if last is None or last['digest'] != digest:
            return None
        before = Path(last.pop('folder'))
        for name in ('standard', 'pictures'):
            shutil.copytree(before / name, out / name)
        shutil.copy(before / 'sheet.png', out / 'sheet.png')
        text = (before / KEPT).read_text(encoding='utf-8').replace(json.dumps(str(before))[1:-1] + '/', json.dumps(str(out))[1:-1] + '/')
        (out / KEPT).write_text(text, encoding='utf-8')
        return json.loads(text)


def _absent(seen: reading.Reading, piece: Piece, rep: dict) -> list[str]:
    """The elements of the reading that the written STL does not hold."""
    try:
        return in_solid.problems(seen, trimesh.load(rep['files']['stl']), piece.element_metal, piece.fills,
                                 piece.plated, piece.findings)
    except ValueError as e:
        return [str(e)]


def _digest(packed: Path) -> str:
    """Of the geometry and the numbers a build left. numpy writes its archive without the time of day."""
    h = hashlib.sha256()
    for f in sorted(packed.iterdir()):
        if f.name == TAKEN:                              # which rows were read is not the piece
            continue
        h.update(f.name.encode() + b'\0' + f.read_bytes())
    return h.hexdigest()


def _differs(piece: Piece, lighter: Piece) -> str | None:
    """What makes the lighter build another piece; its stones are compared by versions.lightweight."""
    # plain_section is the thickness each version was built with, and each is signed against its own; all else, the
    # plain arc with it, is the same order. Only the lighter one may say that it was opened from the finger's side
    opened = {} if piece.order.opened_back else {'opened_back': False}
    if replace(lighter.order, plain_section=piece.order.plain_section, **opened) != piece.order \
            or (lighter.order.plain_section is None) != (piece.order.plain_section is None):
        return 'another order'
    # the overlap is each version's own score through that camera, not the camera: a thinner band scores a little otherwise
    view = [json.dumps(p.camera.to_dict() | {'overlap': None}, default=_plain) for p in (lighter, piece)]
    if view[0] != view[1]:
        return 'another camera'
    return 'other elements' if sorted(lighter.built) != sorted(piece.built) else None


def _named(r: dict) -> str:
    number = f'remark {r["id"]}: ' if 'id' in r else ''
    return f'{number}{r["element"]} ({r["grade"].lower()}): the photo shows {r["photo"]}; the build shows {r["build"]}'


def _usable(change: dict, size: tuple[int, int]) -> bool:
    """The builder's words come from outside: a whole entry with a box inside the photo, or none."""
    box = change.get('box')
    return (isinstance(change.get('remark'), str) and all(str(change.get(k) or '').strip() for k in ('before', 'after'))
            and isinstance(box, list) and len(box) == 4 and all(type(v) in (int, float) for v in box)
            and 0 <= box[0] <= box[2] - 8 <= size[0] - 8 and 0 <= box[1] <= box[3] - 8 <= size[1] - 8)


def _same_place(photo, drawn: Path, box: list, declared: tuple = ()):
    """The photo's part (left) and the build's (right), the same box, enlarged alike. declared: the reading's
    corrections, their places framed and numbered on both halves."""
    build = look.on_white(Image.open(drawn)).resize(photo.size, Image.LANCZOS)
    k = 900 / max(box[2] - box[0], box[3] - box[1])
    both = [look.on_white(photo), build]
    if declared:
        both = [judging.framed(p, declared) for p in both]
    parts = [p.crop(box) for p in both]
    parts = [p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS) for p in parts]
    out = Image.new('RGB', (2 * parts[0].width + 20, parts[0].height), 'red')
    for i, p in enumerate(parts):
        out.paste(p, (i * (p.width + 20), 0))
    return out


def _count(stones) -> dict:
    out: dict = {}
    for s in stones:
        out[s.name] = out.get(s.name, 0) + 1
    return out


if __name__ == '__main__':
    pack(*(Path(a).resolve() for a in sys.argv[1:4]), light=sys.argv[4:] == ['light'])
