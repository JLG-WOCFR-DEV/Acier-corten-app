"""Roadmap C4: how many mechanical runs the reinforcement search may hold at once.

The number of simultaneous runs only changes the waiting time, never the result: batches keep
their order, and a run stopped for lack of memory or time while others were running is repeated
alone before its candidate is judged."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
import ctypes
import os
import re
import signal
import subprocess
import sys
import threading
import time

from .model import InputError

# One run is a solver container, the Gmsh process before it and the extraction of its fields.
CHILD_MB = 512
# Candidates carry a few more triangles than the panel measured by the mesh plan.
TRIANGLE_MARGIN = 1.25
# Left to the application, the browser engine and the desktop.
RESERVE_MB = 1024


class RunResourceError(InputError):
    """A run stopped by the machine (memory or time), not refused for its geometry."""

    def __init__(self, message, resource):
        super().__init__(message)
        self.resource = resource


def _host_available_mb(meminfo=Path("/proc/meminfo")):
    try:
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def _engine_total_mb():
    """Memory of the Docker engine: that of its virtual machine on macOS and Windows."""
    try:
        done = subprocess.run(
            ["docker", "info", "--format", "{{.MemTotal}}"], capture_output=True, text=True, timeout=15
        )
        return int(done.stdout.strip()) / 1024**2 if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def available_memory_mb():
    """Memory the runs may use now, or None when it cannot be read."""
    known = [value for value in (_host_available_mb(), _engine_total_mb()) if value]
    return min(known) if known else None


def run_memory_mb(triangles, limit_mb, mb_per_thousand):
    """Planned peak of one run, child processes included. The container never exceeds ``limit_mb``."""
    solver = limit_mb if triangles is None else min(limit_mb, TRIANGLE_MARGIN * triangles * mb_per_thousand / 1000)
    return solver + CHILD_MB


def _go(mb):
    return f"{mb / 1024:.1f}".replace(".", ",")


class Capacity:
    """Reads the free memory before each batch and answers how many runs fit in it."""

    def __init__(self, run_mb, cpus_per_run, *, available=available_memory_mb, cpus=None):
        self._run_mb, self._available = run_mb, available
        self._cpu_slots = max(1, int((cpus or os.cpu_count() or 1) // max(cpus_per_run, 0.1)))
        self.batches = []

    def __call__(self, mesh_mm, wanted):
        need, free = self._run_mb(mesh_mm), self._available()
        if free is None:
            slots, reason = 1, "unknown_memory"
        else:
            fits = int((free - RESERVE_MB) // need)
            if fits < 1:
                raise InputError(
                    f"Mémoire libre insuffisante pour ce calcul : il demande environ {_go(need + RESERVE_MB)} Go, "
                    f"{_go(max(free, 0))} Go sont libres. L’original est conservé. Fermez des applications ou "
                    "choisissez une maille plus large.",
                    code="search_memory",
                )
            slots = min(wanted, fits, self._cpu_slots)
            reason = None if slots == wanted else "memory" if fits <= self._cpu_slots else "processors"
        slots = min(slots, wanted)
        self.batches.append(
            {
                "mesh_mm": float(mesh_mm),
                "wanted": wanted,
                "slots": slots,
                "reduced_by": reason if slots < wanted else None,
                "run_mb": round(need),
                "available_mb": None if free is None else round(free),
            }
        )
        return slots


REDUCED = {
    "memory": "mémoire libre",
    "processors": "nombre de processeurs",
    "unknown_memory": "mémoire libre inconnue",
}


# The two processes of a run, as started by ``mechanical.make_mesh`` and ``solver_runner.execute``.
_MESH_COMMAND = "-m oxypanel.mesh_worker "
_CONTAINER = re.compile(r"^docker run --rm .*--name (acier-corten-[0-9a-f]{32}) ")
# Past this delay a solver client whose container cannot be removed is stopped directly.
CLIENT_GRACE_S = 15


def _child_commands():
    """{pid: command line} of the processes started by this one, empty when ``pgrep`` or ``ps`` is missing."""
    try:
        pids = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True, timeout=5)
        found = {}
        for pid in pids.stdout.split():
            line = subprocess.run(["ps", "-ww", "-o", "command=", "-p", pid], capture_output=True, text=True, timeout=5)
            found[int(pid)] = line.stdout.strip() + " "
        return found
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def _stop_runs(force=False):
    """Stop the meshing and solving started by this process, and only those.

    A solver is stopped by removing its container: its client then ends by itself. Killing the client
    while it creates the container left that container behind, never started and never removed."""
    names, pids = [], []
    for pid, command in _child_commands().items():
        container = _CONTAINER.match(command)
        if container:
            names.append(container[1])
        if _MESH_COMMAND in command or (container and force):
            pids.append(pid)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    if names:
        try:
            # A container not created yet is not found: the caller asks again.
            subprocess.run(["docker", "rm", "-f", *names], capture_output=True, timeout=CLIENT_GRACE_S)
        except (OSError, subprocess.SubprocessError):
            pass


class _Preparations:
    """Lets the runs being prepared or read in Python be stopped too, not only their processes.

    Writing the decks of a fine mesh takes about ten seconds without any process to stop. The thread
    then receives the same KeyboardInterrupt as the main one, and cleans up in the same way."""

    REPEAT_S = 1.0

    def __init__(self, function):
        self._function, self._lock, self._running = function, threading.Lock(), {}

    def __call__(self, job):
        ident = threading.get_ident()
        with self._lock:
            self._running[ident] = 0.0
        try:
            return self._function(job)
        finally:
            # Under the lock, so that nothing is sent to a thread that has left the run.
            with self._lock:
                del self._running[ident]

    def active(self):
        with self._lock:
            return bool(self._running)

    def interrupt(self):
        with self._lock:
            now, frames = time.monotonic(), sys._current_frames()
            for ident, asked in self._running.items():
                # A thread holding a process is left to it: see ``_stop_runs``.
                if now - asked > self.REPEAT_S and not _holds_process(frames.get(ident)):
                    self._running[ident] = now
                    ctypes.pythonapi.PyThreadState_SetAsyncExc(
                        ctypes.c_ulong(ident), ctypes.py_object(KeyboardInterrupt)
                    )


def _holds_process(frame):
    while frame is not None:
        if frame.f_code.co_filename == subprocess.__file__:
            return True
        frame = frame.f_back
    return False


def _ordered(function, jobs, slots):
    """Results in the order of ``jobs``. When cancelled, queued runs are dropped and running ones stopped."""
    pool = ThreadPoolExecutor(max_workers=max(1, slots))
    futures, running = [], _Preparations(function)
    try:
        # Inside the guard: a run may already have started when the last one is queued.
        for job in jobs:
            futures.append(pool.submit(running, job))
        # Awake twice a second: a signal that comes just before a wait without limit is only read once a run has ended.
        results = []
        for future in futures:
            while not future.done():
                wait([future], timeout=0.5)
            results.append(future.result())
        return results
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        # Repeated: a run may be between its mesh and its solver when the first signal is sent.
        asked = time.monotonic()
        # A run whose submission was interrupted has no future here: it is known by its thread only.
        while running.active() or not all(future.done() for future in futures):
            running.interrupt()
            _stop_runs(force=time.monotonic() - asked > CLIENT_GRACE_S)
            time.sleep(0.1)
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


class Runner:
    """Solves batches of geometries in order, within the capacity of the machine."""

    def __init__(self, solve, parallel=3, capacity=None, progress=lambda message: None):
        self._solve, self._parallel, self._progress = solve, max(1, parallel), progress
        self._capacity = capacity or (lambda mesh_mm, wanted: wanted)
        self._announced = set()
        self.repeated = []
        self.wall, self.runs, self.count = Counter(), Counter(), 0

    @contextmanager
    def phase(self, name):
        started = time.perf_counter()
        try:
            yield
        finally:
            self.wall[name] += time.perf_counter() - started

    def _one(self, job, mesh_mm):
        geometry, label = job
        try:
            result = self._solve(geometry, mesh_mm, label)
        except (InputError, OSError, ValueError, TimeoutError) as exc:
            return None, exc
        return result, None

    def batch(self, jobs, mesh_mm, phase):
        """``jobs`` are (geometry, label). Returns (result, error) pairs in the order of ``jobs``."""
        wanted = min(self._parallel, len(jobs))
        slots = self._capacity(mesh_mm, wanted)
        if slots < wanted and (mesh_mm, slots) not in self._announced:
            self._announced.add((mesh_mm, slots))
            why = REDUCED.get(self._capacity.batches[-1]["reduced_by"], "") if hasattr(self._capacity, "batches") else ""
            self._progress(f"Calculs simultanés limités à {slots} au lieu de {wanted}" + (f" ({why})" if why else ""))
        with self.phase(phase):
            outcomes = _ordered(lambda job: self._one(job, mesh_mm), jobs, slots)
            for index, (_result, error) in enumerate(outcomes):
                if slots > 1 and isinstance(error, RunResourceError):
                    label = jobs[index][1]
                    self._progress(f"Calcul {label} interrompu par manque de ressources : repris seul")
                    self.repeated.append({"label": label, "resource": error.resource})
                    outcomes[index] = self._one(jobs[index], mesh_mm)
        for result, _error in outcomes:
            self.count += result is not None
            for name, seconds in ((result or {}).get("timings") or {}).items():
                self.runs[name] += seconds
        return outcomes

    def one(self, geometry, mesh_mm, label, phase):
        ((result, error),) = self.batch([(geometry, label)], mesh_mm, phase)
        if error is not None:
            raise error
        return result

    def report(self):
        """``wall_seconds`` add up to the wait; ``run_seconds`` are summed over simultaneous runs."""
        batches = getattr(self._capacity, "batches", [])
        reduced = [item for item in batches if item["reduced_by"]]
        return {
            "timings": {
                "wall_seconds": {name: round(value, 3) for name, value in self.wall.items()},
                "run_seconds": {name: round(value, 3) for name, value in self.runs.items()},
                "runs": self.count,
            },
            "capacity": {
                "requested": self._parallel,
                "reserve_mb": RESERVE_MB,
                "batches": batches,
                "reduced": bool(reduced),
                "repeated_alone": self.repeated,
            },
        }
