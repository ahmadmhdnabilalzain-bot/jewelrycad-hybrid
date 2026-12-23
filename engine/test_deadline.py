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


def stopped(fn, limit_s, folder=None):
    t = time.time()
    try:
        D.watched(fn, limit_s, folder)
    except D.Stopped as e:
        return e, time.time() - t
    raise AssertionError('the child was not stopped')


def hang(folder, pids, step='castability'):
    """A step stuck in native code, deaf to signals Python would handle, with a child and a grandchild of its own."""
    def fn():
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        with D.StepClock(folder).step(step):
            p = subprocess.Popen(['sh', '-c', 'sleep 300 & echo $!; wait'], stdout=subprocess.PIPE, text=True)
            pids.write_text(f'{os.getpid()} {p.pid} {p.stdout.readline()}')
            time.sleep(300)
    return fn


def test_no_total_time():
    """#114: one start for the record of the minutes; nothing else about the job's time."""
    d = D.Deadline.start(1000)
    assert not hasattr(d, 'stl_by') and list(d.summary()) == ['elapsed_s']


def test_answer_and_failure():
    assert D.watched(lambda: {'a': [1, 2]}, 20) == {'a': [1, 2]}

    def fails():
        raise ValueError('ring 7')
    try:
        D.watched(fails, 20)
        raise AssertionError('no error')
    except D.ChildFailed as e:
        assert str(e) == 'ValueError: ring 7'


def test_step_limit_kills_everything():
    pids, kept = TMP / 'pids', dict(D.STEP_SECONDS)
    D.STEP_SECONDS['castability'] = 1
    try:
        e, took = stopped(hang(TMP / 'a', pids), 60, TMP / 'a')
    finally:
        D.STEP_SECONDS.update(kept)
    assert str(e) == 'castability ran past its 1 s limit' and took < 15, (e, took)
    assert len(pids.read_text().split()) == 3 and all_dead(pids.read_text())
    assert not (TMP / 'a' / D.STEP_FILE).exists()


def test_a_child_that_hangs_outside_any_step_is_stopped():
    pids = TMP / 'pids2'

    def stuck():
        p = subprocess.Popen(['sh', '-c', 'sleep 300 & echo $!; wait'], stdout=subprocess.PIPE, text=True)
        pids.write_text(f'{os.getpid()} {p.pid} {p.stdout.readline()}')
        time.sleep(300)
    e, took = stopped(stuck, 2)
    assert str(e) == 'no step ran for 2 s' and took < 15, (e, took)
    assert all_dead(pids.read_text())


def test_crash_names_the_step():
    def crash():
        with D.StepClock(TMP / 'c').step('cad_build'):
            os.kill(os.getpid(), signal.SIGSEGV)
    e, _ = stopped(crash, 20, TMP / 'c')
    assert str(e) == 'cad_build crashed (SIGSEGV)' , e


def test_killed_parent_leaves_no_orphan():
    pids = TMP / 'pids3'
    code = (f'import sys, time, os; sys.path.insert(0, {str(Path(__file__).parent)!r})\n'
            'import deadline as D\nfrom pathlib import Path\n'
            f'D.watched(lambda: (Path({str(pids)!r}).write_text(str(os.getpid())), time.sleep(300)), 60)')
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
