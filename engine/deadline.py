"""At most LIMIT_SECONDS from the photo to a verified castable STL: the clock of a job, and the stop that works inside an attempt.

    clock      started ──────── build_by ──────── stl_by ──────── pictures_by
               geometry, export   check renders      catalogue      upload
                                  and final check    pictures

- Deadline: the four moments of one job. LIMIT_SECONDS (tools/gate_rules.py) is the only place the limit is written.
- StepClock: asked before every step (engine/job.py Steps): no step begins once its time is over, and the step that
  runs is written to STEP_FILE with its own limit.
- watched: runs an attempt in a child process and kills it, with everything it started (Blender, the CAD child), when
  the running step passes its limit or the job its own. A step that hangs or crashes in native code answers no
  exception, so only another process can end it.
"""
from __future__ import annotations

import contextlib
import ctypes
import json
import os
import pickle
import select
import signal
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from gate_rules import LIMIT_SECONDS, NEW_ATTEMPT_SECONDS  # noqa: E402

PICTURES_SECONDS = 15 * 60  # after the verified STL: the catalogue pictures that do not fit in the design time
UPLOAD_SECONDS = 5 * 60     # the last minutes of a run: previews, files, the final report
STEP_FILE = 'step_now.json'

# The longest a step may take. A limit names the step that hangs, so the next attempt still has time; it is no target.
# Longest measured (analysis/**/*.json step records, 4 loaded cores): finish 794 s, export 531 s, quality 326 s,
# castability 223 s; Tripo's slowest of 53 tasks took 337 s.
STEP_SECONDS = {
    'photo_gate': 300, 'preprocess': 300, 'understand': 300, 'reading_check': 600, 'photo_detail': 300,
    'recommend': 120, 'stone_options': 120, 'cad_intent': 300, 'image_to_3d': 600, 'quality': 900, 'castability': 900,
}
OTHER_STEP_SECONDS = 21 * 60  # one more than the CAD build's own 20 (cad/isolate.py), which names the ring's element
POLL_SECONDS = 0.5


def step_limit(name: str) -> float:
    return STEP_SECONDS.get(name, OTHER_STEP_SECONDS)


class OutOfTime(BaseException):
    """The job's time is over. Not an Exception, so no step's own handler takes it for a failure and goes on."""


class Stopped(Exception):
    """The child process ended without an answer. `out_of_time`: the job's time is over, not only one step's.
    `step`: the STEP_FILE record of the step it ended in, when one was running."""

    def __init__(self, why: str, out_of_time: bool = False, step: dict | None = None):
        super().__init__(why)
        self.out_of_time, self.step = out_of_time, step


class ChildFailed(Exception):
    """The function raised in the child process: its type, message and traceback as text."""


@dataclass(frozen=True)
class Deadline:
    """The moments of one job, in seconds since the epoch: one clock for every process of the job."""
    started: float

    @classmethod
    def start(cls, at: float | None = None) -> Deadline:
        return cls(time.time() if at is None else float(at))

    @property
    def build_by(self) -> float:
        return self.started + NEW_ATTEMPT_SECONDS

    @property
    def stl_by(self) -> float:
        return self.started + LIMIT_SECONDS

    @property
    def pictures_by(self) -> float:
        return self.stl_by + PICTURES_SECONDS

    def summary(self) -> dict:
        return {'limit_s': LIMIT_SECONDS, 'build_by_s': NEW_ATTEMPT_SECONDS,
                'pictures_by_s': LIMIT_SECONDS + PICTURES_SECONDS, 'elapsed_s': round(time.time() - self.started, 1)}


class StepClock:
    """What Steps.run asks: `with clock.step(name)`. `by`: when this part of the job must have ended."""

    def __init__(self, folder: Path, by: float):
        self.file, self.by = Path(folder) / STEP_FILE, by

    @contextlib.contextmanager
    def step(self, name: str):
        now = time.time()
        if now >= self.by:
            raise OutOfTime(f"{name} was not started: the job's time is over")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        part = self.file.with_suffix('.part')
        part.write_text(json.dumps({'step': name, 'started': now, 'limit_s': step_limit(name)}))
        part.replace(self.file)  # the watcher never reads half a file
        try:
            yield
        finally:
            self.file.unlink(missing_ok=True)


def watched(fn, by: float, folder: Path | None = None):
    """fn() in a child process -> its result (picklable). Stopped: killed or crashed; ChildFailed: fn raised.
    `folder`: where the child's StepClock writes the running step."""
    step_file = None if folder is None else Path(folder) / STEP_FILE
    with tempfile.TemporaryDirectory(prefix='watched_') as tmp:
        answer = Path(tmp) / 'answer.pkl'
        sys.stdout.flush()
        sys.stderr.flush()
        parent = os.getpid()
        pid = os.fork()
        if pid == 0:
            _child(fn, answer, parent)  # never returns
        try:
            status, why, over = _watch(pid, by, step_file)
        except BaseException:  # the watcher itself was interrupted: leave nothing running
            kill_tree(pid)
            os.waitpid(pid, 0)
            raise
        step = _running(step_file)
        if step_file is not None:
            step_file.unlink(missing_ok=True)
        if why:
            raise Stopped(why, over, step)
        if not answer.exists():
            how = signal.Signals(-status).name if status < 0 else f'exit code {status}'
            raise Stopped(f"{step['step'] if step else 'the job'} crashed ({how})", step=step)
        kind, value = pickle.loads(answer.read_bytes())
    if kind == 'out_of_time':
        raise Stopped(value, out_of_time=True)
    if kind == 'failed':
        raise ChildFailed(value)
    return value


def _child(fn, answer: Path, parent: int):
    code = 1
    try:
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG: a killed parent leaves no orphan
        if os.getppid() == parent:
            try:
                out = 'ok', fn()
            except OutOfTime as e:
                out = 'out_of_time', str(e)
            except Exception as e:  # noqa: BLE001 - every failure crosses the process border by name
                traceback.print_exc()
                out = 'failed', f'{type(e).__name__}: {e}'
            answer.write_bytes(pickle.dumps(out))
            code = 0
    except BaseException:  # noqa: BLE001 - SystemExit, an answer that cannot be pickled: said in the log, then "crashed"
        traceback.print_exc()
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)


def _running(step_file: Path | None) -> dict | None:
    try:
        return json.loads(step_file.read_text()) if step_file is not None else None
    except FileNotFoundError:
        return None


def _watch(pid: int, by: float, step_file: Path | None) -> tuple[int, str | None, bool]:
    """Wait for the child -> (exit status, why it was killed or None, whether the whole job's time is over)."""
    fd = os.pidfd_open(pid)
    try:
        while not select.select([fd], [], [], POLL_SECONDS)[0]:
            now, step = time.time(), _running(step_file)
            name = step['step'] if step else 'the attempt'
            if now >= by:
                why, over = f"{name} was stopped: the job's time is over", True
            elif step and now - step['started'] > step['limit_s']:
                why, over = f"{name} ran past its {step['limit_s']:.0f} s limit", False
            else:
                continue
            kill_tree(pid)
            os.waitpid(pid, 0)
            return -signal.SIGKILL, why, over
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), None, False
    finally:
        os.close(fd)


def descendants(pid: int) -> list[int]:
    """Every process below pid, parents first."""
    children: dict[int, list[int]] = {}
    for stat in Path('/proc').glob('[0-9]*/stat'):
        with contextlib.suppress(OSError):  # it ended while we looked
            ppid = int(stat.read_text().rpartition(')')[2].split()[1])
            children.setdefault(ppid, []).append(int(stat.parent.name))
    found, todo = [], [pid]
    while todo:
        todo = [c for p in todo for c in children.get(p, [])]
        found += todo
    return found


def kill_tree(pid: int):
    """SIGKILL pid and everything below it. Each process is stopped before its children are listed, so none escapes."""
    held: list[int] = []
    while new := [p for p in (pid, *descendants(pid)) if p not in held]:
        for p in new:
            with contextlib.suppress(ProcessLookupError):
                os.kill(p, signal.SIGSTOP)
        held += new
    for p in reversed(held):
        with contextlib.suppress(ProcessLookupError):
            os.kill(p, signal.SIGKILL)
