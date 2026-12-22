"""Run: python engine/test_saved_work.py (offline). A stage that is started again, by the customer or for a change round,
gets its paid work back from the app and buys nothing twice. The stages, the ladder and the Tripo client run for real;
the web app (tools/contract_loopback.py), Tripo's answers and run_job are stand-ins."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / 'tools'))
import contract as C  # noqa: E402
import retry as R  # noqa: E402
import saved_work  # noqa: E402
import test_job_flow as F  # noqa: E402
import test_retry as T  # noqa: E402
import test_variations as TV  # noqa: E402
import tripo_generate as G  # noqa: E402
import variations as VA  # noqa: E402
from contract_loopback import LoopbackApp  # noqa: E402

TMP = Path(tempfile.mkdtemp())
SPEC = TV.solitaire()
RING = {'kind': 'ring', 'system': 'US', 'value': '7', 'inner_diameter_mm': 17.32, 'us_size': 7}
os.environ.pop('ANTHROPIC_API_KEY', None)
C.say = lambda event, **fields: None
C.DOWNLOAD_WAITS = ()


class Killed(BaseException):
    """The runner is gone in this moment: nothing after it runs."""


def picture(corner=255) -> bytes:
    """A gold piece; `corner` makes it another photo."""
    image, out = TV.gold_image(), io.BytesIO()
    image.putpixel((0, 0), (corner, 255, 255))
    image.save(out, 'PNG')
    return out.getvalue()


class Tripo(TV.FakeTripo):
    """Counts what is bought; `lose` is raised instead of the n-th picture."""

    def __init__(self, lose=None):
        super().__init__()
        self.lose = lose or {}

    @property
    def bought(self):
        return sum(m == 'POST' and '/generation/' in u for m, u in self.calls)

    def request(self, method, url, **kw):
        if url.endswith('/account/usage/history'):  # lists a task only some 30 minutes after it ended
            self.calls.append((method, url))
            return TV.FakeResp(200, {'code': 0, 'data': {'items': []}})
        return super().request(method, url, **kw)

    def get(self, url, timeout=None):
        if gone := self.lose.pop(self.bought, None):
            raise gone
        return super().get(url, timeout)


class Design:
    """One design in the web app: what its runs leave reaches the next one, as web/lib/savedWork.ts does it."""

    def __init__(self, photo=None):
        self.app, self.photo = LoopbackApp(), photo or picture()
        self.attempt, self.saved = 0, {}

    def run(self, stage, params, answers=None, **kw):
        """One run of a stage -> its final report, or None when it was killed."""
        self.attempt += 1
        run_id = self.app.offer(stage, self.photo, params, attempt=self.attempt, **self.saved)
        for what, statuses in (answers or {}).items():
            self.app.answer(what, *statuses)
        work = Path(tempfile.mkdtemp(dir=TMP))
        try:
            report = C.run_stage(C.App(run_id, self.app.url, self.app.secret, work, waits=(0,)), work, **kw)['report']
        except Killed:
            report = None
        self.keep(work, report)
        return report

    def keep(self, work, report):
        if self.app.booked:
            self.saved['records'] = self.app.booked[-1]
        if any(f['name'] == 'work.zip' for f in (report or {}).get('files') or []):
            data = self.app.public['work'] = self.app.files['work.zip']
            self.saved['saved_files'] = [{'name': 'work.zip', 'size': len(data), 'url': f'{self.app.url}/work',
                                          'sha256': hashlib.sha256(data).hexdigest()}]

    def credits(self) -> float:
        return json.loads(self.saved['records']['credits.json'])['spent']


def client(tripo):
    return VA.TripoImageClient('k', base='https://t/v3', session=tripo, sleep=lambda s: None)


def nothing_passes(*_):
    return {'passed': False, 'reason': 'the design changed'}


def everything_passes(*_):
    return {'passed': True}


def variations(design, tripo, judge=nothing_passes, answers=None, **params):
    return design.run('variations', {'spec': SPEC, 'n': 3, **params}, answers, client=client(tripo), judge=judge)


def test_failed_variations_are_not_bought_again():
    """ORCH-02: the customer presses "try again": the pictures that were paid for come back, and the credit cap goes on
    where the last run left it."""
    design, tripo = Design(), Tripo()
    assert variations(design, tripo, variation_credit_cap=25)['status'] == 'failed'
    first, spent = tripo.bought, design.credits()
    assert 2 <= first <= 5 and spent == 5 * first, (first, spent)
    assert variations(design, tripo, variation_credit_cap=25)['status'] == 'failed'
    assert tripo.bought <= 5 and design.credits() <= 25, (first, tripo.bought, design.credits())  # the cap of the design
    before = tripo.bought
    assert variations(design, tripo, variation_credit_cap=25)['status'] == 'failed'
    assert tripo.bought == before
    done = variations(design, Tripo(), judge=everything_passes, variation_credit_cap=25)
    assert done['status'] == 'done' and tripo.bought == before, done  # shown from what was paid for


def test_killed_run_is_booked_before_it_pays():
    """The runner dies while the second picture is on its way and saves nothing: the app has both requests on record. The
    next run fetches the pictures by their task ids."""
    design = Design()
    assert variations(design, Tripo(lose={2: Killed()}), judge=everything_passes) is None
    assert 'saved_files' not in design.saved and len(design.app.booked) >= 2, design.saved
    names = sorted(design.saved['records'])
    assert sum(n.endswith('.task.json') for n in names) == 2, names
    tripo = Tripo()
    tripo.n = 2  # the two tasks of the first run
    report = variations(design, tripo, judge=everything_passes)
    assert report['status'] == 'done' and tripo.bought == 0, (report, tripo.calls)
    fetched = {u.rsplit('/', 1)[1] for _, u in tripo.calls if '/tasks/' in u}
    assert fetched == {'task-1', 'task-2'}, fetched


def test_run_killed_before_the_answer():
    """Dead while the paid request itself was out: the next run knows that it was sent, buys nothing beside it and
    counts it."""
    class Dies(Tripo):
        def request(self, method, url, **kw):
            answer = super().request(method, url, **kw)
            if '/generation/' in url:
                raise Killed()
            return answer
    design, tripo = Design(), Tripo()
    assert variations(design, Dies()) is None
    assert any(n.endswith('.started.json') for n in design.saved['records']), design.saved
    assert variations(design, tripo)['status'] == 'failed'
    assert tripo.bought == 0 and design.credits() == VA.CreditBudget().default_estimate, (tripo.calls, design.credits())


def test_nothing_is_bought_that_cannot_be_booked():
    for status in (409, 422, 500):  # the customer moved on | the app does not take it | the app is down
        tripo = Tripo()
        design = Design()
        with contextlib.suppress(C.NotCurrent, C.NotAccepted):  # (an app that is down gets its report from `close`)
            variations(design, tripo, answers={'records': [status] * 40})
        assert tripo.bought == 0, (status, tripo.calls)


def test_saved_work_that_cannot_be_had_stops_the_stage():
    """The app says there is paid work and it cannot be read: nothing is bought, the stage ends as failed (which alerts a
    person, web/lib/engineReports.ts) and the saved work is not replaced by an emptier one."""
    design = Design()
    variations(design, Tripo())
    good = dict(design.saved)
    archive = design.app.public['work']
    cut = archive[:len(archive) // 2]

    def broken(data=archive, records=None, **file):
        design.app.public['work'] = data
        sha = hashlib.sha256(data).hexdigest()
        return {'records': records or good['records'], 'saved_files': [{**good['saved_files'][0], 'sha256': sha, **file}]}
    for why, saved in {'gone': broken(url=f'{design.app.url}/nothing'), 'another file': broken(sha256='0' * 64),
                       'not an archive': broken(cut), 'a broken record': broken(records={'credits.json': '{"spent": 1'}),
                       'a record outside': broken(records={'../../credits.json': '{}'})}.items():
        design.app.public['work'] = cut if why == 'not an archive' else archive
        design.saved, tripo = dict(saved), Tripo()
        report = variations(design, tripo, judge=everything_passes)
        assert report['status'] == 'failed' and tripo.bought == 0 and not tripo.calls, (why, report, tripo.calls)
        assert report['message'].startswith('Unreadable') and design.saved == saved, (why, report)
        assert 'work.zip' not in {f['name'] for f in report['files']} and not design.app.booked, (why, report)


def test_pictures_belong_to_their_photo_and_design():
    """Another photo or another reading never gets the pictures of the first, but it pays from the same budget."""
    other = json.loads(json.dumps(SPEC))
    other['stones'][0]['shape'] = 'oval'
    for change in ({'photo': picture(200)}, {'spec': other}):
        design, tripo = Design(), Tripo()
        variations(design, tripo)
        bought, spent = tripo.bought, design.credits()
        design.photo = change.get('photo', design.photo)
        report = variations(design, tripo, judge=everything_passes, spec=change.get('spec', SPEC))
        assert report['status'] == 'done' and tripo.bought > bought and design.credits() > spent, (change, report)


# ---------------------------------------------------------------- build

@contextlib.contextmanager
def builds(name, rule=lambda r: ([], {}), **tripo):
    """-> (job, build): `build(design, **params)` runs the build stage over the real ladder, with a run_job that only
    asks for its mesh."""
    job = F.Job(name)

    def guard(photo, size, karat, weight_version, stone_type, job_dir, *, vision=None, vision_key=None, **kw):
        shown.append(kw.get('resume', False))
        report = R.guarded_job(photo, 7, karat, weight_version, stone_type, job_dir, runner=runner, cache=R.TripoCache(None),
                               verifier=T.gate(rule), record_regression=False, isolate=False,
                               **{k: kw[k] for k in ('resume', 'max_tripo_calls') if k in kw})
        d = job_dir / 'delivery'
        if report['status'] == 'delivered':
            write_delivery(d)
        return report

    def build(design, **params):
        return design.run('build', {'piece_type': 'ring', 'size': RING, 'karat': '18k', 'gold_colour': None,
                                    'weight_version': 'recommended', 'stone_type': 'cz', 'stone_types': ['cz'],
                                    'spec': SPEC, 'variation': None, **params}, guard=guard, vision=object())
    runner, shown = job.runner(), []
    build.resumed = shown
    with F.tripo_server(job, **tripo):
        yield job, build


def write_delivery(d: Path):
    from PIL import Image
    (d / 'renders').mkdir(parents=True, exist_ok=True)
    names = [f'renders/render_{i:02d}.png' for i in range(1, 7)]
    for n in names:
        Image.new('RGB', (8, 8)).save(d / n)
    files = {'stl': 'design_metal.stl', '3dm': 'design.3dm', 'pdf': 'design_spec.pdf'}
    for n in files.values():
        (d / n).write_bytes(b'x')
    (d / 'job_report.json').write_text(json.dumps({'output': {'renders': names, 'files': files, 'castability': 'pass'}}))


def test_change_round_builds_from_the_mesh_that_is_paid():
    """A delivered build, then "white gold": the mesh is not bought again, and nothing else of the old order is used."""
    with builds('change') as (job, build):
        design = Design()
        assert build(design)['status'] == 'done' and job.count('paid') == 1
        inside = zipfile.ZipFile(io.BytesIO(design.app.public['work'])).namelist()
        assert inside and all(n.startswith('tripo/') for n in inside), inside  # the paid part only
        report = build(design, changes=[{'id': 'c1', 'text': 'white gold', 'latest': True}])
        assert report['status'] == 'done' and job.count('paid') == 1, report
        assert job.count('run') == 2 and build.resumed == [False, False]


def test_build_started_again():
    """The runner of a build died after its mesh was paid for; and one that is finalizing is started again: both go on
    with that mesh. The calls of all runs count towards the design's limit."""
    with builds('again', rule=lambda r: (['ring_id'], {})) as (job, build):
        design, kept = Design(), F.R.module('tripo_generate').requests.get

        def die(url, timeout=None):
            raise Killed()
        F.R.module('tripo_generate').requests.get = die
        assert build(design) is None and job.count('paid') == 1 and 'saved_files' not in design.saved
        F.R.module('tripo_generate').requests.get = kept
        assert build(design)['status'] == 'finalizing'
        paid = job.count('paid')
        assert paid <= R.MAX_TRIPO_CALLS + R.ESCALATION_TRIPO_CALLS + 1, paid  # one multiview is two requests
        runs = job.count('run')
        assert build(design)['status'] == 'finalizing' and build.resumed[-1] is True
        assert job.count('paid') == paid and job.count('run') == runs, (paid, runs)  # the same ladder is not run twice


def test_same_photo_on_another_processor_is_the_same_purchase():
    """The photo is cut out again in every run, and the cut-out can differ in a few pixels."""
    with builds('pixels') as (job, _):
        cache, folder = R.TripoCache(None), TMP / 'pixels'
        for n, photo in ((1, b'the photo'), (1, b'the photo'), (2, b'another photo')):
            budget = R.Budget(3, folder)
            source, cut = TMP / 'p.png', TMP / 'cut.png'
            source.write_bytes(photo)
            cut.write_bytes(photo + bytes([job.count('ask'), len(budget.log)]))
            R.cached_generate({'autofix': True}, cache, budget, source=source)(cut, TMP / 'x')
            assert job.count('paid') == n and R.Budget(3, folder).credits == 0, budget.log


def test_a_result_that_got_lost_costs_nothing_more():
    """Fetched again by its task id, a mesh keeps what it cost."""
    folder = TMP / 'lost_result'
    budget, photo = R.Budget(3, folder), TMP / 'photo.png'
    photo.write_bytes(b'p')

    def pay(image, out, options):
        (out / 'tripo.task.json').write_text('{"task_id": "t1"}')
        (out / 'tripo.glb').write_bytes(b'glTF')
        return out / 'tripo.glb', {'credits': costs.pop()}
    costs = [0, 40]
    generate = R.cached_generate({'autofix': True}, R.TripoCache(None), budget, pay, source=photo)
    glb, _ = generate(photo, TMP)
    glb.unlink()
    generate(photo, TMP)
    assert R.Budget(3, folder).credits == 40 and budget.calls == 1, budget.log


def test_another_order_keeps_only_what_was_paid():
    work, photo = Path(tempfile.mkdtemp(dir=TMP)), TMP / 'order.png'
    photo.write_bytes(b'p')
    assert not saved_work.same_order(work, saved_work.key_of(photo, karat='18k'))
    for name in ('job_report.json', 'attempts/00/job_report.json', 'tripo/k/tripo.glb'):
        (work / 'build' / name).parent.mkdir(parents=True, exist_ok=True)
        (work / 'build' / name).write_text('{}')
    assert saved_work.same_order(work, saved_work.key_of(photo, karat='18k'))
    assert (work / 'build/attempts').exists()
    assert not saved_work.same_order(work, saved_work.key_of(photo, karat='21k'))
    assert sorted(p.name for p in (work / 'build').iterdir()) == [saved_work.ORDER_FILE, 'tripo']


def test_records_replace_older_ones():
    """The booked records are newer than the archive's: a request that was answered since is not open again."""
    work = Path(tempfile.mkdtemp(dir=TMP))
    zipped = work / 'old.zip'
    with zipfile.ZipFile(zipped, 'w') as z:
        z.writestr('tripo/k/tripo.started.json', '{}')
        z.writestr('tripo/k/input.png', 'x')
    saved_work.restore('build', work, zipped, {'tripo/k/tripo.task.json': '{"task_id": "t"}'})
    assert sorted(p.name for p in (work / 'build/tripo/k').iterdir()) == ['input.png', 'tripo.task.json']
    assert saved_work.records('build', work) == {'tripo/k/tripo.task.json': '{"task_id": "t"}'}
    assert G.keep_records is None  # nothing stays set after a run


if __name__ == '__main__':
    for name, f in [x for x in globals().items() if x[0].startswith('test_') and callable(x[1])]:
        f()
        print('ok', name, flush=True)
