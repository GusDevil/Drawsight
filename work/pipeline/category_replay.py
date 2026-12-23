"""Load paired category replays and exclude infeasible simulated cutoffs."""

import json
import math
import os
import signal
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class ReplayCancelled(Exception):
    pass


class ReplayProcesses:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = set()
        self.cancelled = False

    def run(self, cmd, *, cwd, capture_output, text, timeout):
        with self.lock:
            if self.cancelled:
                raise ReplayCancelled("Category replay cancelled after interruption or timeout")
            process = subprocess.Popen(
                cmd, cwd=cwd, stdout=subprocess.PIPE if capture_output else None,
                stderr=subprocess.PIPE if capture_output else None,
                text=text, start_new_session=True,
            )
            self.active.add(process)
        try:
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                self.cancel()
                process.communicate()
                raise
            return subprocess.CompletedProcess(cmd, process.returncode, stdout, stderr)
        finally:
            with self.lock:
                self.active.discard(process)

    @staticmethod
    def _stop(processes):
        try:
            for process in processes:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            deadline = time.monotonic() + 5
            for process in processes:
                try:
                    process.wait(timeout=max(0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    pass
        finally:
            for process in processes:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def cancel(self):
        with self.lock:
            self.cancelled = True
            processes = list(self.active)
        self._stop(processes)


def validate_replay_seeds(seeds):
    if (not isinstance(seeds, list) or not seeds
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or len(set(seeds)) != len(seeds)):
        raise ValueError("Simulation seeds must be a nonempty list of unique non-negative integers")


def run_replays(seeds, run_one, *, cancel=None, handle_termination=False, workers=2):
    validate_replay_seeds(seeds)
    return run_jobs(seeds, run_one, cancel=cancel, handle_termination=handle_termination, workers=workers)


def run_jobs(jobs, run_one, *, cancel=None, handle_termination=False, workers=2):
    """run_one(job) for every job, `workers` at a time; results in job order. On interruption cancel() stops the rest."""
    def terminate(signum, _frame):
        mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, mask)
        if signum == signal.SIGINT:
            raise KeyboardInterrupt
        raise SystemExit(128 + signum)
    previous_int = signal.signal(signal.SIGINT, terminate) if handle_termination else None
    previous_term = signal.signal(signal.SIGTERM, terminate) if handle_termination else None
    try:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            try:
                return list(executor.map(run_one, jobs))
            except BaseException:
                if cancel is not None:
                    if handle_termination:
                        cleanup_int = signal.signal(signal.SIGINT, signal.SIG_IGN)
                        cleanup_term = signal.signal(signal.SIGTERM, signal.SIG_IGN)
                        try:
                            cancel()
                        finally:
                            signal.signal(signal.SIGINT, cleanup_int)
                            signal.signal(signal.SIGTERM, cleanup_term)
                    else:
                        cancel()
                raise
    finally:
        if handle_termination:
            signal.signal(signal.SIGINT, previous_int)
            signal.signal(signal.SIGTERM, previous_term)


def load_replays(directory, seeds, prefix="catbt_"):
    predictions, infeasible = {}, set()
    identities = None
    for seed in seeds:
        path = Path(directory) / f"{prefix}s{seed}.json"
        with path.open(encoding="utf-8") as file:
            rows = json.load(file)
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"Empty or invalid category replay: {path}")
        current = {}
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid category replay row: {path}")
            number, size, eligible, pred = (row.get(key) for key in ("round", "size", "n_eligible", "pred"))
            if (type(number) is not int or number <= 0 or number in current or
                    type(size) is not int or size <= 0 or
                    type(eligible) is not int or eligible < 0 or
                    isinstance(pred, bool) or not isinstance(pred, (int, float)) or not math.isfinite(pred) or
                    not isinstance(row.get("date"), str) or not isinstance(row.get("kind"), str) or
                    type(row.get("actual")) is not int):
                raise ValueError(f"Incomplete or invalid category replay row: {path}")
            current[number] = (row["date"], row["kind"], size, row["actual"])
            predictions.setdefault(number, []).append(pred)
            if size > eligible:
                infeasible.add(number)
        if identities is not None and current != identities:
            raise ValueError(f"Category replay outcomes differ for seed {seed}")
        identities = current
    return {number: values for number, values in predictions.items() if number not in infeasible}, infeasible


def load_challengers(directory, config):
    """Registered challenger replays (catbt_<name>_s<seed>.json): {name: {round: mean call + 1}} for rounds after registration only,
    so a challenger is never scored on the rounds used to choose it. +1 matches the standing simulation's bias correction."""
    out = {}
    for name in (config or {}).get("challengers", {}):
        paths = [Path(directory) / f"catbt_{name}_s{seed}.json" for seed in config["seeds"]]
        if not all(p.exists() for p in paths):
            continue
        calls = {}
        for p in paths:
            for row in json.loads(p.read_text(encoding="utf-8")):
                if row["date"] > config["registered"]:
                    calls.setdefault(row["round"], []).append(row["pred"])
        out[name] = {r: sum(v) / len(v) + 1 for r, v in calls.items() if len(v) == len(paths)}
    return out
