"""The delivery gate (founder ledger #49): a finished job verifies itself before anything reaches the customer.

usage (library):
    v = verify(job_dir, photo='photo.png', vision=RecordedVisionProvider('judgments.json'), vision_key='H1')
    v.passed, v.failing, v.to_dict()
usage (CLI):
    uv run python engine/verify.py jobs/x [--photo p.png] [--judgments j.json --key H1] [--anthropic]
    uv run python engine/verify.py jobs/x --digest     # the digest a recorded judgment of this job must carry

Every check below must pass. A check that cannot run (a missing file, module or signal) FAILS with the reason
"could not verify": an unverified file is never delivered. castability, ring_id, weight, stone_seats and watertight
include the final gate (engine/final_check.py): the written STL and 3DM read back and measured.

    design_match    a customer's job: agent/JUDGE.md's card over the delivered renders (engine/card_judge.py).
                    Recorded judgments (development): the old rubric of engine/judge.py; only MATCH passes.
                    Provider: recorded/session judgments during development (founder #35), the Anthropic API at
                    launch (card_judge.CardJudge, which reads the files each time). A recorded judgment counts only for the files it was made
                    on (`judged_sha256`, see judged_digest); any other is "not judged", which fails.
    castability     castability.analyse on the delivered STL (or the job's own castability step): PASS, or WARN
                    when every warning sub-check names its reason (thin spots, feeders, print notes). FAIL fails.
    ring_id         the finger hole of the DELIVERED STL, measured again (final_check.measure_band), within ±0.05 mm of
                    the ordered ID. Non-ring pieces: n/a (passes with the reason).
    weight          the delivered grams (weight.exact) inside the range predicted from the photo
                    (weight.check_range: the designer rings' whole leave-one-out range around the estimate, wider
                    than the quoted lo..hi, so no designer ring fails it; widened by WEIGHT_SLACK).
    stone_seats     every stone row placed by the job matches what stone_policy.construction_rules allows for the
                    chosen stone type (holder not forbidden, cast-in-place decision identical, seats only on
                    supported cuts); a row whose seats were re-measured on the metal (complex_seats.measure: skin,
                    pitch, beads, girdle overlaps) passes those checks; no coloured stone or enamel is missing.
                    Then the final gate: as many stones as the photo reading, each one seated in the written metal.
    watertight      the delivered STL is one closed, consistently wound solid with a positive volume, read back as a
                    reader welds it (export.stl_topology: no non-manifold or open edge, no degenerate face past the
                    tolerance, the bodies the order asks for, no sealed void, no doubled metal), the 3DM holds the same
                    metal, and both agree with the job's `output.solid`.
    render_quality  judge.judge_render_quality on every render: all must be "catalogue".

Before the checks, 'job': a job that stopped, or a `partial` one whose reading or recommendation failed, that ran a
stub or missed a module (undeliverable_steps, #285), fails whatever the checks measure.

Offline test mode (verify(offline=True)): recorded judgments replay whatever files they were made on, to exercise the
pipeline without a judge. Its verdict always holds a failed `offline_test` check, so it is never `passed`; read
`Verdict.offline_ok` there.

The verdict is structured: {passed, failing, checks: [{name, status, reason, data}]}, written to
`<job_dir>/verify.json` and folded into `job_report.json` by engine/retry.py.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import preprocess

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
from final_check import ID_TOL_MM  # noqa: E402

WEIGHT_SLACK = 0.10       # the predicted lo..hi is a model band (weight.py LOO); ±10 % more before failing
CHECKS = ('design_match', 'castability', 'ring_id', 'weight', 'stone_seats', 'watertight', 'render_quality')
PASS, WARN, FAIL = 'pass', 'warn', 'fail'
OFFLINE = 'offline_test'
CAST_BODIES = {'ring': 1, 'pendant': 1, 'necklace': 1, 'earring': 2}  # an articulated piece's builder declares its own
OPEN_FAMILIES = ('bypass', 'open')  # shank.STYLE_FAMILY: the band's ends do not close into one circle


def module(name):
    """engine/<name>.py, or None while it isn't merged (errors inside a module still raise)."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name == name:
            return None
        raise


@dataclass
class Check:
    name: str
    status: str            # pass | warn | fail   (warn = passes, with a reason the factory sees)
    reason: str
    data: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (PASS, WARN)


@dataclass
class Verdict:
    checks: list

    @property
    def passed(self) -> bool:
        return all(c.ok for c in self.checks)

    @property
    def failing(self) -> list[str]:
        return [c.name for c in self.checks if not c.ok]

    @property
    def offline_ok(self) -> bool:
        """Offline test mode only: every check but the marker itself passed. Never a reason to deliver."""
        return self.get(OFFLINE) is not None and self.failing == [OFFLINE]

    def get(self, name) -> Check | None:
        return next((c for c in self.checks if c.name == name), None)

    def to_dict(self) -> dict:
        return {'passed': self.passed, 'failing': self.failing, 'checks': [asdict(c) for c in self.checks]}


class Unverifiable(Exception):
    """The check cannot run: it fails with this reason."""


# ---------------------------------------------------------------- the finished job, as the checks see it

class JobView:
    """Read-only view of a finished job directory (engine/job.py layout), loaded lazily."""

    def __init__(self, job_dir, photo=None, report=None, mesh=None):
        self.dir = Path(job_dir)
        rp = self.dir / 'job_report.json'
        self.report = report if report is not None else (json.loads(rp.read_text()) if rp.exists() else {})
        self.photo = Path(photo) if photo else self._find_photo()
        self._mesh = mesh
        self.in_memory = mesh is not None  # the caller's own mesh (a field report, a test): no delivery to read back
        self._gate = None

    def _find_photo(self):
        name = self.report.get('photo')
        p = self.dir / 'input' / name if name else None
        return p if p is not None and p.exists() else None

    @property
    def order(self) -> dict:
        return self.report.get('order', {})

    @property
    def output(self) -> dict:
        return self.report.get('output') or {}

    def step(self, name) -> dict | None:
        return next((s for s in reversed(self.report.get('steps', [])) if s.get('step') == name), None)

    def step_report(self, name) -> dict | None:
        s = self.step(name)
        return s.get('report') if s and isinstance(s.get('report'), dict) else None

    def stl_path(self) -> Path:
        stl = (self.output.get('files') or {}).get('stl')
        if stl and (self.dir / stl).exists():
            return self.dir / stl
        cands = sorted(p for p in self.dir.glob('*.stl') if 'light' not in p.stem)
        if not cands:
            raise Unverifiable('no delivered metal STL in the job folder')
        return cands[0]

    @property
    def mesh(self):
        if self._mesh is None:
            import trimesh
            self._mesh = trimesh.load(self.stl_path(), force='mesh', process=True)
        return self._mesh

    def renders(self, with_stones_only: bool = False) -> list[Path]:
        """Every render the job lists: both of render_job's options (renders/with_stones/, renders/metal_only/,
        ledger #53) or the stub's flat renders/*.png. with_stones_only: the set to compare with the photo (#346).
        Files the job does not list are leftovers of a failed render, never its result."""
        files = [self.dir / r for r in self.output.get('renders') or []]
        missing = [f.name for f in files if not f.exists()]
        if missing:
            raise Unverifiable(f'{len(missing)} of {len(files)} renders are missing ({", ".join(missing[:3])})')
        if with_stones_only:
            files = [f for f in files if 'metal_only' not in f.parts] or files
        return files

    def render_name(self, f: Path) -> str:
        """A render's name unique across the options: with_stones/render_01.png, not render_01.png twice."""
        try:
            return str(f.relative_to(self.dir / 'renders'))
        except ValueError:
            return f.name

    @property
    def spec(self) -> dict:
        return (self.step_report('understand') or {}).get('spec') or {}

    def file(self, kind) -> Path | None:
        """A delivered file the job lists (output.files), None when it does not."""
        name = (self.output.get('files') or {}).get(kind)
        return self.dir / name if name else None

    @property
    def final_gate(self):
        """final_check's report on the delivered files, measured once per set of files."""
        if self._gate is None:
            self._gate = run_final_gate(self)
        return self._gate

    @property
    def category(self) -> str:
        spec = self.spec
        return (spec.get('piece') or {}).get('category') or ('ring' if self.order.get('target_id_mm') else 'unknown')


# ---------------------------------------------------------------- the final gate on the delivered files

def read_stones(v: JobView):
    """The photo reading's stone groups for the whole delivery (a pair of earrings: twice the reading, which counts one
    earring), or None when there is no reading."""
    import final_check as FC
    groups = v.spec.get('stones')
    if groups is None:
        return None
    unit = next((k for k in ('size_rel', 'size_mm_est') if groups and all(g.get(k) for g in groups)), None)
    copies = 2 if v.category == 'earring' else 1
    return [FC.ReadStones(g.get('role'), g.get('shape'), copies * int(g.get('count') or 0), g[unit] if unit else None)
            for g in groups]


BODY_STEPS = ('findings', 'assemble', 'cad_build', 'general_body')  # the steps that build the castings and declare how many there are


def cast_bodies(v: JobView) -> int | None:
    """The solids this delivery holds on purpose: what its builder declared, else the category's (None: undeclared)."""
    declared = [r['cast_bodies'] for r in map(v.step_report, BODY_STEPS) if r and r.get('cast_bodies')]
    return declared[0] if declared else CAST_BODIES.get(v.category)


def expected_delivery(v: JobView):
    """What the order and the reading ask of the files (final_check.Expected)."""
    import final_check as FC
    import shank as S
    sh = v.spec.get('shank') or {}
    grams = (v.output.get('grams') or {}).get(v.order.get('karat')) or {}
    manifest = v.file('manifest')
    scale = json.loads(manifest.read_text()).get('scale_applied') if manifest and manifest.exists() else None
    return FC.Expected(
        category=None if v.category == 'unknown' else v.category, bodies=cast_bodies(v),
        inner_diameter_mm=v.order.get('target_id_mm'), karat=v.order.get('karat'), colour=v.order.get('gold_colour'),
        stones=read_stones(v), grams=grams.get(v.order.get('weight_version', 'recommended')),
        volume_mm3=(v.step_report('cad_build') or {}).get('volume_mm3'),
        cast_in_place=stones_cast_in_place(v), scale=scale or 1.0,
        open_shank=bool(sh.get('open')) or S.STYLE_FAMILY.get(sh.get('style')) in OPEN_FAMILIES,
        **bracelet_size(v))


def bracelet_size(v: JobView) -> dict:
    """final_check.Expected's bracelet fields: what was ordered, and the builder's length of a flexible bracelet."""
    if v.category != 'bracelet':
        return {}
    kind = str((v.spec.get('piece') or {}).get('type'))
    checked = next((r['checked'] for r in (v.step_report('cad_build') or {}).get('report') or [] if 'checked' in r), {})
    bangle = kind.startswith(('bracelet.bangle', 'bracelet.cuff'))
    ordered = v.order.get('ring_size')
    built = checked.get('size_mm', (v.step_report('findings') or {}).get('length_mm'))
    return {'bangle': bangle, 'length_mm': ordered.get('length_mm') if isinstance(ordered, dict) else None,
            'built_length_mm': None if bangle else built}


def delivered_stone_rows(v: JobView) -> list | None:
    """The stone rows of the whole order: a jointed piece's assembly adds its parts' stones to the seats step's, a CAD
    piece's build brings its own. []: that step placed none; None: no step said."""
    rows = [(v.step_report(step) or {}).get(key)
            for step, key in (('assemble', 'stones'), ('seats', 'stones'), ('cad_build', 'stone_rows'),
                              ('general_body', 'stone_rows'))]
    return next((r for r in rows if r), next((r for r in rows if r is not None), None))


def stones_cast_in_place(v: JobView) -> bool | None:
    """Whether the job says it casts any stone with the metal, from the rows of the stones it placed: the seats step's,
    a joined piece's assembly or a CAD piece's build. None: it did not say (stone_options only answers what the policy
    would allow)."""
    rows = delivered_stone_rows(v)
    return any(r.get('cast_in_place') for r in rows) if rows else None


_GATES: dict = {}  # retry verifies an attempt twice (before and after its render): the same files are measured once


def run_final_gate(v: JobView):
    import final_check as FC
    import export as E
    exp = expected_delivery(v)
    if v.in_memory:
        return FC.Report([FC.check_closed(E.stl_topology(v.mesh)), *FC.check_mesh(v.mesh, exp, None)])
    files = [v.stl_path(), v.file('3dm'), v.file('manifest'), v.file('pdf')]
    key = (file_digest(f for f in files if f and f.exists()), repr(exp))
    if key not in _GATES:
        _GATES.clear()
        _GATES[key] = FC.check_files(files[0], files[1], exp, manifest=files[2], spec_pdf=files[3])
    return _GATES[key]


def file_digest(files) -> str:
    h = hashlib.sha256()
    for f in files:
        h.update(hashlib.sha256(Path(f).read_bytes()).digest())
    return h.hexdigest()


def gate_verdict(v: JobView, group: str, status, reason, data):
    """A check's own answer together with the final gate's results of its group: the worse of the two."""
    res = v.final_gate.group(group)
    data = data | {'delivered_files': [vars(r) for r in res]}
    bad = [r for r in res if not r.ok]
    if bad:
        said = [reason] if status == FAIL else []
        return FAIL, '; '.join(said + [r.line() for r in bad[:4]]) + (f' (+{len(bad) - 4} more)' if len(bad) > 4 else ''), data
    warned = [r.line() for r in res if r.status == WARN]
    if warned and status == PASS:
        return WARN, '; '.join([reason, *warned]), data
    return status, reason, data


# ---------------------------------------------------------------- checks

def judged_digest(v: JobView) -> str:
    """What a judgment of this job is a judgment of: the delivered STL and the renders the judge is shown."""
    return file_digest([v.stl_path(), *v.renders(with_stones_only=True)])


def require_judged(v: JobView, vision, key, offline):
    """A recorded judgment stands only for the files it was made on (JUDGE-02): the same design rebuilt is another
    form, and so is the same form rendered again."""
    data = getattr(vision, 'data', None)
    if offline or not isinstance(data, dict):  # a live judge looks at these very renders
        return
    if key not in data:
        raise Unverifiable(f'not judged: no recorded judgment for {key!r}')
    if data[key].get('judged_sha256') != judged_digest(v):
        raise Unverifiable(f'not judged: the recorded judgment {key!r} was made on other files '
                           f"({str(data[key].get('judged_sha256'))[:12]}, delivered {judged_digest(v)[:12]})")


def judgment_key(v: JobView, vision, vision_key):
    """The recorded judgment this attempt replays. A recorded judgment judges one form; when this attempt rebuilt
    regions of the piece (the escalation's regions step) or its fine detail (the fine_detail step), its delivered
    form is a different one, judged on its own under '<key>+<region>[+<region>…]' (#146, #135). The base key stands when no such judgment is recorded, or for a live
    judge (which sees this attempt's renders anyway)."""
    rebuilt = {d.get('region') for d in (v.step_report('regions') or {}).get('rebuilt') or []} - {None}
    if (v.step_report('fine_detail') or {}).get('applied'):  # lettering / intaglio rebuilt from the photo (#135)
        rebuilt.add('fine_detail')
    rebuilt = sorted(rebuilt)
    data = getattr(vision, 'data', None)
    if rebuilt and vision_key and isinstance(data, dict):
        k = '+'.join([vision_key, *rebuilt])
        if k in data:
            return k
    return vision_key


JOB_PICTURES = 8       # with-stones renders the card's readers see: the hero and the other sides, the back included


def check_design_match(v: JobView, vision=None, vision_key=None, offline=False, **_):
    J = module('judge')
    if J is None:
        raise Unverifiable('engine/judge.py missing')
    if vision is None:
        raise Unverifiable('no vision judge configured (recorded judgments in development, the Anthropic API '
                           'at launch); the design match is never assumed')
    if v.photo is None:
        raise Unverifiable("the customer's photo is not in the job folder")
    from PIL import Image
    renders = v.renders(with_stones_only=True)  # the photo shows its stones: compare the with-stones set
    if not renders:
        raise Unverifiable('no renders to show the judge')
    if getattr(vision, 'reads_card', False):
        return card_design_match(v, J, vision, renders)
    key = judgment_key(v, vision, vision_key)
    require_judged(v, vision, key, offline)
    vj = vision.judge([Image.open(r) for r in renders[:6]], preprocess.open_photo(v.photo), key=key)
    sil = (v.step_report('judge') or {}).get('silhouette')
    seats = pave = None
    stones = ((v.step_report('understand') or {}).get('spec') or {}).get('stones') or []
    if getattr(vj, 'parts', None) and hasattr(J, 'seat_layout'):
        # a laid-flat multi-part piece (#96): a vision MATCH needs geometry to agree, here the seats measured on
        # the delivered STL against the stones read from the photo
        pts, _ = J.sample_surface(v.mesh, J.SEAT_POINTS)
        seats = J.compare_seats(J.seat_layout(pts), stones)
    elif hasattr(J, 'pave_seat_layout') and sum(int(g.get('count') or 0) for g in stones
                                                 if g.get('setting') in J.PAVE_SEAT_SETTINGS) >= J.PAVE_SEAT_MIN_READ:
        # #78: the renders cannot show pavé seats, so they are measured: far fewer seats than stones read vetoes
        pts, _ = J.sample_surface(v.mesh, J.SEAT_POINTS)
        pave = J.compare_pave_seats(J.pave_seat_layout(pts), stones)
    dv = J.judge_design_match(vision=vj, silhouette=sil, seats=seats, pave_seats=pave)
    flag = bool(getattr(vj, 'extraneous_geometry', False))
    data = {'verdict': dv.verdict, 'weighted': round(vj.weighted, 3), 'scores': vj.scores,
            'provider': vj.provider, 'judgment_key': key, 'judge_reason': vj.reason, 'rubric_version': getattr(J, 'RUBRIC_VERSION', 1),
            'extraneous_geometry': flag, 'gates': getattr(vj, 'gates', {}),
            'seats': dv.signals.get('seats'), 'pave_seats': dv.signals.get('pave_seats'),
            'rules': dv.signals.get('rules', [])}
    if dv.verdict == J.MATCH:
        return PASS, f'vision rubric MATCH (weighted {vj.weighted:.2f}/4)', data
    weak = [k for k, s in vj.scores.items() if k != 'piece_type' and s < 3]
    return FAIL, (f'vision rubric {dv.verdict} (weighted {vj.weighted:.2f}/4; weak: {", ".join(weak) or "none"})'
                  + ('; extraneous geometry' if flag else '')), data


def card_design_match(v: JobView, J, vision, renders):
    """The card's verdict (RJ-03). The pavé seats measured on the STL can still veto it (#78): a picture cannot show them."""
    try:
        under = [f for f in v.renders() if 'underside' in f.stem and f not in renders][:1]  # rendered without stones
        got = vision.read([*renders[:JOB_PICTURES], *under], preprocess.open_photo(v.photo))
    except module('jeweller.workshop').ToolError as e:
        raise Unverifiable(f'the judge gave no verdict: {e}') from e
    stones = ((v.step_report('understand') or {}).get('spec') or {}).get('stones') or []
    pave = None
    if sum(int(g.get('count') or 0) for g in stones if g.get('setting') in J.PAVE_SEAT_SETTINGS) >= J.PAVE_SEAT_MIN_READ:
        pts, _ = J.sample_surface(v.mesh, J.SEAT_POINTS)
        pave = J.compare_pave_seats(J.pave_seat_layout(pts), stones)
    vetoed = pave is not None and pave.verdict == J.DIFFERENT
    passed = got['same_piece'] and not vetoed
    named = '; '.join(f'{e["element"]} ({e["grade"]})' for e in got['differences'][:5])
    data = {'verdict': J.MATCH if passed else J.DIFFERENT, 'provider': vision.name, 'yes': got['yes'], 'of': got['of'],
            'worst': got['worst_difference'], 'differences': got['differences'], 'models': got['models'],
            'pave_seats': None if pave is None else asdict(pave),
            'rules': ['far fewer pavé seats than stones read'] if vetoed else []}
    if passed:
        return PASS, f'card: {got["yes"]} of {got["of"]} readers say the same piece', data
    return FAIL, (f'card: {got["yes"]} of {got["of"]} readers say the same piece'
                  + (f'; {named}' if named else '') + ('; pavé seats missing' if vetoed else '')), data


def castability_reasons(rep: dict) -> tuple[list[str], list[str]]:
    """(reasons, warn sub-checks without one) for a castability.analyse report."""
    reasons, bare = [], []
    for name, ck in (rep.get('checks') or {}).items():
        if ck.get('verdict') != WARN:
            continue
        got = list(ck.get('reasons') or [])
        if name == 'thickness':
            for loc in (ck.get('locations') or [])[:3]:
                got.append(f"{loc.get('class', 'region')} {loc.get('thickness_mm', '?')} mm "
                           f"(floor {loc.get('floor_mm', '?')})")
            if ck.get('n_locations', 0) > 3:
                got.append(f"+{ck['n_locations'] - 3} more thin spots")
        elif name == 'flow':
            if ck.get('n_porosity_risk'):
                got.append(f"{ck['n_porosity_risk']} isolated masses need their own feeder "
                           f"({ck.get('n_suggested_sprues', 0)} sprue points suggested)")
            if (ck.get('transitions') or {}).get('abrupt_count'):
                got.append(f"{ck['transitions']['abrupt_count']} abrupt thick-to-thin transitions")
        elif name == 'clearance':
            if ck.get('n_fusing_pairs'):
                got.append(f"{ck['n_fusing_pairs']} close gaps (min {ck.get('min_gap_mm')} mm)")
            if ck.get('thin_prongs'):
                got.append(f"{len(ck['thin_prongs'])} thin prongs")
        if got:
            reasons += [f'{name}: {g}' for g in got]
        else:
            bare.append(name)
    return reasons, bare


def graded_mesh_is_delivered(v: JobView, rep) -> bool:
    """The job grades its mesh before the export cleans and seals it (ORCH-27): its report stands for the file only
    while the export added no metal and the volumes agree."""
    import final_check as FC
    cleaning = (v.output.get('stl_integrity') or {}).get('cleaning') or {}
    graded = ((rep.get('checks') or {}).get('weight') or {}).get('volume_mm3')
    return not cleaning.get('rods') and (graded is None or not v.mesh.is_watertight
                                         or abs(float(v.mesh.volume) / graded - 1) <= FC.VOLUME_REL)


def check_castability(v: JobView, rerun_castability=False, **_):
    return gate_verdict(v, 'castability', *castability_answer(v, rerun_castability))


def castability_answer(v: JobView, rerun_castability):
    rep = None if rerun_castability else v.step_report('castability')
    if rep is not None and 'verdict' in rep and not v.in_memory and not graded_mesh_is_delivered(v, rep):
        rep = None
    if rep is None or 'verdict' not in rep:
        C = module('castability')
        if C is None:
            raise Unverifiable('no castability report and engine/castability.py missing')
        kind = 'ring' if v.category == 'ring' else None
        rep, _ = C.analyse(np.asarray(v.mesh.triangles, np.float64), kind=kind, scale=1.0)  # engine mesh: mm (#89)
    verdict = rep.get('verdict')
    sub = {k: c.get('verdict') for k, c in (rep.get('checks') or {}).items()}
    data = {'verdict': verdict, 'sub_checks': sub}
    if verdict == PASS:
        return PASS, 'castability PASS', data
    if verdict == WARN:
        reasons, bare = castability_reasons(rep)
        data['reasons'] = reasons
        if bare:
            return FAIL, f'castability WARN without a reason on: {", ".join(bare)}', data
        return WARN, 'castability WARN: ' + '; '.join(reasons[:4]), data
    failed = [k for k, s in sub.items() if s == FAIL] or [rep.get('reason', '?')]
    return FAIL, f'castability FAIL ({", ".join(failed)})', data


def check_ring_id(v: JobView, **_):
    if v.category == 'bracelet':  # its size is the ordered length (a bangle's: around the hand)
        return gate_verdict(v, 'ring_id', PASS, '; '.join(r.line() for r in v.final_gate.group('ring_id')), {})
    if v.category not in ('ring', 'unknown'):
        return PASS, f'n/a: a {v.category} has no finger size', {'n/a': True}
    target = v.order.get('target_id_mm')
    if target is None:
        raise Unverifiable('the order has no target inner diameter')
    size = next(r for r in v.final_gate.group('ring_id') if r.name == 'ring.size')
    if size.value is None:
        raise Unverifiable(size.reason)
    measured = float(size.value)
    err = measured - float(target)
    data = {'target_mm': round(float(target), 4), 'measured_mm': round(measured, 4), 'error_mm': round(err, 4),
            'tolerance_mm': ID_TOL_MM}
    if size.ok:
        return PASS, f'ID {measured:.3f} mm (target {target:.3f}, error {err:+.3f})', data
    return FAIL, f'ID {measured:.3f} mm is {err:+.3f} mm off the ordered {target:.3f} (±{ID_TOL_MM})', data


def predicted_range(v: JobView) -> dict:
    """weight.check_range(spec, size, karat, version) from the job's photo reading (#238); an older weight.py
    without it: the quoted weight.estimate(spec, size)[karat][version]."""
    W = module('weight')
    if W is None:
        raise Unverifiable('engine/weight.py missing (PR #41)')
    spec = (v.step_report('understand') or {}).get('spec')
    if not spec:
        raise Unverifiable('no DesignSpec reading to predict the weight from')
    size = {'id_mm': v.order['target_id_mm']} if v.order.get('target_id_mm') else None
    colour = v.order.get('gold_colour')
    ver = v.order.get('weight_version', 'recommended')
    if hasattr(W, 'check_range'):
        return W.check_range(spec, size, v.order['karat'], ver, colour)
    return W.estimate(spec, size, colour=colour)[v.order['karat']][ver]


def delivered_grams(v: JobView) -> float:
    k, ver = v.order['karat'], v.order.get('weight_version', 'recommended')
    grams = v.output.get('grams')
    if grams and k in grams:
        return float(grams[k][ver])
    W = module('weight')
    if W is None:
        raise Unverifiable('no delivered grams and engine/weight.py missing')
    return float(W.weight_g(W.volume_mm3(v.mesh), k, v.order.get('gold_colour') or 'yellow'))


def check_weight(v: JobView, weight_range=None, **_):
    return gate_verdict(v, 'weight', *weight_answer(v, weight_range))


def weight_answer(v: JobView, weight_range):
    if 'karat' not in v.order:
        raise Unverifiable('the order has no karat')
    rng = weight_range or predicted_range(v)
    g = delivered_grams(v)
    lo, hi = rng['lo'] * (1 - WEIGHT_SLACK), rng['hi'] * (1 + WEIGHT_SLACK)
    data = {'grams': round(g, 2), 'predicted': rng, 'accepted': [round(lo, 2), round(hi, 2)],
            'karat': v.order['karat'], 'version': v.order.get('weight_version')}
    if lo <= g <= hi:
        return PASS, f"{g:.2f} g within the predicted {rng['lo']}–{rng['hi']} g", data
    side = 'under' if g < lo else 'over'
    data['side'] = side
    return FAIL, f"{g:.2f} g is {side} the predicted {rng['lo']}–{rng['hi']} g (accepted {lo:.1f}–{hi:.1f})", data


def cad_stone_seats(v: JobView):
    """A full-CAD ring (construction 'full_cad') has no mesh-path `seats` step: every stone is placed and seated by
    cad.plan.build, and the CAD quality gate (engine/cad/quality.py stone_checks) grades each placed stone against
    the metal: seated (not sunk, not floating), cradled, retained (metal over the girdle), no clashes, and as many
    placed as the design intent holds. This check reads that grading; a quality gate that did not grade the stones
    is unverifiable, never a pass.
    No check here holds a gem against its own seat (bench.gem_fit, the bench sign-off only)."""
    q = v.step('quality')
    rep = (q or {}).get('report')
    if q is None or q.get('status') != 'ok' or not isinstance(rep, dict):
        raise Unverifiable(f"full CAD: the CAD quality gate did not run ({(q or {}).get('status', 'no quality step')})")
    st = rep.get('stones')
    if st is None:
        raise Unverifiable('full CAD: the CAD quality gate did not grade the stones')
    build = v.step_report('cad_build') or {}
    seated = [e for e in build.get('report') or [] if isinstance(e, dict) and ('stones' in e or 'seated' in e)]
    data = {'construction': 'full_cad', 'placed': st.get('placed'), 'expected': st.get('expected'),
            'rows': st.get('rows'), 'build_seats': seated}
    if not st.get('pass'):
        return FAIL, 'CAD stones: ' + '; '.join((st.get('problems') or ['the quality gate failed them'])[:4]), data
    n, exp = st.get('placed') or 0, st.get('expected')
    if exp is not None and n < exp:
        return FAIL, f'CAD stones: {n} of the intent\'s {exp} stones placed', data
    if n == 0:
        return PASS, 'no stones in the design', data
    return PASS, f'{n} stones seated, cradled and retained (CAD quality gate)', data


def check_stone_seats(v: JobView, **_):
    status, reason, data = stone_rows_answer(v)
    lost = inlay_problems(v)
    if lost:
        status, reason, data = FAIL, '; '.join(([reason] if status == FAIL else []) + lost), data | {'inlay_problems': lost}
    return gate_verdict(v, 'stone_seats', status, reason, data)


def inlay_problems(v: JobView) -> list[str]:
    """Coloured stones and enamel the photo shows that job.step_inlays did not set."""
    step, rep = v.step('inlays') or {}, v.step_report('inlays') or {}
    out = [f'inlay missing: {m}' for m in rep.get('missing') or []]
    if step.get('status') == 'failed' or rep.get('verdict') in (FAIL, 'skip'):
        out.append(f"the inlays step set nothing ({rep.get('verdict') or step.get('report')})")
    return out


def stone_rows_answer(v: JobView):
    if v.report.get('construction') == 'full_cad':
        return cad_stone_seats(v)
    seats = v.step(name='seats')
    stones = v.step_report('stone_options')
    rows = delivered_stone_rows(v)
    if seats is None or seats.get('status') == 'skipped':
        if stones is None and (v.step('stone_options') or {}).get('status') == 'skipped':
            return PASS, 'no stones in the design', {'stones': 0}
        raise Unverifiable('stones were chosen but the seats step did not run')
    if seats.get('status') == 'failed' or rows is None:
        raise Unverifiable(f"seats step {seats.get('status')}: {str(seats.get('report'))[:160]}")
    if not rows:
        return PASS, 'no stones in the design', {'stones': 0}
    P = module('stone_policy')
    if P is None:
        raise Unverifiable('engine/stone_policy.py missing')
    st = v.order.get('stone_type')
    karat = int(str(v.order.get('karat', '18k')).rstrip('k'))
    problems, checked = [], []
    for r in rows:
        if r.get('size_mm') is None or (isinstance(r['size_mm'], (list, tuple)) and r['size_mm'][1] is None):
            problems.append(f"{r.get('role')} {r.get('shape')}: {r.get('seat') or 'not placed'}")
            continue
        meas = r.get('measured')
        if isinstance(meas, dict) and meas.get('ok') is False:  # seats re-measured on the metal (complex_seats)
            problems.append(f"{r.get('role')} seats: " + '; '.join(meas.get('problems') or ['measured check failed']))
        size = float(r['size_mm'][1] if isinstance(r['size_mm'], (list, tuple)) else r['size_mm'])
        cut = r.get('shape') or 'round'
        try:
            rules = P.construction_rules(st, cut if cut != 'mixed' else 'round', size, karat, r.get('setting'),
                                         stone_colour=r.get('colour'))
        except ValueError as e:
            problems.append(f"{r.get('role')} {cut} {size} mm: {e}")
            continue
        want = {'setting': rules['setting'], 'cast_in_place': rules['cast_in_place']}
        got = {'setting': r.get('setting'), 'cast_in_place': r.get('cast_in_place')}
        checked.append({'role': r.get('role'), 'cut': cut, 'size_mm': size, 'policy': want, 'built': got})
        if got['setting'] != want['setting']:
            problems.append(f"{r.get('role')} {cut} {size} mm: holder {got['setting']!r}, the policy for {st} "
                            f"says {want['setting']!r}")
        if bool(got['cast_in_place']) != bool(want['cast_in_place']):
            problems.append(f"{r.get('role')} {cut}: cast-in-place {got['cast_in_place']} vs policy "
                            f"{want['cast_in_place']}")
        # A cut seat is right for every cut, fancies included (#81): the AI models the stone as metal, so
        # job.step_seats cuts the stone body out of the head; setter-set stones get that nominal seat and the setter
        # cuts the bearing into it. The holder and the cast-in-place mode are what the policy decides (above).
    inlaid = inlay_stone_rows(v, karat, problems)
    data = {'stone_type': st, 'stones': checked, 'inlay_stones': inlaid}
    if seats.get('verdict') == FAIL:
        problems.append('the seated mesh is not watertight')
    if problems:
        return FAIL, '; '.join(problems[:3]), data | {'problems': problems}
    return PASS, f'{len(checked)} stone rows valid for {st}' + (f', {len(inlaid)} inlay stones' if inlaid else ''), data


def inlay_stone_rows(v: JobView, karat: int, problems: list) -> list:
    """The coloured stones job.step_inlays set (from the photo, or from the mesh's plates: baked_stones), each
    against the policy for its own stone type: a holder and a size the policy accepts. Onyx is setter-set and has
    no policy row. Appends to `problems`; returns the rows checked."""
    rep = v.step_report('inlays') or {}
    if (v.step('inlays') or {}).get('verdict') != PASS or not rep.get('stones'):
        return []
    P = module('stone_policy')
    out = []
    for r in rep['stones']:
        stype, cut = r.get('stone_type'), r.get('shape') or 'round'
        size = r.get('size') or [None, None]
        if stype == 'onyx' or P is None:
            continue
        if size[-1] is None:
            problems.append(f"inlay {r.get('role')} {cut}: no size")
            continue
        try:
            rules = P.construction_rules(stype, {'cabochon_round': 'cabochon'}.get(cut, cut), float(size[-1]),
                                         karat, r.get('setting'), stone_colour=r.get('colour'))
        except ValueError as e:
            problems.append(f"inlay {r.get('role')} {cut} {size[-1]} mm: {e}")
            continue
        out.append({'role': r.get('role'), 'cut': cut, 'size_mm': size, 'stone_type': stype,
                    'setting': r.get('setting'), 'source': r.get('source')})
        if r.get('setting') != rules['setting'] or bool(r.get('cast_in_place')) != bool(rules['cast_in_place']):
            problems.append(f"inlay {r.get('role')} {cut}: holder {r.get('setting')!r} cast-in-place "
                            f"{r.get('cast_in_place')}, the policy for {stype} says {rules['setting']!r} "
                            f"{rules['cast_in_place']}")
    return out


def check_watertight(v: JobView, **_):
    """The delivered STL is the closed solids the order asks for, and the 3DM holds the same metal (final gate)."""
    closed = next(r for r in v.final_gate.group('watertight') if r.name == 'stl.closed')
    vol = float(v.mesh.volume)
    data = {'faces': len(v.mesh.faces), 'volume_mm3': round(vol, 3), 'expected_bodies': cast_bodies(v)}
    claimed = v.output.get('solid')
    if claimed is not None and bool(claimed) != closed.ok:  # 011 claimed a solid over 24 non-manifold edges
        return gate_verdict(v, 'watertight', FAIL, f'the job reported solid={claimed} but the delivered STL reads '
                            f"{'clean' if closed.ok else closed.reason}", data)
    return gate_verdict(v, 'watertight', PASS, f'watertight, {vol:.3f} mm3, {data["expected_bodies"]} bodies', data)


def matrix_views(v: JobView) -> dict:
    """render_job's per-view rows for the renders made in the matrix studio (#296): {render file: row}. That studio's
    image is opaque on a white sweep, so `judge.judge_render_quality`'s ranges (high-key renders on a transparent
    background) misread it (pavedome, #346: object_luma 0.614, highlight 0.003 on every view); its bar,
    `render.matrix_verdict` (resolution, piece px, look metrics inside render_judge.MATRIX_RANGES, gem containment),
    is measured on the posed meshes' masks while rendering and recorded per view."""
    rows = {}
    for rep_path in (v.dir / 'renders').glob('*/render_report.json'):
        try:
            rep = json.loads(rep_path.read_text())
        except (OSError, ValueError):
            continue
        if rep.get('studio') != 'matrix':
            continue
        for row in rep.get('views') or []:
            if row.get('file') and row.get('verdict'):
                rows[(rep_path.parent / row['file']).resolve()] = row
    return rows


def picture_problem(v: JobView, picture: Path, recorded: dict) -> str | None:
    """Why a verdict recorded while rendering does not speak for the file on disk: another or a damaged picture."""
    name = str(picture.resolve().relative_to(v.dir.resolve()))
    if name not in recorded:
        return 'not measured: the render step recorded no sha256 for this picture'
    found = hashlib.sha256(picture.read_bytes()).hexdigest()
    return None if found == recorded[name] else \
        f'not the picture that was judged: sha256 {found[:12]}, judged {recorded[name][:12]}'


def check_render_quality(v: JobView, **_):
    J = module('judge')
    if J is None:
        raise Unverifiable('engine/judge.py missing')
    renders = v.renders()
    if not renders:
        raise Unverifiable('no renders')
    step = v.step('render') or {}
    if step.get('status') == 'failed' or step.get('verdict') == FAIL:
        raise Unverifiable(f"the render step failed: {str(step.get('report'))[:160]}")
    srep = step.get('report') if isinstance(step.get('report'), dict) else {}
    # Blender renders are judged on the ranges for their metal (render.judge_ranges: the calibration set is all
    # rose gold, so white metals drop the saturation floor and yellow gold the ceiling); the stub on the strict ones
    R = module('render') if srep.get('renderer') == 'blender' and srep.get('metal') else None
    ranges = R.judge_ranges(srep['metal'])[0] if R is not None else None
    per, bad = {}, []
    matrix = matrix_views(v) if R is not None else {}
    for r in renders:
        row = matrix.get(r.resolve())
        if row is not None:  # the matrix studio's own bar, measured on the posed meshes' masks (#346)
            other = picture_problem(v, r, srep.get('sha256') or {})
            q = J.RenderQuality('reject' if other else row.get('verdict'),
                                ([other] if other else []) + list(row.get('failures') or []), row.get('look') or {})
        else:
            q = J.judge_render_quality(str(r), ranges) if ranges else J.judge_render_quality(str(r))
        per[v.render_name(r)] = {'verdict': q.verdict, 'failures': q.failures}
        if q.verdict != 'catalogue':
            bad.append(f'{v.render_name(r)}: {", ".join(q.failures[:2])}')
    data = {'renders': per, 'renderer': (step.get('report') or {}).get('renderer') if isinstance(
        step.get('report'), dict) else None, 'bar': 'matrix' if matrix else 'judge'}
    if bad:
        return FAIL, f'{len(bad)}/{len(renders)} renders below catalogue quality ({bad[0]})', data
    return PASS, f'{len(renders)} renders at catalogue quality', data


READING_STEPS = ('understand', 'recommend')


def undeliverable_steps(steps) -> list[str]:
    """Why a `partial` job (engine/job.py summarise) is not deliverable, whatever the checks measure (#285, ledger
    #50): the photo's reading or its recommendation failed or never ran its module (W2: an invalid reading, so no
    seats, no stones, raw Tripo metal delivered), a step ran a marked stub, or a module was missing. An honest n/a
    skip ("no stones in the design", "no centre seat cut") and a best-effort step that failed and kept its input
    (symmetry, castfix, an escalation region that found nothing to rebuild) leave a deliverable job; the checks
    judge what it delivered."""
    why = []
    for s in steps:
        name, st, rep = s.get('step'), s.get('status'), str(s.get('report') or '')[:160]
        if st == 'stub':
            why.append(f'{name} ran a stub ({rep})')
        elif st == 'skipped' and 'not merged' in rep:
            why.append(f'{name}: module missing ({rep})')
        elif name in READING_STEPS and st in ('failed', 'skipped'):
            why.append(f'{name} {st}: {rep}')
        elif name == 'export' and s.get('verdict') == 'fail' and isinstance(s.get('report'), dict):
            integ = s['report'].get('stl_integrity') or {}  # the written STL read back (Phase 0 step 0.4)
            why.append(f"the delivered STL is not one clean closed solid: {'; '.join(integ.get('why') or ['?'])}")
        elif name == 'closures' and st == 'failed':  # something that opens does not work as built
            why.append(rep)
        elif name == 'photo_match' and st == 'failed':  # the judge still sees another piece than the photo's
            why.append(rep)
        elif name == 'quality' and (st == 'failed' or s.get('verdict') == 'fail'):  # cad.quality's gate (#294)
            why.append(f'quality gate rejected the piece: {(s.get("report") or {}).get("summary", rep)}'
                       if isinstance(s.get('report'), dict) else f'quality {st}: {rep}')
    return why


CHECK_FNS = {'design_match': check_design_match, 'castability': check_castability, 'ring_id': check_ring_id,
             'weight': check_weight, 'stone_seats': check_stone_seats, 'watertight': check_watertight,
             'render_quality': check_render_quality}


def verify(job_dir, *, photo=None, vision=None, vision_key=None, checks=CHECKS, report=None, mesh=None,
           weight_range=None, rerun_castability=False, write=True, offline=False) -> Verdict:
    """Run every check on a finished job. Nothing is skipped: a check that cannot run fails, with the reason.
    mesh: measure the caller's own mesh instead of the delivered files (a field report, a CAD study).
    offline: the test mode of the module docstring; its verdict never passes."""
    v = JobView(job_dir, photo=photo, report=report, mesh=mesh)
    kw = dict(vision=vision, vision_key=vision_key, weight_range=weight_range, rerun_castability=rerun_castability,
              offline=offline)
    out = []
    if offline:
        out.append(Check(OFFLINE, FAIL, 'offline test mode: recorded judgments are replayed unchecked; not a delivery '
                         'verdict'))
    if v.report.get('status') == 'failed':
        out.append(Check('job', FAIL, f"the job stopped: {v.report.get('error', '?')}"))
    else:
        why = undeliverable_steps(v.report.get('steps') or [])
        if why:
            out.append(Check('job', FAIL, f"the job is partial: {'; '.join(why)}", {'steps': why}))
    for name in checks:
        try:
            status, reason, data = CHECK_FNS[name](v, **kw)
        except Unverifiable as e:
            status, reason, data = FAIL, f'could not verify: {e}', {'unverifiable': True}
        except Exception as e:  # a crashing check is a failed check, never a silent pass
            status, reason, data = FAIL, f'check crashed: {type(e).__name__}: {e}', {'unverifiable': True}
        out.append(Check(name, status, reason, _plain(data)))
    verdict = Verdict(out)
    if write and v.dir.exists():
        (v.dir / 'verify.json').write_text(json.dumps(verdict.to_dict(), indent=1))
    return verdict


def _plain(o):
    if isinstance(o, dict):
        return {str(k): _plain(x) for k, x in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(x) for x in o]
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    return o


def summary(verdict: Verdict) -> str:
    return '\n'.join(f"  {'✓' if c.ok else '✗'} {c.name:15s} {c.status:4s}  {c.reason}" for c in verdict.checks)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='Verify a finished job before delivery (ledger #49).')
    ap.add_argument('job_dir')
    ap.add_argument('--photo')
    ap.add_argument('--judgments', help='recorded vision judgments (JSON) for development')
    ap.add_argument('--key', help='key of this job in --judgments')
    ap.add_argument('--digest', action='store_true', help='print the digest a recorded judgment of this job must carry')
    ap.add_argument('--offline-test', action='store_true', help='replay judgments of other files; never passes')
    ap.add_argument('--anthropic', action='store_true', help='launch: judge with the Anthropic API')
    a = ap.parse_args(argv)
    if a.digest:
        print(judged_digest(JobView(a.job_dir)))
        return 0
    J = module('judge')
    vision = (J.RecordedVisionProvider(a.judgments) if a.judgments else
              module('card_judge').CardJudge() if a.anthropic else None)
    v = verify(a.job_dir, photo=a.photo, vision=vision, vision_key=a.key, offline=a.offline_test)
    print(('PASSED' if v.passed else f'FAILED: {", ".join(v.failing)}') + '\n' + summary(v))
    return 0 if v.passed else 1


if __name__ == '__main__':
    sys.exit(main())
