"""Run: python engine/test_deadline.py (offline; real child processes, short limits instead of the real one)."""
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import deadline as D  # noqa: E402

TMP = Path(tempfile.mkdtemp())


def alive(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()[0] != 'Z'
    except FileNotFoundError:
        return False


def all_dead(pids: str, within=10) -> bool:
    """A killed process is gone when the kernel gets to it: on a loaded machine that is not the same instant."""
    end = time.time() + within
    while any(alive(p) for p in pids.split()):
        if time.time() > end:
            return False
        time.sleep(0.05)
    return True


def stopped(fn, by, folder=None):
    t = time.time()
    try:
        D.watched(fn, by, folder)
    except D.Stopped as e:
        return e, time.time() - t
    raise AssertionError('the child was not stopped')


def hang(folder, pids, step='castability'):
    """A step stuck in native code, deaf to signals Python would handle, with a child and a grandchild of its own."""
    def fn():
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        with D.StepClock(folder, time.time() + 60).step(step):
            p = subprocess.Popen(['sh', '-c', 'sleep 300 & echo $!; wait'], stdout=subprocess.PIPE, text=True)
            pids.write_text(f'{os.getpid()} {p.pid} {p.stdout.readline()}')
            time.sleep(300)
    return fn


def test_moments():
    d = D.Deadline.start(1000)
    assert d.build_by < d.stl_by == 1000 + D.LIMIT_SECONDS == 11800 < d.pictures_by
    assert all(s < D.LIMIT_SECONDS for s in (*D.STEP_SECONDS.values(), D.OTHER_STEP_SECONDS))


def test_answer_and_failure():
    assert D.watched(lambda: {'a': [1, 2]}, time.time() + 20) == {'a': [1, 2]}

    def fails():
        raise ValueError('ring 7')
    try:
        D.watched(fails, time.time() + 20)
        raise AssertionError('no error')
    except D.ChildFailed as e:
        assert str(e) == 'ValueError: ring 7'


def test_step_limit_kills_everything():
    pids, kept = TMP / 'pids', dict(D.STEP_SECONDS)
    D.STEP_SECONDS['castability'] = 1
    try:
        e, took = stopped(hang(TMP / 'a', pids), time.time() + 60, TMP / 'a')
    finally:
        D.STEP_SECONDS.update(kept)
    assert str(e) == 'castability ran past its 1 s limit' and not e.out_of_time and took < 15, (e, took)
    assert len(pids.read_text().split()) == 3 and all_dead(pids.read_text())
    assert not (TMP / 'a' / D.STEP_FILE).exists()


def test_job_limit_kills_everything():
    pids = TMP / 'pids2'
    e, took = stopped(hang(TMP / 'b', pids), time.time() + 2, TMP / 'b')
    assert str(e) == "castability was stopped: the job's time is over" and e.out_of_time and took < 15, (e, took)
    assert all_dead(pids.read_text())


def test_crash_names_the_step():
    def crash():
        with D.StepClock(TMP / 'c', time.time() + 60).step('cad_build'):
            os.kill(os.getpid(), signal.SIGSEGV)
    e, _ = stopped(crash, time.time() + 20, TMP / 'c')
    assert str(e) == 'cad_build crashed (SIGSEGV)' and not e.out_of_time, e


def test_no_step_begins_after_its_time():
    ran = []

    def late():
        try:
            with D.StepClock(TMP / 'd', time.time() - 1).step('export'):
                ran.append(1)
        except Exception:  # what a step's own handler does
            ran.append(2)
    e, _ = stopped(late, time.time() + 20, TMP / 'd')
    assert e.out_of_time and 'export was not started' in str(e) and not ran, (e, ran)


def test_killed_parent_leaves_no_orphan():
    pids = TMP / 'pids3'
    code = (f'import sys, time, os; sys.path.insert(0, {str(Path(__file__).parent)!r})\n'
            'import deadline as D\nfrom pathlib import Path\n'
            f'D.watched(lambda: (Path({str(pids)!r}).write_text(str(os.getpid())), time.sleep(300)), time.time() + 60)')
    p = subprocess.Popen([sys.executable, '-c', code])
    for _ in range(300):
        if pids.exists() and pids.read_text():
            break
        time.sleep(0.1)
    p.kill()
    p.wait()
    assert all_dead(pids.read_text())


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
