"""Independent parts of one job in forked processes, when the machine has the memory for it.

    with side_by_side.start(write_the_files, 'files', gb=4.0) as files:
        ...the caller's own work...
        written = files.result()

The branch starts at once when `gb` fits, else its function runs in this process when `result` is asked: the same
answer, only later. Which of the two it was is said on stderr. `gb` is what running it beside costs: the branch and what
the caller takes meanwhile. What fits is the smaller of the machine's free memory, what was free when the first of the
running branches started less what they claim (they have not taken it all yet), and, if set, SIGN_OFF_GB less those claims. It is also never more than what keeps
this process and its branches under CEILING_GB, however much the machine has free. SIGN_OFF_GB=0 keeps everything in one
process (for a debugger or a profiler).

The pipe carries pickle: it is private to this process and its own fork, nothing from outside is read.

A branch gets a copy of the caller's memory: what it changes there is lost, so it must RETURN what it found (picklable)
or write it to disk. Its exception is raised by `result`, with its own type. Leaving the `with` kills an unread branch.

A fork copies one thread. A lock that another thread held (the geometry libraries keep pools of native threads) stays
shut in the child, which then hangs; spawn is no way out, as a branch is a closure over live meshes. So `result` waits
LIMIT_S at most, then asks the child where it stands, kills it, says both on stderr and runs the function here.
"""
from __future__ import annotations

import ctypes
import faulthandler
import multiprocessing
import os
import pickle
import signal
import sys
import tempfile
import time
import traceback
from pathlib import Path

LIMIT_ENV = 'SIGN_OFF_GB'
CEILING_GB = 10.0                        # one job on a 16 GB machine: the rest is the system's and what runs beside it
LIMIT_S = 600.0                          # the longest wait for a branch's answer; the slowest sampling takes minutes
_claimed: dict[int, float] = {}          # pid -> gb of the branches still running
_free_before = 0.0                       # free memory when the first of them started


def free_gb() -> float:
    """What the machine can still give (Linux MemAvailable); 0 where that cannot be read, so nothing runs beside."""
    try:
        lines = Path('/proc/meminfo').read_text().splitlines()
    except OSError:
        return 0.0
    return next((int(x.split()[1]) / 2**20 for x in lines if x.startswith('MemAvailable:')), 0.0)


def held_gb() -> float:
    """What this process holds now; 0 where that cannot be read (there nothing runs beside anyway)."""
    try:
        pages = int(Path('/proc/self/statm').read_text().split()[1])
    except OSError:
        return 0.0
    return pages * os.sysconf('SC_PAGE_SIZE') / 2**30


def room_gb() -> float:
    claimed, limit = sum(_claimed.values()), os.environ.get(LIMIT_ENV)
    room = min(free_gb(), _free_before - claimed) if _claimed else free_gb()
    room = min(room, CEILING_GB - held_gb() - claimed)
    return room if limit is None else min(room, float(limit) - claimed)


def listen(trace) -> None:
    """In a forked child: SIGUSR1 writes its threads' stacks to `trace`, even when it hangs on a lock."""
    faulthandler.register(signal.SIGUSR1, file=trace, all_threads=True)


def stood(pid: int, trace) -> str:
    """Where the listening child `pid` stands now: its innermost frames, on one line."""
    trace.seek(0, os.SEEK_END)
    start = trace.tell()
    os.kill(pid, signal.SIGUSR1)
    time.sleep(0.5)
    trace.seek(start)
    frames = [x.strip() for x in trace.read().splitlines() if x.startswith('  File ')]
    return f'{pid} stood at ' + (' < '.join(frames[:8]) or 'no answer')


def _child(fn, send, parent: int, trace):
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)        # PR_SET_PDEATHSIG: a killed caller leaves no orphan
    if os.getppid() != parent:
        os._exit(1)
    listen(trace)
    try:
        send.send_bytes(pickle.dumps((True, fn())))
    except BaseException as error:  # noqa: BLE001 - every failure crosses to the caller, by its own type
        text = traceback.format_exc()
        try:
            answer = pickle.dumps((False, (error, text)))
            pickle.loads(answer)
        except Exception:  # noqa: BLE001 - an error that cannot cross is named instead
            answer = pickle.dumps((False, (RuntimeError(f'{type(error).__name__}: {error}'), text)))
        send.send_bytes(answer)


class Branch:
    def __init__(self, fn, name: str, gb: float, limit_s: float | None = None):
        global _free_before
        self.name, self._fn, self._process, self._limit_s = name, fn, None, limit_s
        room = room_gb()
        if gb > room:
            print(f'side_by_side: {name} runs in this process (needs {gb:.1f} GB, {max(room, 0):.1f} free)',
                  file=sys.stderr)
            return
        context = multiprocessing.get_context('fork')
        self._trace = tempfile.TemporaryFile('w+')
        self._receive, send = context.Pipe(duplex=False)
        sys.stdout.flush()
        sys.stderr.flush()
        self._process = context.Process(target=_child, args=(fn, send, os.getpid(), self._trace), name=name)
        if not _claimed:
            _free_before = free_gb()
        self._process.start()
        send.close()                                  # so that a dead branch reads as end of file
        _claimed[self._process.pid] = gb
        print(f'side_by_side: {name} runs beside (needs {gb:.1f} GB, {room:.1f} free)', file=sys.stderr)

    def result(self):
        if self._process is None:
            return self._fn()
        limit_s = LIMIT_S if self._limit_s is None else self._limit_s
        try:
            if not self._receive.poll(limit_s):
                where = stood(self._process.pid, self._trace)
                self._process.kill()
                self._process.join()
                print(f'side_by_side: {self.name} gave no answer in {limit_s:g} s: its process was killed and it runs '
                      f'in this one (a fork can deadlock on a library thread\'s lock). {where}', file=sys.stderr, flush=True)
                return self._fn()
            ok, value = pickle.loads(self._receive.recv_bytes())
        except EOFError:
            self._process.join()
            raise RuntimeError(f'{self.name}: its process died (exit code {self._process.exitcode}; -9 is often out of '
                               f'memory: set {LIMIT_ENV}=0 to run in one process)') from None
        finally:
            _claimed.pop(self._process.pid, None)
        self._process.join()
        if ok:
            return value
        error, text = value
        raise error from RuntimeError(f'in {self.name}:\n{text}')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self._process is not None:
            if self._process.is_alive():
                self._process.kill()
            self._process.join()
            _claimed.pop(self._process.pid, None)


def start(fn, name: str, gb: float, limit_s: float | None = None) -> Branch:
    """limit_s: the longest wait for its answer, for a branch that takes longer than a part of a sign-off (LIMIT_S)."""
    return Branch(fn, name, gb, limit_s)
