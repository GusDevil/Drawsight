import contextlib
import datetime
import glob
import io
import json
import math
import os
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types
import unittest
import hashlib
from pathlib import Path
from unittest import mock

import pandas as pd

from work.pipeline.simulation_capacity import SIZES
from work.pipeline.category_replay import ReplayCancelled, ReplayProcesses, run_jobs, run_replays
from work.pipeline.adaptive_simulation import (
    INPUTS, input_identity, simulation_output_hashes,
)


ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work"


class ParallelReplayTests(unittest.TestCase):
    def test_runs_two_replays_concurrently_and_preserves_seed_order(self):
        barrier = threading.Barrier(2, timeout=5)
        third_started = threading.Event()
        lock = threading.Lock()
        active = 0
        peak = 0

        def replay(seed):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            try:
                if seed in (7, 11):
                    barrier.wait()
                    third_started.wait(timeout=0.25)
                else:
                    third_started.set()
                return seed != 11
            finally:
                with lock:
                    active -= 1

        self.assertEqual(run_replays([7, 11, 13], replay), [True, False, True])
        self.assertEqual(peak, 2)

    def test_job_runner_uses_every_worker_and_keeps_job_order(self):
        barrier = threading.Barrier(4, timeout=5)      # times out unless all four jobs run at once
        jobs = [("a", 7), ("a", 11), ("b", 7), ("b", 11)]
        def job(item):
            barrier.wait()
            return item
        self.assertEqual(run_jobs(jobs, job, workers=4), jobs)

    def test_invalid_or_duplicate_seeds_never_start_workers(self):
        worker = mock.Mock()
        for seeds in ([], [7, 7], [7, -1], [True], [7, "11"], None):
            with self.subTest(seeds=seeds), self.assertRaises(ValueError):
                run_replays(seeds, worker)
        worker.assert_not_called()

    def assert_interruption_stops_replays(self, sent_signal, expected_code):
        program = textwrap.dedent("""
            import sys
            from pathlib import Path
            from work.pipeline.category_replay import ReplayProcesses, run_replays
            directory = Path(sys.argv[1])
            processes = ReplayProcesses()
            child = (
                "import os, pathlib, signal, sys, time; "
                "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
            )
            def replay(seed):
                return processes.run(
                    [sys.executable, "-c", child, str(directory / str(seed))],
                    cwd=str(directory), capture_output=True, text=True, timeout=60,
                )
            try:
                run_replays([7, 11, 13], replay, cancel=processes.cancel, handle_termination=True)
            except KeyboardInterrupt:
                pass
        """)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            process = subprocess.Popen([sys.executable, "-c", program, directory], cwd=ROOT)
            pids = []
            try:
                def ready(seed):
                    pid_file = path / str(seed)
                    return pid_file.exists() and pid_file.read_text().isdigit()

                deadline = time.monotonic() + 15
                while time.monotonic() < deadline and not all(ready(s) for s in (7, 11)):
                    if process.poll() is not None:
                        self.fail("Replay controller exited before workers started")
                    time.sleep(0.05)
                self.assertTrue(all(ready(s) for s in (7, 11)))
                pids = [int((path / str(s)).read_text()) for s in (7, 11)]
                os.kill(process.pid, sent_signal)
                time.sleep(0.3)
                os.kill(process.pid, signal.SIGINT)
                os.kill(process.pid, signal.SIGTERM)
                self.assertEqual(process.wait(timeout=12), expected_code)
                self.assertFalse((path / "13").exists())
                for pid in pids:
                    with self.assertRaises(ProcessLookupError):
                        os.kill(pid, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                for seed in (7, 11, 13):
                    pid_file = path / str(seed)
                    if not pid_file.exists():
                        continue
                    value = pid_file.read_text()
                    if not value.isdigit():
                        continue
                    try:
                        os.killpg(int(value), signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_interrupt_stops_replays_and_does_not_start_queued_seed(self):
        self.assert_interruption_stops_replays(signal.SIGINT, 0)

    def test_termination_stops_replays_and_does_not_start_queued_seed(self):
        self.assert_interruption_stops_replays(signal.SIGTERM, 128 + signal.SIGTERM)

    def test_timeout_stops_unresponsive_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "pid"
            child = (
                "import os, pathlib, signal, sys, time; "
                "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
            )
            processes = ReplayProcesses()
            with self.assertRaises(subprocess.TimeoutExpired):
                processes.run([sys.executable, "-c", child, str(pid_file)],
                              cwd=directory, capture_output=True, text=True, timeout=1)
            self.assertTrue(pid_file.exists())
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pid_file.read_text()), 0)
            self.assertFalse(processes.active)

    def test_timeout_cancels_other_replays_and_queued_seeds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            child = (
                "import os, pathlib, signal, sys, time; "
                "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
            )
            processes = ReplayProcesses()

            def replay(seed):
                try:
                    result = processes.run(
                        [sys.executable, "-c", child, str(path / str(seed))],
                        cwd=directory, capture_output=True, text=True,
                        timeout=3 if seed == 7 else 60,
                    )
                    return result.returncode == 0
                except (ReplayCancelled, subprocess.TimeoutExpired):
                    return False

            self.assertEqual(run_replays([7, 11, 13], replay, cancel=processes.cancel),
                             [False, False, False])
            self.assertTrue((path / "7").exists())
            self.assertTrue((path / "11").exists())
            self.assertFalse((path / "13").exists())
            self.assertFalse(processes.active)

    @unittest.skipUnless(sys.platform.startswith("linux"), "uses Linux process state")
    def test_timeout_stops_descendant_after_leader_exits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            descendant = (
                "import os,pathlib,signal,sys,time; "
                "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
            )
            parent = (
                "import pathlib,subprocess,sys,time; "
                "p=pathlib.Path(sys.argv[1]); "
                "subprocess.Popen([sys.executable,'-c',sys.argv[2],str(p)]); "
                "time.sleep(60)"
            )
            processes = ReplayProcesses()
            pid_file = path / "descendant"
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    processes.run([sys.executable, "-c", parent, str(pid_file), descendant],
                                  cwd=directory, capture_output=True, text=True, timeout=1)
                self.assertTrue(pid_file.exists())
                pid = int(pid_file.read_text())
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    stat = Path(f"/proc/{pid}/stat")
                    try:
                        status = stat.read_text().split()[2]
                    except (FileNotFoundError, ProcessLookupError):   # gone between the lookup and the read: stopped
                        break
                    if status == "Z":
                        break
                    time.sleep(0.05)
                else:
                    self.fail("Descendant remained running after group timeout")
            finally:
                if pid_file.exists() and pid_file.read_text().isdigit():
                    try:
                        os.kill(int(pid_file.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    @unittest.skipUnless(sys.platform.startswith("linux"), "uses Linux process state")
    def test_interruption_stops_descendant_after_leader_exits(self):
        program = textwrap.dedent("""
            import sys
            from pathlib import Path
            from work.pipeline.category_replay import ReplayProcesses, run_replays
            directory = Path(sys.argv[1])
            descendant = ("import os,pathlib,signal,sys,time; "
                "signal.signal(signal.SIGTERM,signal.SIG_IGN); "
                "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)")
            leader = ("import subprocess,sys,time; "
                "subprocess.Popen([sys.executable,'-c',sys.argv[2],sys.argv[1]]); time.sleep(60)")
            processes = ReplayProcesses()
            def replay(seed):
                return processes.run([sys.executable, "-c", leader, str(directory / "pid"), descendant],
                                     cwd=str(directory), capture_output=True, text=True, timeout=60)
            try:
                run_replays([7], replay, cancel=processes.cancel, handle_termination=True)
            except KeyboardInterrupt:
                pass
        """)
        with tempfile.TemporaryDirectory() as directory:
            pid_file = Path(directory) / "pid"
            process = subprocess.Popen([sys.executable, "-c", program, directory], cwd=ROOT)
            try:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if pid_file.exists() and pid_file.read_text().isdigit():
                        break
                    if process.poll() is not None:
                        self.fail("Replay controller exited before descendant started")
                    time.sleep(0.05)
                self.assertTrue(pid_file.exists() and pid_file.read_text().isdigit())
                pid = int(pid_file.read_text())
                os.kill(process.pid, signal.SIGINT)
                self.assertEqual(process.wait(timeout=12), 0)
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    try:
                        status = Path(f"/proc/{pid}/stat").read_text().split()[2]
                    except FileNotFoundError:
                        break
                    if status == "Z":
                        break
                    time.sleep(0.05)
                else:
                    self.fail("Descendant remained running after interruption")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if pid_file.exists() and pid_file.read_text().isdigit():
                    try:
                        os.kill(int(pid_file.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass


class CombineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        for directory in ("sandbox/data", "ee_model/live", "ee_model/data", "pipeline"):
            (self.work / directory).mkdir(parents=True)
        standing = json.loads((WORK / "sandbox/data/standing.json").read_text())
        standing["w_hist"] = 1.0
        (self.work / "sandbox/data/standing.json").write_text(json.dumps(standing))
        for key in ("A", "B", "worst", "best"):
            paths = glob.glob(str(WORK / "sandbox/data" / (standing[key] + "_*.json")))
            self.assertTrue(paths, f"no current simulation files for {key}: {standing[key]}")
            for path in paths:
                result = json.loads(Path(path).read_text())
                for scenario in result.get("by_date", {}).values():
                    scenario["n_eligible"] = 10000
                (self.work / "sandbox/data" / Path(path).name).write_text(json.dumps(result))
        for name in ("hc_latest.json", "weekcall_latest.json"):
            shutil.copy(WORK / "ee_model/live" / name, self.work / "ee_model/live")
        shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", self.work / "ee_model/data")
        shutil.copy(WORK / "pipeline/machine_state.json", self.work / "pipeline")
        shutil.copy(WORK / "pipeline/simulation_capacity.py", self.work / "pipeline")
        shutil.copy(WORK / "pipeline/category_tests.json", self.work / "pipeline")

    def combine(self):
        return subprocess.run(
            [sys.executable, str(WORK / "sandbox/src/combine_auto.py")],
            env={**os.environ, "EE_WORK": str(self.work)},
            capture_output=True, text=True,
        )

    def test_combination_publishes_a_cutoff_distribution_for_every_score(self):
        result = self.combine()
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads((self.work / "sandbox/data/scenarios_final_current.json").read_text())
        for d, f in out["final"].items():
            for key in ("pmf", "pmf_sim", "pmf_main", "pmf_corner_worst", "pmf_corner_best"):
                self.assertAlmostEqual(sum(f[key].values()), 1.0, delta=0.01, msg=f"{d} {key}")
            self.assertNotIn("p491", f)                              # no single candidate's score (Dec 23)
            below = sum(p for c, p in f["pmf"].items() if int(c) < f["cut3500"])
            self.assertTrue(0.15 < below < 0.85, (d, below))          # the 3,500 headline sits inside its own distribution
            # every size IRCC may use is a true average of both models (Dec 23 audit: 500-2,000 were the equation alone, so the
            # cutoff rose from 2,000 to 2,500), and it falls as the round grows
            sizes = sorted(int(z) for z in json.loads((self.work / "ee_model/live/hc_latest.json").read_text())["size_probs"])
            self.assertEqual(sorted(int(z) for z in f["by_size"]), sizes)
            wm = out["weight_main"]
            for z in map(str, sizes):
                sim = (out["A_F"][d]["cut"][z] + out["B_F"][d]["cut"][z]) / 2
                self.assertAlmostEqual(f["by_size"][z], (1 - wm) * sim + wm * out["main"][d]["cut"][z], delta=0.06, msg=(d, z))
            cuts = [f["by_size"][str(z)] for z in sizes]
            self.assertEqual(cuts, sorted(cuts, reverse=True), d)

    def test_combination_uses_every_configured_seed_and_requires_complete_results(self):
        baseline = self.combine()
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        output = self.work / "sandbox/data/scenarios_final_current.json"
        original = json.loads(output.read_text())
        standing_path = self.work / "sandbox/data/standing.json"
        standing = json.loads(standing_path.read_text())
        for key in ("A", "B", "worst", "best"):
            for path in (self.work / "sandbox/data").glob(f"{standing[key]}_s7_p*.json"):
                result = json.loads(path.read_text())
                if key == "A":
                    for date in result["by_date"].values():
                        date["3500"]["cutoff"] += 9
                path.with_name(path.name.replace("_s7_", "_s13_")).write_text(json.dumps(result))
        standing["seeds"] = [7, 11, 13]
        standing_path.write_text(json.dumps(standing))
        expanded = self.combine()
        self.assertEqual(expanded.returncode, 0, expanded.stderr)
        new = json.loads(output.read_text())
        day = new["dates"][0]
        self.assertGreater(new["A_F"][day]["cut"]["3500"], original["A_F"][day]["cut"]["3500"])
        missing = next((self.work / "sandbox/data").glob(f"{standing['A']}_s13_p*.json"))
        missing.unlink()
        failed = self.combine()
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(json.loads(output.read_text()), new)

    def test_combination_rejects_missing_or_insufficient_eligibility(self):
        baseline = self.combine()
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        output = self.work / "sandbox/data/scenarios_final_current.json"
        original = output.read_text()
        standing = json.loads((self.work / "sandbox/data/standing.json").read_text())
        path = next((self.work / "sandbox/data").glob(f"{standing['A']}_s7_p0_cec.json"))
        result = json.loads(path.read_text())
        scenario = next(iter(result["by_date"].values()))
        scenario.pop("n_eligible")
        path.write_text(json.dumps(result))
        failed = self.combine()
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("eligible count", failed.stderr)
        self.assertEqual(output.read_text(), original)
        scenario["n_eligible"] = 4999
        path.write_text(json.dumps(result))
        failed = self.combine()
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("exceeds", failed.stderr)
        self.assertEqual(output.read_text(), original)

    def test_expired_sandbox_date_is_removed_without_losing_future_dates(self):
        path = self.work / "ee_model/live/hc_latest.json"
        model = json.loads(path.read_text())
        model["as_of"] = "2026-12-12"
        path.write_text(json.dumps(model))
        standing = json.loads((self.work / "sandbox/data/standing.json").read_text())
        simulation_paths = glob.glob(str(self.work / "sandbox/data" / f"{standing['A']}_*.json"))
        self.assertTrue(simulation_paths, f"no simulation files for {standing['A']}")
        for simulation_path in simulation_paths:
            simulation = json.loads(Path(simulation_path).read_text())
            first_date = min(simulation["by_date"])
            simulation["by_date"]["2026-12-10"] = simulation["by_date"][first_date]
            Path(simulation_path).write_text(json.dumps(simulation))
        expected_dates = sorted(
            date for date in json.loads(Path(simulation_paths[0]).read_text())["by_date"]
            if pd.Timestamp(date) >= pd.Timestamp(model["as_of"])
        )
        result = self.combine()
        self.assertEqual(result.returncode, 0, result.stderr)
        combined = json.loads((self.work / "sandbox/data/scenarios_final_current.json").read_text())
        self.assertEqual(combined["dates"], expected_dates)
        self.assertNotIn("2026-12-10", combined["dates"])

    def test_missing_future_model_date_fails_without_overwriting_previous_output(self):
        path = self.work / "ee_model/live/hc_latest.json"
        model = json.loads(path.read_text())
        model["as_of"] = "2026-12-12"
        model["by_week"] = {"2028-01-01": next(iter(model["by_week"].values()))}
        path.write_text(json.dumps(model))
        output = self.work / "sandbox/data/scenarios_final_current.json"
        output.write_text('{"previous": true}')
        result = self.combine()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No healthcare model date within 4 days", result.stderr)
        self.assertEqual(json.loads(output.read_text()), {"previous": True})

    def test_healthcare_model_keeps_current_draw_week_on_friday(self):
        result = subprocess.run(
            [sys.executable, str(WORK / "ee_model/live/hc_model.py"), "2026-12-11", "--nolog"],
            env={**os.environ, "EE_BASE": str(WORK)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        model = json.loads(result.stdout[result.stdout.index("{"):])
        self.assertIn("2026-12-10", model["by_week"])
        self.assertIn("2026-12-24", model["by_week"])
        (self.work / "ee_model/live/hc_latest.json").write_text(json.dumps(model))
        combined = self.combine()
        self.assertEqual(combined.returncode, 0, combined.stderr)
        output = json.loads((self.work / "sandbox/data/scenarios_final_current.json").read_text())
        target_date = output["dates"][0]
        expected_date = min(
            model["by_week"],
            key=lambda date: abs((pd.Timestamp(date) - pd.Timestamp(target_date)).days),
        )
        self.assertEqual(output["main"][target_date]["main_date"], expected_date)

    def test_healthcare_model_does_not_include_an_ended_week_on_saturday(self):
        result = subprocess.run(
            [sys.executable, str(WORK / "ee_model/live/hc_model.py"), "2026-12-12", "--nolog"],
            env={**os.environ, "EE_BASE": str(WORK)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        model = json.loads(result.stdout[result.stdout.index("{"):])
        self.assertNotIn("2026-12-10", model["by_week"])
        self.assertIn("2026-12-24", model["by_week"])


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name) / "work"
        shutil.copytree(WORK / "pipeline", self.work / "pipeline")
        (self.work / "ee_model/data").mkdir(parents=True)
        (self.work / "ee_model/live").mkdir()
        (self.work / "sandbox/data").mkdir(parents=True)
        (self.work / "sandbox/src").mkdir()
        (self.work / "hist").mkdir()
        shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", self.work / "ee_model/data")
        shutil.copy(WORK / "hist/ee_rounds_all.csv", self.work / "hist")
        shutil.copy(WORK / "ee_model/live/config.json", self.work / "ee_model/live")
        for name in ("hc_latest.json", "weekcall_latest.json"):
            shutil.copy(WORK / "ee_model/live" / name, self.work / "ee_model/live")
        today = pd.Timestamp.now(tz="America/Toronto").date().isoformat()
        standing = json.loads((WORK / "sandbox/data/standing.json").read_text())
        (self.work / "sandbox/data/standing.json").write_text(json.dumps({
            "A": "test", "B": "test", "best": "test", "worst": "test",
            "schedule_as_of": today,
            "pool_observation_sha256": standing.get("pool_observation_sha256"),
        }))
        scenario = {"n_eligible": 10000, **{str(size): {} for size in SIZES}}
        for seed in (7, 11):
            (self.work / "sandbox/data" / f"catbt_s{seed}.json").write_text(json.dumps([
                {"round": 1, "date": "2026-01-01", "kind": "CEC", "size": 100,
                 "actual": 500, "pred": 500, "n_eligible": 100}
            ]))
            for pile in ("0", "0.17"):
                for name in ("cec", "nocec"):
                    (self.work / "sandbox/data" / f"test_s{seed}_p{pile}_{name}.json").write_text(
                        json.dumps({"by_date": {"2099-01-01": scenario}}))
        for name in ("config_AF9.json", "config_BF9.json", "config_corner_worst9.json", "config_corner_best9.json"):
            (self.work / "sandbox/data" / name).write_text("{}")
        for relative in INPUTS:
            target = self.work / relative
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            source = WORK / relative
            if relative.startswith("sandbox/data/config_"):
                shutil.copy2(source, target)
            else:
                target.symlink_to(source)
        settings = json.loads((self.work / "pipeline/simulation_settings.json").read_text())
        settings_sha256 = hashlib.sha256(
            json.dumps(settings, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        today = pd.Timestamp.now(tz="America/Toronto").date().isoformat()
        identity = input_identity(self.work, settings, None, today)
        precision_report = self.work / "pipeline/simulation_precision_latest.json"
        prefixes = {kind: "test" for kind in ("A", "B", "worst", "best")}
        report = {
            "input_identity": identity, "prefixes": prefixes, "seeds": [7, 11],
            "simulation_outputs_sha256": simulation_output_hashes(
                self.work / "sandbox/data", prefixes, [7, 11]),
        }
        precision_report.write_text(json.dumps(report), encoding="utf-8")
        precision_sha256 = hashlib.sha256(precision_report.read_bytes()).hexdigest()
        standing_path = self.work / "sandbox/data/standing.json"
        fixture_standing = json.loads(standing_path.read_text())
        fixture_standing.update(
            seeds=[7, 11],
            simulation_precision={
                "status": "sampled_mcse_target_met", "seeds": [7, 11],
                "settings_sha256": settings_sha256, "report_sha256": precision_sha256,
            },
        )
        standing_path.write_text(json.dumps(fixture_standing))
        latest_round = int(pd.read_csv(WORK / "ee_model/data/ircc_rounds.csv")["round"].max())
        state = {"last_round_seen": latest_round, "pending_rebuild": True, "status": "review", "review": ["old failure"]}
        (self.work / "pipeline/machine_state.json").write_text(json.dumps(state))
        for name in ("accuracy_log.csv",):
            (self.work / "ee_model/live" / name).unlink(missing_ok=True)

    def execute(self, failed=None, feed=None, real_combine=False, simulation_outputs=False, corrupt_snapshot_output=False, omit_seed=None, schedule_auto=None, force=False, fail_first_worker=False, interrupt_replay=False, no_sandbox=False, varying_seed=False):
        calls = []
        self.commands = []
        self.simulation_snapshots = []
        real_run = subprocess.run

        def fake_run(cmd, **kwargs):
            self.commands.append(cmd)
            name = Path(cmd[-1]).name if cmd[-1].endswith(".py") else ""
            if "export_site.py" in " ".join(cmd):
                name = "export_site.py"
            if "fetch_ircc.py" in " ".join(cmd):
                name = "fetch_ircc.py"
            if "ingest.py" in cmd:
                name = "ingest.py"
            if "score.py" in cmd:
                name = "score.py"
            if "src/run_fc.py" in cmd:
                name = "run_fc.py"
                self.simulation_snapshots.append(os.environ.get("DRAWSIGHT_LIVE_POOL_SNAPSHOT"))
            if "src/category_bt.py" in cmd:
                name = "category_bt.py"
            calls.append(name)
            if name == "category_bt.py" and interrupt_replay:
                raise KeyboardInterrupt()
            if real_combine and name == "combine_auto.py":
                result = real_run(
                    [sys.executable, str(WORK / "sandbox/src/combine_auto.py")],
                    env={**os.environ, "EE_WORK": str(self.work)},
                    capture_output=True, text=True,
                )
                return subprocess.CompletedProcess(cmd, result.returncode, result.stdout, result.stderr)
            code = 1 if name == failed or (name == "fetch_ircc.py" and feed == "failed") else 0
            if name == "run_fc.py" and fail_first_worker and calls.count("run_fc.py") == 1:
                code = 1
            if name == "run_fc.py" and not code and simulation_outputs:
                for seed in json.loads(cmd[6]):
                    if seed == omit_seed:
                        continue
                    for pile in json.loads(cmd[5]):
                        for scenario_name in ("cec", "nocec"):
                            path = self.work / "sandbox/data" / f"{cmd[2]}_s{seed}_p{pile}_{scenario_name}.json"
                            scenario = {
                                str(size): {"cutoff": 500 - size // 1000 + (3 * seed if varying_seed else 0)}
                                for size in SIZES
                            }
                            scenario.update(
                                n_eligible=10000,
                            )
                            output = {"by_date": {"2099-01-01": scenario}}
                            live = os.environ.get("DRAWSIGHT_LIVE_POOL_SNAPSHOT")
                            if live:
                                output["live_pool_snapshot_sha256"] = hashlib.sha256(json.dumps(
                                    json.loads(live), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                                if corrupt_snapshot_output and seed == 7 and scenario_name == "cec":
                                    output["live_pool_snapshot_sha256"] = "0" * 64
                            path.write_text(json.dumps(output))
            if name == "category_review.py" and not code:
                (self.work / "pipeline/category_review_latest.json").write_text(json.dumps({"flags": []}))
            text = "NO NEW ROUNDS" if name == "ingest.py" else "ok"
            if name == "fetch_ircc.py" and feed == "watcher":
                text = "WATCHER FALLBACK: 1 new; direct feed unavailable"
            if name == "fetch_ircc.py" and feed == "capture_failed":
                text = "FEED OK via canada.ca: 0 new\nOFFICIAL CAPTURE FAILED: ValueError: invalid evidence"
            return subprocess.CompletedProcess(cmd, code, text, "")

        real_popen = subprocess.Popen

        def fake_popen(cmd, **kwargs):
            if "src/run_fc.py" not in cmd and "src/category_bt.py" not in cmd:
                return real_popen(cmd, **kwargs)
            completed = fake_run(cmd, cwd=kwargs.get("cwd"))

            class FinishedProcess:
                pid = 0
                returncode = completed.returncode

                @staticmethod
                def communicate(timeout=None):
                    return completed.stdout, completed.stderr

            return FinishedProcess()

        forecast = types.ModuleType("forecast")
        forecast.schedule_auto = schedule_auto or (lambda _, today=None: [])
        engine = types.ModuleType("engine")
        engine.D0 = pd.Timestamp("2026-01-01")
        args = ["run_pipeline.py"]
        if force:
            args.append("--force")
        if no_sandbox:
            args.append("--no-sandbox")
        if feed is None:
            args += ["--rounds-file", str(self.work / "rounds.txt")]
        marker = self.work / "preregistered"
        marker.unlink(missing_ok=True)
        with mock.patch.dict(os.environ, {"EE_WORK": str(self.work), "SITE_DIR": str(self.work / "site"),
                                          "PREREGISTRATION_MARKER": str(marker)}), \
             mock.patch.object(sys, "argv", args), \
             mock.patch.dict(sys.modules, {"forecast": forecast, "engine": engine}), \
             mock.patch("subprocess.run", side_effect=fake_run), \
             mock.patch("subprocess.Popen", side_effect=fake_popen), \
             contextlib.redirect_stdout(io.StringIO()):
            self.exit_code = 0
            try:
                runpy.run_path(str(self.work / "pipeline/run_pipeline.py"), run_name="__main__")
            except SystemExit as exc:
                self.exit_code = exc.code
                if exc.code not in (0, 1):
                    raise
        return json.loads((self.work / "pipeline/machine_state.json").read_text()), calls

    def test_seed_configuration_triggers_rebuild_and_requires_all_results(self):
        settings = self.work / "pipeline/simulation_settings.json"
        configured = json.loads(settings.read_text())
        configured["seeds"] = [7, 11, 13, 14, 15]
        settings.write_text(json.dumps(configured))
        standing_path = self.work / "sandbox/data/standing.json"
        before = standing_path.read_text()
        state, calls = self.execute(feed="direct", simulation_outputs=True, omit_seed=13)
        self.assertIn("run_fc.py", calls)
        self.assertEqual(standing_path.read_text(), before)
        self.assertEqual(state["status"], "review")
        state, calls = self.execute(feed="direct", simulation_outputs=True)
        self.assertEqual(state["status"], "ok")
        standing = json.loads(standing_path.read_text())
        self.assertEqual(standing["seeds"], [7, 11, 13, 14, 15])
        precision = json.loads((self.work / "pipeline/simulation_precision_latest.json").read_text())
        self.assertEqual(
            precision["simulation_outputs_sha256"],
            simulation_output_hashes(
                self.work / "sandbox/data",
                {model: standing[model] for model in ("A", "B", "worst", "best")},
                standing["seeds"],
            ),
        )
        commands = [cmd for cmd in self.commands if "src/run_fc.py" in cmd]
        self.assertEqual(len(commands), 12)
        self.assertEqual({json.loads(cmd[6])[0] for cmd in commands}, {13, 14, 15})
        replays = [cmd[cmd.index("src/category_bt.py") + 1:] for cmd in self.commands if "src/category_bt.py" in cmd]
        self.assertCountEqual([r[0] for r in replays if len(r) == 1], ["7", "11", "13", "14", "15"])
        self.assertCountEqual([r[0] for r in replays if r[1:] == ["B"]], ["7", "11", "13", "14", "15"])   # setup B, for the A/B mean

    def test_fixed_batch_with_unmet_precision_is_published_with_its_noise(self):
        standing_path = self.work / "sandbox/data/standing.json"
        previous = standing_path.read_bytes()
        state, calls = self.execute(feed="direct", force=True, simulation_outputs=True, varying_seed=True)
        self.assertNotEqual(standing_path.read_bytes(), previous)
        self.assertEqual(state["status"], "ok")
        self.assertFalse(state["pending_rebuild"])
        self.assertNotIn("rejected_simulation", state)
        self.assertIn("combine_auto.py", calls)
        precision = json.loads((self.work / "pipeline/simulation_precision_latest.json").read_text())
        self.assertEqual(precision["status"], "continue_sampling")
        self.assertEqual(precision["seeds"], [7, 11, 12, 13, 14])
        self.assertFalse((self.work / "pipeline/simulation_precision_pending.json").exists())

    def test_published_noisy_batch_is_not_rerun_without_changed_inputs(self):
        self.execute(feed="direct", force=True, simulation_outputs=True, varying_seed=True)
        state, calls = self.execute(feed="direct")
        self.assertNotIn("run_fc.py", calls)
        self.assertEqual(state["status"], "ok")
        settings_path = self.work / "pipeline/simulation_settings.json"
        settings = json.loads(settings_path.read_text())
        settings["seeds"] = [7, 11, 12, 13, 15]
        settings_path.write_text(json.dumps(settings))
        state, calls = self.execute(feed="direct", simulation_outputs=True)
        self.assertIn("run_fc.py", calls)

    def test_failure_before_first_seed_removes_old_pending_report(self):
        report_path = self.work / "pipeline/simulation_precision_pending.json"
        report_path.write_text('{"outcome":"precision_not_met","prefix":"old"}')
        state, calls = self.execute(feed="direct", force=True, failed="run_fc.py")
        self.assertIn("run_fc.py", calls)
        self.assertEqual(state["status"], "review")
        self.assertFalse(report_path.exists())

    def test_pending_simulation_reuses_generated_prefix_and_complete_model(self):
        state_path = self.work / "pipeline/machine_state.json"
        state = json.loads(state_path.read_text())
        settings = json.loads((self.work / "pipeline/simulation_settings.json").read_text())
        today = pd.Timestamp.now(tz="America/Toronto").date().isoformat()
        prefix = "r46120261218232741472186"
        state["pending_simulation"] = {
            "prefix": prefix,
            "input_identity": input_identity(self.work, settings, None, today),
        }
        state_path.write_text(json.dumps(state))
        scenario = {
            str(size): {"cutoff": 500 - size // 1000}
            for size in SIZES
        }
        scenario.update(
            n_eligible=10000,
        )
        for pile in ("0", "0.17"):
            for name in ("cec", "nocec"):
                path = self.work / "sandbox/data" / f"{prefix}A_s7_p{pile}_{name}.json"
                path.write_text(json.dumps({"by_date": {"2099-01-01": scenario}}))

        state, _ = self.execute(feed="direct", simulation_outputs=True)
        commands = [cmd for cmd in self.commands if "src/run_fc.py" in cmd]
        self.assertEqual(state["status"], "ok")
        self.assertTrue(commands)
        self.assertTrue(all(cmd[2].startswith(prefix) for cmd in commands))
        self.assertFalse(any(cmd[2] == prefix + "A" and json.loads(cmd[6]) == [7]
                             for cmd in commands))
        standing = json.loads((self.work / "sandbox/data/standing.json").read_text())
        self.assertEqual(standing["A"], prefix + "A")

    def test_pending_simulation_rejects_mismatched_identity_and_invalid_prefix(self):
        state_path = self.work / "pipeline/machine_state.json"
        original_state = json.loads(state_path.read_text())
        settings = json.loads((self.work / "pipeline/simulation_settings.json").read_text())
        today = pd.Timestamp.now(tz="America/Toronto").date().isoformat()
        identity = input_identity(self.work, settings, None, today)
        prefix = "r46120261218232741472186"
        for pending in (
            {"prefix": prefix, "input_identity": {**identity, "settings_sha256": "changed"}},
            {"prefix": "../outside", "input_identity": identity},
        ):
            with self.subTest(pending=pending):
                state_path.write_text(json.dumps({**original_state, "pending_simulation": pending}))
                state, _ = self.execute(failed="run_fc.py", feed="direct")
                commands = [cmd for cmd in self.commands if "src/run_fc.py" in cmd]
                self.assertTrue(commands)
                self.assertNotEqual(commands[0][2], pending["prefix"] + "A")
                self.assertEqual(state["status"], "review")

    def test_pending_simulation_reuses_equivalent_schedules_across_dates(self):
        state_path = self.work / "pipeline/machine_state.json"
        state = json.loads(state_path.read_text())
        settings = json.loads((self.work / "pipeline/simulation_settings.json").read_text())
        today = pd.Timestamp.now(tz="America/Toronto").date()
        yesterday = (today - datetime.timedelta(days=1)).isoformat()
        prefix = "r46120261218232741472186"
        state["pending_simulation"] = {
            "prefix": prefix,
            "input_identity": input_identity(self.work, settings, None, yesterday),
        }
        state_path.write_text(json.dumps(state))
        state, _ = self.execute(feed="direct", simulation_outputs=True)
        commands = [cmd for cmd in self.commands if "src/run_fc.py" in cmd]
        self.assertTrue(commands)
        self.assertTrue(all(cmd[2].startswith(prefix) for cmd in commands))
        report = json.loads((self.work / "pipeline/simulation_precision_latest.json").read_text())
        self.assertEqual(report["equivalent_schedule_dates"], [yesterday, today.isoformat()])
        self.assertEqual(report["input_identity"]["schedule_as_of"], today.isoformat())
        self.assertEqual(state["status"], "ok")

    def test_pending_simulation_restarts_when_schedule_changes(self):
        state_path = self.work / "pipeline/machine_state.json"
        state = json.loads(state_path.read_text())
        settings = json.loads((self.work / "pipeline/simulation_settings.json").read_text())
        yesterday = (pd.Timestamp.now(tz="America/Toronto").date()
                     - datetime.timedelta(days=1)).isoformat()
        prefix = "r46120261218232741472186"
        state["pending_simulation"] = {
            "prefix": prefix,
            "input_identity": input_identity(self.work, settings, None, yesterday),
        }
        state_path.write_text(json.dumps(state))
        state, _ = self.execute(
            failed="run_fc.py", feed="direct",
            schedule_auto=lambda cec, today=None: [str(today)] if today else [],
        )
        commands = [cmd for cmd in self.commands if "src/run_fc.py" in cmd]
        self.assertTrue(commands)
        self.assertNotEqual(commands[0][2], prefix + "A")
        self.assertEqual(state["status"], "review")

    def test_changed_standing_output_invalidates_its_precision_report(self):
        standing_path = self.work / "sandbox/data/standing.json"
        before = standing_path.read_text()
        output_path = self.work / "sandbox/data/test_s7_p0_cec.json"
        output = json.loads(output_path.read_text())
        output["by_date"]["2099-01-01"]["1000"]["cutoff"] = 499
        output_path.write_text(json.dumps(output))
        state, calls = self.execute(feed="direct")
        self.assertIn("run_fc.py", calls)
        self.assertEqual(standing_path.read_text(), before)
        self.assertEqual(state["status"], "review")

    def test_new_round_runs_review_after_replays_and_method_tests(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state["last_round_seen"] = 457
        state_file.write_text(json.dumps(state))
        state, calls = self.execute(simulation_outputs=True)
        self.assertIn("category_review.py", calls)
        self.assertGreater(calls.index("category_review.py"), calls.index("category_tests.py"))

    def test_unmapped_round_remains_under_review_on_later_runs(self):
        path = self.work / "ee_model/data/ircc_rounds.csv"
        rounds = pd.read_csv(path)
        rounds.loc[rounds.index[-1], "type"] = "Other:New category"
        rounds.loc[rounds.index[-1], "name"] = "New category"
        rounds.to_csv(path, index=False)
        for _ in range(2):
            state, calls = self.execute(simulation_outputs=True)
            self.assertEqual(state["status"], "review")
            self.assertTrue(any("Unrecognized IRCC round type" in item and "New category" in item
                                for item in state["review"]))
            self.assertNotIn("prereg_models.py", calls)

    def test_failed_replay_skips_category_review(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state["last_round_seen"] = 457
        state_file.write_text(json.dumps(state))
        state, calls = self.execute("category_bt.py", simulation_outputs=True)
        self.assertNotIn("category_tests.py", calls)
        self.assertNotIn("category_review.py", calls)
        self.assertNotIn("export_site.py", calls)
        self.assertEqual(self.exit_code, 1)
        self.assertTrue(state["pending_rebuild"])
        self.assertEqual(state["status"], "review")
        state["last_round_seen"] = int(pd.read_csv(self.work / "ee_model/data/ircc_rounds.csv")["round"].max())
        state_file.write_text(json.dumps(state))
        state, calls = self.execute(simulation_outputs=True)
        self.assertIn("category_tests.py", calls)
        self.assertIn("category_review.py", calls)

    def test_interrupted_rebuild_retries_replays_before_publishing(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        for seed in (12, 13, 14):
            shutil.copy(self.work / "sandbox/data/catbt_s7.json",
                        self.work / "sandbox/data" / f"catbt_s{seed}.json")
        with self.assertRaises(KeyboardInterrupt):
            self.execute(feed="direct", force=True, simulation_outputs=True, interrupt_replay=True)
        interrupted = json.loads(state_file.read_text())
        self.assertTrue(interrupted["pending_category_replays"])
        self.assertTrue(interrupted["pending_rebuild"])
        self.assertEqual(interrupted["status"], "review")
        state, calls = self.execute(feed="direct")
        self.assertNotIn("run_fc.py", calls)
        self.assertIn("category_bt.py", calls)
        self.assertIn("category_tests.py", calls)
        self.assertGreater(calls.index("export_site.py"), calls.index("category_tests.py"))
        self.assertNotIn("pending_category_replays", state)

    def test_pending_replays_block_early_feed_and_ingest_failure_exports(self):
        state_file = self.work / "pipeline/machine_state.json"
        for kwargs in ({"feed": "failed"}, {"feed": "direct", "failed": "ingest.py"}):
            with self.subTest(kwargs=kwargs):
                state = json.loads(state_file.read_text())
                state.update(pending_category_replays=True, pending_rebuild=True, status="review")
                state_file.write_text(json.dumps(state))
                state, calls = self.execute(**kwargs)
                self.assertNotIn("export_site.py", calls)
                self.assertEqual(self.exit_code, 1)
                self.assertTrue(state["pending_category_replays"])

    def test_legacy_failed_replay_is_preserved_when_feed_fails(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state["steps"] = [{"step": "replay s7", "status": "failed"}]
        state_file.write_text(json.dumps(state))
        state, calls = self.execute(feed="failed")
        self.assertTrue(state["pending_category_replays"])
        self.assertNotIn("export_site.py", calls)
        self.assertEqual(self.exit_code, 1)

    def test_pending_replays_block_export_when_simulation_is_skipped(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state["pending_category_replays"] = True
        state_file.write_text(json.dumps(state))
        state, calls = self.execute(feed="direct", force=True, no_sandbox=True)
        self.assertTrue(state["pending_category_replays"])
        self.assertNotIn("export_site.py", calls)
        self.assertEqual(self.exit_code, 1)

    def test_interrupted_state_write_preserves_previous_checkpoint(self):
        state_file = self.work / "pipeline/machine_state.json"
        previous = state_file.read_bytes()
        with mock.patch("os.replace", side_effect=OSError("interrupted write")):
            with self.assertRaisesRegex(OSError, "interrupted write"):
                self.execute(feed="failed")
        self.assertEqual(state_file.read_bytes(), previous)

    def test_failed_combine_is_reviewed_and_not_preregistered(self):
        state, calls = self.execute("combine_auto.py")
        self.assertEqual(state["status"], "review")
        self.assertFalse(state["healthcare_combined_available"])
        self.assertTrue(state["pending_rebuild"])
        self.assertTrue(any("combine step failed" in item for item in state["review"]))
        self.assertNotIn("prereg_models.py", calls)
        self.assertFalse((self.work / "preregistered").exists())

    def test_incomplete_simulation_is_not_misreported_as_an_input_failure(self):
        state, calls = self.execute(failed="run_fc.py", force=True)
        self.assertNotIn("combine_auto.py", calls)
        self.assertTrue(any("Simulation worker_failed" in item for item in state["review"]))
        self.assertFalse(any("Healthcare combination unavailable because" in item
                             for item in state["review"]))
        self.assertTrue(state["pending_rebuild"])

    def test_successful_worker_retry_clears_only_the_recovered_failure(self):
        state, calls = self.execute(force=True, simulation_outputs=True, fail_first_worker=True)
        self.assertIn("combine_auto.py", calls)
        self.assertFalse(any("simulation " in item and "step failed" in item
                             for item in state["review"]))
        self.assertEqual(len([step for step in state["steps"]
                              if step["status"] == "recovered"
                              and step["step"].startswith("simulation ")]), 1)
        self.assertFalse(any(step["status"] == "failed" and step["step"].startswith("simulation ")
                             for step in state["steps"]))

    def test_real_missing_healthcare_date_fails_pipeline_closed(self):
        data = self.work / "sandbox/data"
        shutil.copy(WORK / "sandbox/data/standing.json", data)
        standing = json.loads((data / "standing.json").read_text())
        standing["schedule_as_of"] = pd.Timestamp.now(tz="America/Toronto").date().isoformat()
        (data / "standing.json").write_text(json.dumps(standing))
        for key in ("A", "B", "worst", "best"):
            for path in glob.glob(str(WORK / "sandbox/data" / (standing[key] + "_*.json"))):
                result = json.loads(Path(path).read_text())
                for scenario in result.get("by_date", {}).values():
                    scenario["n_eligible"] = 10000
                (data / Path(path).name).write_text(json.dumps(result))
        live = self.work / "ee_model/live"
        for name in ("hc_latest.json", "weekcall_latest.json"):
            shutil.copy(WORK / "ee_model/live" / name, live)
        model_path = live / "hc_latest.json"
        model = json.loads(model_path.read_text())
        model["as_of"] = "2026-12-12"
        model["by_week"] = {"2028-01-01": next(iter(model["by_week"].values()))}
        model_path.write_text(json.dumps(model))

        state, calls = self.execute(real_combine=True, simulation_outputs=True)

        self.assertIn("combine_auto.py", calls)
        self.assertEqual(state["status"], "review")
        self.assertFalse(state["healthcare_combined_available"])
        self.assertTrue(state["pending_rebuild"])
        self.assertTrue(any("combine step failed" in item for item in state["review"]))
        self.assertNotIn("prereg_models.py", calls)
        self.assertFalse((self.work / "preregistered").exists())
        combine = next(step for step in state["steps"] if step["step"] == "combine")
        self.assertIn("No healthcare model date within 4 days", combine["tail"])

    def test_guardrail_failure_blocks_preregistration(self):
        (self.work / "ee_model/live/accuracy_log.csv").write_text(
            "type,forecast,in_range,size,size_used,scenario\n"
            "Healthcare,500,False,1000,1000,\nHealthcare,501,False,1000,1000,\n"
        )
        state, calls = self.execute()
        self.assertTrue(any("outside the stated range" in item for item in state["review"]))
        self.assertNotIn("prereg_models.py", calls)

    def test_guardrail_ignores_different_size_and_hindsight_calls(self):
        (self.work / "ee_model/live/accuracy_log.csv").write_text(
            "type,forecast,in_range,size,size_used,scenario\n"
            "Healthcare,500,False,2000,1000,\n"
            "Healthcare,501,False,1000,1000,cec_first\n"
        )
        state, calls = self.execute()
        self.assertFalse(any("outside the stated range" in item for item in state["review"]))
        self.assertIn("prereg_models.py", calls)

    def test_failed_preregistration_sets_retry_and_reexports_review(self):
        state, calls = self.execute("prereg_models.py")
        self.assertEqual(state["status"], "review")
        self.assertTrue(state["pending_rebuild"])
        self.assertTrue(any("preregister step failed" in item for item in state["review"]))
        self.assertEqual(calls.count("export_site.py"), 3)

    def test_pending_rebuild_retries_on_no_new_round_and_clears_after_success(self):
        state, calls = self.execute()
        self.assertIn("combine_auto.py", calls)
        self.assertIn("prereg_models.py", calls)
        self.assertEqual(state["status"], "ok")
        self.assertFalse(state["pending_rebuild"])
        self.assertTrue(state["healthcare_combined_available"])
        self.assertTrue((self.work / "preregistered").is_file())

    def test_failed_model_blocks_combination(self):
        state, calls = self.execute("hc_model.py")
        self.assertNotIn("combine_auto.py", calls)
        self.assertFalse(state["healthcare_combined_available"])
        self.assertTrue(state["pending_rebuild"])

    def test_failed_calibration_blocks_combination_and_registration(self):
        state, calls = self.execute("calibrate.py")
        self.assertIn("calibrate.py", calls)
        self.assertNotIn("combine_auto.py", calls)
        self.assertNotIn("prereg_models.py", calls)
        self.assertFalse(state["healthcare_combined_available"])
        self.assertTrue(state["pending_rebuild"])

    def test_expired_simulations_are_rebuilt(self):
        (self.work / "sandbox/data/test_s7_p0_cec.json").write_text(
            json.dumps({"by_date": {"2000-01-01": {}}})
        )
        state, calls = self.execute()
        self.assertIn("run_fc.py", calls)
        self.assertFalse(state["healthcare_combined_available"])
        self.assertTrue(state["pending_rebuild"])

    def test_revised_archived_snapshot_rebuilds_and_is_used_only_by_simulation(self):
        state_path = self.work / "pipeline/machine_state.json"
        state = json.loads(state_path.read_text())
        state["pending_rebuild"] = False
        state_path.write_text(json.dumps(state))
        ledger_path = self.work / "pipeline/pool_observations.json"
        ledger = json.loads(ledger_path.read_text())
        snapshot = next(
            item for item in reversed(ledger["observations"])
            if item["as_of"] <= "2026-12-13"
        )
        snapshot["counts"][0] += 1
        payload = {"as_of": snapshot["as_of"], "counts": snapshot["counts"]}
        snapshot["snapshot_sha256"] = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        ledger_path.write_text(json.dumps(ledger))

        state, calls = self.execute(simulation_outputs=True)

        self.assertEqual(calls.count("run_fc.py"), 20)
        self.assertTrue(all(json.loads(value) == payload for value in self.simulation_snapshots))
        standing = json.loads((self.work / "sandbox/data/standing.json").read_text())
        self.assertEqual(standing["pool_observation_sha256"], snapshot["snapshot_sha256"])
        self.assertFalse(state["pending_rebuild"])

    def test_failed_snapshot_rebuild_keeps_previous_standing(self):
        ledger_path = self.work / "pipeline/pool_observations.json"
        ledger = json.loads(ledger_path.read_text())
        snapshot = ledger["observations"][-1]
        snapshot["counts"][0] += 1
        snapshot["snapshot_sha256"] = hashlib.sha256(json.dumps(
            {"as_of": snapshot["as_of"], "counts": snapshot["counts"]},
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        ledger_path.write_text(json.dumps(ledger))
        standing_path = self.work / "sandbox/data/standing.json"
        before = standing_path.read_text()

        state, calls = self.execute(failed="run_fc.py")

        self.assertIn("run_fc.py", calls)
        self.assertEqual(standing_path.read_text(), before)
        self.assertTrue(state["pending_rebuild"])

    def test_snapshot_rebuild_rejects_outputs_with_wrong_input_identity(self):
        ledger_path = self.work / "pipeline/pool_observations.json"
        ledger = json.loads(ledger_path.read_text())
        snapshot = ledger["observations"][-1]
        snapshot["counts"][0] += 1
        snapshot["snapshot_sha256"] = hashlib.sha256(json.dumps(
            {"as_of": snapshot["as_of"], "counts": snapshot["counts"]},
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        ledger_path.write_text(json.dumps(ledger))
        standing_path = self.work / "sandbox/data/standing.json"
        before = standing_path.read_text()

        state, _ = self.execute(simulation_outputs=True, corrupt_snapshot_output=True)

        self.assertEqual(standing_path.read_text(), before)
        self.assertTrue(state["pending_rebuild"])

    def test_failed_export_is_reviewed_and_retried(self):
        state, calls = self.execute("export_site.py")
        self.assertEqual(self.exit_code, 1)
        self.assertEqual(calls.count("export_site.py"), 2)
        self.assertNotIn("prereg_models.py", calls)
        self.assertEqual(state["status"], "review")
        self.assertTrue(state["pending_rebuild"])

    def test_unreachable_feed_updates_review_and_exports_status(self):
        state, calls = self.execute(feed="failed")
        self.assertEqual(state["status"], "review")
        self.assertEqual(state["fetch_failures"], 1)
        self.assertIn("export_site.py", calls)
        self.assertNotIn("combine_auto.py", calls)

    def test_watcher_fallback_does_not_clear_direct_feed_failure(self):
        state, calls = self.execute(feed="watcher")
        self.assertIn("ingest.py", calls)
        self.assertEqual(state["fetch_failures"], 1)
        self.assertEqual(state["status"], "review")
        self.assertTrue(state["pending_rebuild"])
        self.assertNotIn("prereg_models.py", calls)

    def test_feed_recovery_rebuilds_and_clears_review(self):
        state, _ = self.execute(feed="failed")
        self.assertTrue(state["pending_rebuild"])
        state, calls = self.execute(feed="direct")
        self.assertIn("combine_auto.py", calls)
        self.assertEqual(state["fetch_failures"], 0)
        self.assertFalse(state["pending_rebuild"])
        self.assertEqual(state["status"], "ok")

    def test_supplied_rounds_do_not_clear_a_feed_outage(self):
        self.execute(feed="failed")
        state, calls = self.execute()
        self.assertIn("ingest.py", calls)
        self.assertEqual(state["fetch_failures"], 1)
        self.assertTrue(state["pending_rebuild"])
        self.assertEqual(state["status"], "review")

    def test_capture_failure_is_reported_without_claiming_feed_failure(self):
        state, _ = self.execute(feed="capture_failed")
        self.assertEqual(state["fetch_failures"], 0)
        self.assertEqual(state["status"], "review")
        self.assertTrue(state["pending_rebuild"])
        self.assertTrue(any("evidence capture failed" in item for item in state["review"]))

    def test_export_hides_failed_combination_and_keeps_other_types(self):
        state_path = self.work / "pipeline/machine_state.json"
        state_path.write_text(json.dumps({"status": "review", "review": ["combine failed"],
                                          "healthcare_combined_available": False}))
        site = self.work / "site"
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-12"],
            env={**os.environ, "EE_WORK": str(WORK)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        forecasts = json.loads((site / "data/forecasts.json").read_text())
        meta = json.loads((site / "data/meta.json").read_text())
        self.assertEqual(forecasts["healthcare"]["by_week"], [])
        self.assertEqual(forecasts["types"]["Healthcare"]["next"]["rows"], [])
        self.assertTrue(forecasts["types"]["PNP"]["next"]["rows"])
        self.assertEqual(meta["status"], "review")

    def test_export_widens_simulation_margin_by_noise_above_target(self):
        site = self.work / "site"
        def forecasts():
            result = subprocess.run(
                [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-10-01"],
                env={**os.environ, "EE_WORK": str(WORK)}, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads((site / "data/forecasts.json").read_text())["types"]
        tp, before = next((tp, v["next"]) for tp, v in forecasts().items() if any(
            m["family"] == "Pool simulation" and m.get("margin") is not None for m in (v.get("next") or {}).get("models") or []))
        size = before["models_size"]
        sim = next(m for m in before["models"] if m["family"] == "Pool simulation")
        (self.work / "pipeline/simulation_precision_latest.json").write_text(json.dumps({"metrics": {
            f"category_cutoff:A:0:2026-12-23_{tp}:{size}": {"mcse": 4.0, "tolerance": 1.0},
            f"category_cutoff:B:0:2026-12-23_{tp}:{size}": {"mcse": 0.5, "tolerance": 1.0},
        }}))
        after = next(m for m in forecasts()[tp]["next"]["models"] if m["family"] == "Pool simulation")
        self.assertAlmostEqual(after["margin"], round(math.hypot(sim["margin"], 1.2816 * 4.0), 1), places=1)
        self.assertIn("simulation noise", after["basis"])

    def test_margins_widen_only_in_the_first_rounds_after_a_rule_change(self):
        site = self.work / "site"
        def cec(today):
            result = subprocess.run(
                [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", today],
                env={**os.environ, "EE_WORK": str(WORK)}, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads((site / "data/forecasts.json").read_text())["types"]["CEC"]["next"]["models"][0]["basis"]
        self.assertIn("Nov 3, 2026 rule change", cec("2026-12-12"))     # one CEC round since Nov 3
        self.assertNotIn("rule change", cec("2026-10-01"))              # many CEC rounds since the Mar 25, 2025 change

    def test_export_adds_only_date_matched_experimental_blends(self):
        work = Path(self.temp.name) / "export-work"
        work.mkdir()
        for directory in ("ee_model", "bt25"):
            (work / directory).symlink_to(WORK / directory, target_is_directory=True)
        data = work / "sandbox/data"
        data.mkdir(parents=True)
        for name in ("standing.json", "scenarios_final_current.json"):
            shutil.copy(WORK / "sandbox/data" / name, data)
        standing = json.loads((data / "standing.json").read_text())
        for key in ("A", "B", "worst", "best"):
            for path in (WORK / "sandbox/data").glob(f"{standing[key]}_s*_p*_*.json"):
                result = json.loads(path.read_text())
                for scenario in result.get("by_date", {}).values():
                    scenario["n_eligible"] = 10000
                for scenario in result.get("other", {}).values():
                    scenario["n_eligible"] = 10000
                (data / path.name).write_text(json.dumps(result))
        site = self.work / "site"
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-13"],
            env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        forecasts = json.loads((site / "data/forecasts.json").read_text())
        self.assertNotIn("beat every other method", forecasts["types"]["PNP"]["method"])
        cec = forecasts["types"]["CEC"]["next"]
        rows = [r for r in cec["rows"] if r.get("experimental_blend") is not None]
        self.assertTrue(rows)
        for row in rows:
            self.assertAlmostEqual(row["experimental_blend"],
                                   (row["sandbox"] + row["statistical"]) / 2, delta=0.1)
        self.assertEqual(cec["source"], "sandbox")
        self.assertTrue(any(m["family"] == "Experimental equal-weight blend" and m["margin"] is None
                            for m in cec["models"]))
        french = forecasts["types"]["French"]["next"]
        self.assertFalse(any("experimental_blend" in r for r in french["rows"]))
        path = next(data.glob(f"{standing['A']}_s7_p0_cec.json"))
        simulation = json.loads(path.read_text())
        next(iter(simulation["by_date"].values())).pop("n_eligible")
        path.write_text(json.dumps(simulation))
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-13"],
            env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Skipping unverified healthcare combination", result.stderr)
        forecasts = json.loads((site / "data/forecasts.json").read_text())
        self.assertEqual(forecasts["types"]["Healthcare"]["next"]["rows"], [])
        self.assertTrue(forecasts["types"]["CEC"]["next"]["rows"])

    def test_export_labels_scenarios_selected_using_later_events(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        scores = module["acc_all"]
        rows = scores["round"] == 458
        scores["scenario"] = scores["scenario"].astype(object)
        scores.loc[rows, "scenario"] = "cec_first"
        models = module["models_for"](458)
        self.assertTrue(models)
        self.assertTrue(all(model["conditional_scenario"] is True for model in models))
        self.assertEqual(module["matched"](module["RB"][458]), [])
        scores.drop(columns=["scenario"], inplace=True)
        self.assertTrue(all(model["conditional_scenario"] is None for model in module["models_for"](458)))
        self.assertEqual(module["matched"](module["RB"][458]), [])

    def test_export_labels_reconstructed_average_and_margin_evidence(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        matched = module["matched"]
        models = [
            {"family": "Pool simulation", "source": "sim", "made_at": "2026-12-01",
             "conditional_scenario": False, "size_used": "2000", "forecast": 500,
             "low": None, "high": None, "label": "simulation"},
            {"family": "Equation model", "source": "eq", "made_at": "2026-12-01",
             "conditional_scenario": False, "size_used": "2000", "forecast": 510,
             "low": None, "high": None, "label": "equation"},
        ]
        with mock.patch.dict(matched.__globals__, {"models_for": lambda _: models, "FH": {}}):
            result = matched({"n": 1, "type": "CEC", "size": 2000, "cutoff": 507})
        average = next(row for row in result if row["family"] == "Two-model average")
        self.assertEqual(average["value"], 505)
        self.assertEqual(average["how"], "average of two models")

        margin_for = module["margin_for"]
        with mock.patch.dict(module["LIVE_MISS"], {"CEC": {"Pool simulation": [10000]}}):
            margin, basis, live = margin_for("CEC", "Pool simulation")
        self.assertEqual(margin, 10000)
        self.assertEqual(live, [10000])
        self.assertIn("saved or reconstructed forecast errors", basis)

    def test_blend_requires_matching_date_and_both_components(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        blend = module["add_experimental_blend"]
        row = lambda **values: {"date": "2027-01-01", "source": "sandbox", "rows": [values]}
        with mock.patch.dict(module["NR"], {"CEC": {"date": "2027-01-02"}}):
            mismatch = row(sandbox=500, statistical=510)
            blend("CEC", mismatch)
            self.assertNotIn("experimental_blend", mismatch["rows"][0])
        with mock.patch.dict(module["NR"], {"CEC": {"date": "2027-01-01", "warning": "baseline"}}):
            missing = row(sandbox=500)
            blend("CEC", missing)
            self.assertNotIn("experimental_blend", missing["rows"][0])
            valid = row(sandbox=500, statistical=510)
            blend("CEC", valid)
            self.assertEqual(valid["rows"][0]["experimental_blend"], 505)
            self.assertTrue(valid["blend_baseline"])
            existing = {"date": "2027-01-01", "source": "average", "rows": [{"cutoff": 505}]}
            blend("CEC", existing)
            self.assertNotIn("experimental_blend", existing["rows"][0])

    def test_export_does_not_mix_forecasts_for_different_dates(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        make = module["_type_forecast"]
        stat = {"date": "2027-01-02", "by_size": {"2000": {"forecast": 500}}}
        with mock.patch.dict(module["NR"], {"French": stat, "CEC": stat}), \
             mock.patch.dict(module["SBO"], {
                 "2027-01-01_French": {"2000": 600},
                 "2027-01-01_CEC": {"2000": 600},
             }, clear=True):
            french = make("French")
            self.assertEqual(french["source"], "statistical")
            self.assertEqual(french["rows"][0]["cutoff"], 500)
            self.assertIsNone(french["rows"][0]["sandbox"])
            cec = make("CEC")
            self.assertEqual(cec["rows"][0]["cutoff"], 600)
            self.assertIsNone(cec["rows"][0]["statistical"])
            stat["date"] = "2027-01-01"
            french = make("French")
            self.assertEqual(french["source"], "average")
            self.assertEqual(french["rows"][0]["cutoff"], 550)
            self.assertEqual(make("CEC")["rows"][0]["statistical"], 500)
            stat["date"] = "2027-01-02"
            module["SBO"]["2027-01-02_French"] = {"2000": 620}
            french = make("French")
            self.assertEqual(french["source"], "average")
            self.assertEqual(french["rows"][0]["cutoff"], 560)
            stat["by_size"]["3000"] = {"forecast": 490}
            french = make("French")
            self.assertEqual(french["source"], "statistical")
            self.assertEqual([row["cutoff"] for row in french["rows"]], [500, 490])
            self.assertEqual(french["rows"][0]["sandbox"], 620)

    def test_extrapolation_never_recreates_unsupported_simulation_sizes(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        extend = module["extend_sizes"]
        rows = [
            {"size": 2000, "cutoff": 510, "low": 500, "high": 520, "sandbox": 508, "statistical": 510},
            {"size": 3000, "cutoff": 500, "low": 490, "high": 510, "sandbox": 498, "statistical": 500},
        ]
        for source in ("sandbox", "average", "generated"):
            result = {"source": source, "rows": [dict(row) for row in rows]}
            extend(result)
            self.assertEqual(len(result["rows"]), 2)
        result = {"source": "statistical", "rows": [dict(row) for row in rows]}
        extend(result)
        extra = result["rows"][2:]
        self.assertTrue(extra)
        self.assertTrue(all(row["sandbox"] is None and row["extrapolated"] for row in extra))

    def test_sandbox_comparison_requires_every_standing_run(self):
        site = self.work / "site"
        with mock.patch.dict(os.environ, {"EE_WORK": str(WORK)}), \
             mock.patch.object(sys, "argv", ["export_site.py", str(site), "--today", "2026-12-13"]), \
             contextlib.redirect_stdout(io.StringIO()):
            module = runpy.run_path(str(self.work / "pipeline/export_site.py"))
        other = module["sandbox_other"]
        namespace = other.__globals__
        files = {
            f"setup_{setup}_s7_p{pile}_cec.json": {"other": {"2027-01-01_French": {
                "n_eligible": 5000 if setup == "a" else 7000,
                "by_size": {"2000": 500 if setup == "a" else 510, "6000": 450},
            }}}
            for setup in ("a", "b") for pile in ("0", "0.17")
        }
        load = lambda path, default=None: files.get(Path(path).name, default)
        with mock.patch.dict(namespace["STAND"], {"A": "setup_a", "B": "setup_b", "seeds": [7]}), \
             mock.patch.dict(namespace, {"jload": load}), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(other(), {"2027-01-01_French": {"2000": 506}})
        files["setup_a_s7_p0_cec.json"]["other"]["2027-01-01_French"].pop("n_eligible")
        with mock.patch.dict(namespace["STAND"], {"A": "setup_a", "B": "setup_b", "seeds": [7]}), \
             mock.patch.dict(namespace, {"jload": load}), \
             contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(other(), {"2027-01-01_French": {}})
            self.assertIn("eligible count is missing or invalid", errors.getvalue())
        del files["setup_a_s7_p0_cec.json"]
        with mock.patch.dict(namespace["STAND"], {"A": "setup_a", "B": "setup_b", "seeds": [7]}), \
             mock.patch.dict(namespace, {"jload": load}), \
             contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(other(), {"2027-01-01_French": {}})
            self.assertIn("missing or invalid standing simulation", errors.getvalue())

    def test_experimental_blend_is_saved_without_replacing_the_headline(self):
        live = self.work / "ee_model/live"
        (live / "hc_latest.json").write_text("{}")
        site = self.work / "site/data"
        site.mkdir(parents=True)
        (site / "forecasts.json").write_text(json.dumps({"types": {"CEC": {"next": {
            "date": "2026-12-22", "source": "sandbox", "blend_baseline": False,
            "models": [{"family": "Pool simulation", "margin": 4}],
            "rows": [{"size": 2000, "cutoff": 540, "low": 536, "high": 544,
                      "sandbox": 540, "statistical": 530, "experimental_blend": 535}]
        }}}}))
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/prereg_models.py")],
            env={**os.environ, "EE_WORK": str(self.work), "SITE_DIR": str(site.parent)},
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = [json.loads(line) for line in (live / "forecast_history.jsonl").read_text().splitlines()]
        self.assertEqual(sum(bool(entry.get("primary")) for entry in saved), 1)
        blend = next(entry for entry in saved if entry["source"] == "experimental equal-weight blend (display only)")
        self.assertNotIn("primary", blend)
        self.assertTrue(blend["display_only"])
        self.assertEqual(blend["by_size"], {"2000": 535})
        self.assertFalse(blend["baseline_only"])

    def test_size_gap_equation_is_frozen_before_each_pnp_round_without_becoming_the_headline(self):
        live = self.work / "ee_model/live"
        (live / "hc_latest.json").write_text("{}")
        site = self.work / "site/data"
        site.mkdir(parents=True)
        (site / "forecasts.json").write_text(json.dumps({"types": {"PNP": {"next": {
            "date": "2027-01-04", "source": "mean_last3", "models": [{"family": "Mean of last 3", "margin": 40}],
            "rows": [{"size": 600, "cutoff": 700, "low": 660, "high": 740}]}}}}))
        result = subprocess.run([sys.executable, str(self.work / "pipeline/prereg_models.py")],
                                env={**os.environ, "EE_WORK": str(self.work), "SITE_DIR": str(site.parent)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = [json.loads(line) for line in (live / "forecast_history.jsonl").read_text().splitlines()]
        eq = next(entry for entry in saved if entry["source"] == "size and gap equation (challenger)")
        self.assertTrue(eq["display_only"])
        self.assertNotIn("primary", eq)
        self.assertEqual([int(z) for z in eq["by_size"]], list(range(100, 3001, 25)))
        self.assertEqual(eq["expected_date"], "2027-01-04")
        self.assertEqual(sum(bool(entry.get("primary")) for entry in saved), 1)

    def test_combinations_are_frozen_before_each_round_as_display_only(self):
        live = self.work / "ee_model/live"
        (live / "hc_latest.json").write_text("{}")
        site = self.work / "site/data"
        site.mkdir(parents=True)
        (site / "forecasts.json").write_text(json.dumps({"types": {
            "PNP": {"next": {"date": "2027-01-04", "source": "mean_last3", "models": [{"family": "Mean of last 3", "margin": 40}],
                             "rows": [{"size": 600, "cutoff": 700, "low": 660, "high": 740}]}},
            "Healthcare": {"next": {"date": "2027-01-07", "source": "combined", "models": [{"family": "Two-model average", "margin": 9}],
                                    "rows": [{"size": 3000, "cutoff": 500, "low": 490, "high": 510, "main": 495, "sandbox": 506},
                                             {"size": 3500, "cutoff": 496, "low": 488, "high": 509, "main": 491, "sandbox": 501.5, "statistical": 484.3}]}}}}))
        result = subprocess.run([sys.executable, str(self.work / "pipeline/prereg_models.py")],
                                env={**os.environ, "EE_WORK": str(self.work), "SITE_DIR": str(site.parent)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = {entry["source"]: entry for entry in map(json.loads, (live / "forecast_history.jsonl").read_text().splitlines())}
        eq = saved["size and gap equation (challenger)"]
        for source in ("pnp combination (challenger)", "pnp combination with rule-change guard (challenger)"):
            self.assertTrue(saved[source]["display_only"])
            self.assertNotIn("primary", saved[source])
            self.assertEqual(saved[source]["by_size"], eq["by_size"])   # no published PNP simulation: the equation alone
        self.assertFalse(saved["pnp combination with rule-change guard (challenger)"]["guard"])   # two PNP rounds since Nov 3
        hc = saved["healthcare combination (challenger)"]
        self.assertTrue(hc["display_only"])
        self.assertEqual(hc["by_size"], {"3500": round((501.5 + 491 + 484.3) / 3, 1)})   # only where all three members exist
        self.assertEqual(sum(bool(entry.get("primary")) for entry in saved.values()), 2)

    def test_export_shows_verified_revised_pool_without_internal_evidence(self):
        ledger_path = self.work / "pipeline/pool_observations.json"
        ledger = json.loads(ledger_path.read_text())
        snapshot = next(
            item for item in reversed(ledger["observations"])
            if item["as_of"] <= "2026-12-13"
        )
        snapshot["counts"][0] += 10
        snapshot["snapshot_sha256"] = hashlib.sha256(json.dumps(
            {"as_of": snapshot["as_of"], "counts": snapshot["counts"]},
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        ledger_path.write_text(json.dumps(ledger))
        site = self.work / "site"
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-14"],
            env={**os.environ, "EE_WORK": str(WORK)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        pool = json.loads((site / "data/pool.json").read_text())
        self.assertEqual(pool["latest"]["bands"]["0-300"], snapshot["counts"][0])
        self.assertEqual(pool["latest"]["total"], sum(snapshot["counts"]))
        self.assertIsNone(pool["latest"]["round"])
        self.assertEqual(pool["series"][-1]["0-300"], snapshot["counts"][0])
        self.assertNotIn("archive", json.dumps(pool))
        self.assertNotIn("observed_at", json.dumps(pool))
        earlier = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-12"],
            env={**os.environ, "EE_WORK": str(WORK)}, capture_output=True, text=True,
        )
        self.assertEqual(earlier.returncode, 0, earlier.stderr)
        prior_pool = json.loads((site / "data/pool.json").read_text())
        self.assertNotEqual(prior_pool["latest"]["bands"]["0-300"], snapshot["counts"][0])

    def test_incomplete_export_does_not_replace_existing_site_data(self):
        site = self.work / "site"
        (site / "data").mkdir(parents=True)
        original = site / "data/rounds.json"
        original.write_text('{"previous":true}')
        result = subprocess.run(
            [sys.executable, str(self.work / "pipeline/export_site.py"), str(site), "--today", "2026-12-12"],
            env={**os.environ, "EE_WORK": str(self.work)}, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(original.read_text()), {"previous": True})
        self.assertFalse(list(site.glob(".data-stage-*")))

    def test_completed_empty_week_keeps_only_the_preweek_call(self):
        work = Path(self.temp.name) / "archive-work"
        for directory in ("ee_model", "sandbox/data", "bt25"):
            shutil.copytree(WORK / directory, work / directory)
        shutil.copytree(WORK / "pipeline", work / "pipeline")
        rounds_path = work / "ee_model/data/ircc_rounds.csv"
        rounds = pd.read_csv(rounds_path)
        round_dates = pd.to_datetime(rounds["date"], errors="coerce")
        rounds = rounds[~round_dates.between("2026-12-14", "2026-12-20")]
        rounds.to_csv(rounds_path, index=False)
        history = work / "ee_model/live/forecast_history.jsonl"
        calls = [
            {"type": "weekcall", "week_start": "2026-12-14", "made_at": "2026-12-13T21:00", "probs": {"CEC": 0.4}},
            {"type": "weekcall", "week_start": "2026-12-14", "made_at": "2026-12-14T08:00", "probs": {"CEC": 0.9}},
            {"type": "weekcall", "week_start": "2026-12-21", "made_at": "2026-12-20T21:00", "probs": {"CEC": 0.6}},
        ]
        with history.open("a", encoding="utf-8") as handle:
            for call in calls:
                handle.write(json.dumps(call) + "\n")
        site = work / "site"
        result = subprocess.run(
            [sys.executable, str(work / "pipeline/export_site.py"), str(site), "--today", "2026-12-22"],
            env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        weeks = {w["monday"]: w for w in json.loads((site / "data/wayback.json").read_text())["weeks"]}
        self.assertEqual(weeks["2026-12-14"]["rounds"], [])
        self.assertEqual(weeks["2026-12-14"]["week_call"]["probs"], {"CEC": 0.4})
        self.assertNotIn("2026-12-21", weeks)
        forecast = site / "data/forecasts.json"
        original = forecast.read_bytes()
        (site / "data/scorecard.json").write_text('{"stale":true}')
        result = subprocess.run(
            [sys.executable, str(work / "pipeline/export_site.py"), str(site), "--today", "2026-12-29", "--week-only"],
            env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(forecast.read_bytes(), original)
        self.assertIn("weekcalls", json.loads((site / "data/scorecard.json").read_text()))
        weeks = {w["monday"]: w for w in json.loads((site / "data/wayback.json").read_text())["weeks"]}
        self.assertIn("2026-12-21", weeks)

    def test_no_new_round_still_refreshes_week_without_preregistering(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        state, calls = self.execute()
        self.assertEqual(calls.count("export_site.py"), 1)
        self.assertNotIn("prereg_models.py", calls)

    def test_new_week_rebuilds_standing_even_without_new_rounds(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        standing_file = self.work / "sandbox/data/standing.json"
        standing = json.loads(standing_file.read_text())
        standing["schedule_as_of"] = "2020-01-01"
        standing_file.write_text(json.dumps(standing))
        state, calls = self.execute(feed="direct")
        self.assertIn("run_fc.py", calls)
        self.assertTrue(state["pending_rebuild"])
        self.assertNotIn("prereg_models.py", calls)

    def test_unverified_capacity_rebuilds_without_new_round(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        path = self.work / "sandbox/data/test_s7_p0_cec.json"
        result = json.loads(path.read_text())
        result["by_date"]["2099-01-01"].pop("n_eligible")
        path.write_text(json.dumps(result))
        state, calls = self.execute(feed="direct", simulation_outputs=True)
        self.assertIn("run_fc.py", calls)
        self.assertFalse(state["pending_rebuild"])
        self.assertNotEqual(json.loads((self.work / "sandbox/data/standing.json").read_text())["A"], "test")

    def test_legacy_category_replay_rebuilds_without_new_round(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        path = self.work / "sandbox/data/catbt_s7.json"
        replay = json.loads(path.read_text())
        replay[0].pop("n_eligible")
        path.write_text(json.dumps(replay))
        state, calls = self.execute(feed="direct")
        self.assertIn("category_bt.py", calls)
        self.assertIn("category_tests.py", calls)

    def test_successful_rollover_records_schedule_date(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        standing_file = self.work / "sandbox/data/standing.json"
        standing = json.loads(standing_file.read_text())
        standing.pop("schedule_as_of")
        standing_file.write_text(json.dumps(standing))
        state, calls = self.execute(feed="direct", simulation_outputs=True)
        standing = json.loads(standing_file.read_text())
        self.assertIn("run_fc.py", calls)
        self.assertFalse(state["pending_rebuild"])
        self.assertNotEqual(standing["A"], standing["previous"]["A"])
        self.assertEqual(standing["schedule_as_of"], pd.Timestamp.now(tz="America/Toronto").date().isoformat())

    def test_direct_feed_scores_on_no_new_round(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state.update(pending_rebuild=False, status="ok", review=[])
        state_file.write_text(json.dumps(state))
        _, calls = self.execute(feed="direct")
        self.assertEqual(calls.count("score.py"), 1)
        self.assertLess(calls.index("score.py"), calls.index("export_site.py"))
        score = next(cmd for cmd in self.commands if "score.py" in cmd)
        self.assertNotIn("--skip-weekcalls", score)

    def test_watcher_rounds_cannot_score_empty_weeks(self):
        state_file = self.work / "pipeline/machine_state.json"
        state = json.loads(state_file.read_text())
        state["last_round_seen"] = 457
        state_file.write_text(json.dumps(state))
        self.execute(feed="watcher")
        score = next(cmd for cmd in self.commands if "score.py" in cmd)
        self.assertIn("--skip-weekcalls", score)

    def test_failed_direct_feed_scoring_stops_publication(self):
        state, calls = self.execute(failed="score.py", feed="direct")
        self.assertEqual(self.exit_code, 1)
        self.assertTrue(state["pending_rebuild"])
        self.assertNotIn("export_site.py", calls)


class CompletedWeekScoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.live = self.base / "ee_model/live"
        self.live.mkdir(parents=True)
        (self.base / "ee_model/data").mkdir()
        today = pd.Timestamp.now(tz="America/Toronto").normalize().tz_localize(None)
        self.current = today - pd.Timedelta(days=today.weekday())
        self.previous = self.current - pd.Timedelta(days=7)
        (self.base / "ee_model/data/ircc_rounds.csv").write_text(
            "round,date,type,itas,crs\n1,2099-01-01,CEC,100,500\n"
        )
        (self.live / "config.json").write_text("{}")
        (self.live / "state.json").write_text('{"last_scored_round":1}')
        history = [
            {"type": "weekcall", "week_start": str(self.previous.date()),
             "made_at": str(self.previous - pd.Timedelta(days=2)), "probs": {"CEC": 0.3}},
            {"type": "weekcall", "week_start": str(self.previous.date()),
             "made_at": str(self.previous - pd.Timedelta(hours=1)), "probs": {"CEC": 0.4}},
            {"type": "weekcall", "week_start": str(self.previous.date()),
             "made_at": str(self.previous + pd.Timedelta(hours=1)), "probs": {"CEC": 0.9}},
            {"type": "weekcall", "week_start": str(self.current.date()),
             "made_at": str(self.current - pd.Timedelta(hours=1)), "probs": {"CEC": 0.6}},
        ]
        (self.live / "forecast_history.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in history)
        )

    def score(self, *args):
        with mock.patch.dict(os.environ, {"EE_BASE": str(self.base)}), \
             mock.patch.object(sys, "argv", ["score.py", *args]), \
             contextlib.redirect_stdout(io.StringIO()):
            return runpy.run_path(str(WORK / "ee_model/live/score.py"), run_name="__main__")

    def test_completed_empty_week_is_scored_once_using_latest_preweek_call(self):
        functions = self.score()
        self.score()
        rows = pd.read_csv(self.live / "weekcall_log.csv")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.iloc[0]["week_start"], str(self.previous.date()))
        self.assertEqual(rows.iloc[0]["p"], 0.4)
        self.assertEqual(rows.iloc[0]["happened"], 0)
        self.assertEqual(rows.iloc[0]["brier"], 0.16)
        ended = functions["week_has_ended"]
        end = pd.Timestamp("2026-12-13")
        self.assertFalse(ended(end, datetime.datetime(2026, 12, 14, 4, 59, tzinfo=datetime.timezone.utc)))
        self.assertTrue(ended(end, datetime.datetime(2026, 12, 14, 5, 0, tzinfo=datetime.timezone.utc)))

    def test_skip_weekcalls_preserves_unscored_week(self):
        self.score("--skip-weekcalls")
        self.assertFalse((self.live / "weekcall_log.csv").exists())
        self.assertNotIn("weekcalls_scored", json.loads((self.live / "state.json").read_text()))

    def test_display_only_forecast_cannot_become_headline_fallback(self):
        (self.live / "state.json").write_text('{"last_scored_round":0}')
        (self.live / "forecast_history.jsonl").write_text(json.dumps({
            "type": "CEC", "made_at": "2098-12-01", "source": "experimental",
            "display_only": True, "by_size": {"100": 501}
        }) + "\n")
        self.score("--skip-weekcalls")
        self.assertNotIn("forecast", pd.read_csv(self.live / "accuracy_log.csv").columns)
        saved = pd.read_csv(self.live / "accuracy_all.csv")
        self.assertEqual(saved.iloc[0]["forecast"], 501)

    def test_late_round_corrects_outcome_without_replacing_saved_probability(self):
        self.score()
        history = self.live / "forecast_history.jsonl"
        with history.open("a") as out:
            out.write(json.dumps({"type": "weekcall", "week_start": str(self.previous.date()),
                                  "made_at": str(self.previous - pd.Timedelta(minutes=1)),
                                  "probs": {"CEC": 0.8}}) + "\n")
        with (self.base / "ee_model/data/ircc_rounds.csv").open("a") as out:
            out.write(f"2,{(self.previous + pd.Timedelta(days=2)).date()},CEC,100,500\n")
        self.score()
        rows = pd.read_csv(self.live / "weekcall_log.csv")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.iloc[0]["p"], 0.4)
        self.assertEqual(rows.iloc[0]["happened"], 1)
        self.assertEqual(rows.iloc[0]["brier"], 0.36)

    def test_missing_saved_score_does_not_replace_frozen_probability(self):
        self.score()
        (self.live / "weekcall_log.csv").unlink()
        with self.assertRaisesRegex(ValueError, "Missing saved scores"):
            self.score()


class FeedFallbackTests(unittest.TestCase):
    def test_transient_feed_error_is_retried_before_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "ee_model/data").mkdir(parents=True)
            shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", work / "ee_model/data")
            response = mock.MagicMock()
            response.__enter__.return_value.geturl.return_value = (
                "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json"
            )
            response.__enter__.return_value.read.return_value = json.dumps({
                "rounds": [{"drawNumber": str(n)} for n in range(1000, 1101)]
            }).encode()
            with mock.patch.dict(os.environ, {"EE_WORK": str(work), "IRCC_EVIDENCE_DIR": ""}), \
                 mock.patch.object(sys, "argv", ["fetch_ircc.py", str(work / "out.txt")]), \
                 mock.patch("urllib.request.urlopen", side_effect=[OSError("temporary"), response]) as fetch, \
                 mock.patch("time.sleep") as sleep, contextlib.redirect_stdout(io.StringIO()) as text:
                runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
            self.assertEqual(fetch.call_count, 2)
            sleep.assert_called_once_with(1)
            self.assertIn("FEED OK via canada.ca", text.getvalue())

    def test_redirected_or_oversized_feed_is_not_captured(self):
        official = "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json"
        for final_url, raw, message in (
            ("https://example.com/feed.json", b"", "redirected"),
            (official, b"x" * 5_000_001, "size limit"),
        ):
            with self.subTest(message=message), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                (work / "ee_model/data").mkdir(parents=True)
                shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", work / "ee_model/data")
                response = mock.MagicMock()
                response.__enter__.return_value.geturl.return_value = final_url
                response.__enter__.return_value.read.return_value = raw
                output = work / "out.txt"
                evidence = work / "evidence"
                with mock.patch.dict(os.environ, {"EE_WORK": str(work), "IRCC_EVIDENCE_DIR": str(evidence)}), \
                     mock.patch.object(sys, "argv", ["fetch_ircc.py", str(output)]), \
                     mock.patch("urllib.request.urlopen", return_value=response), \
                     contextlib.redirect_stdout(io.StringIO()) as text:
                    with self.assertRaises(SystemExit) as result:
                        runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
                self.assertEqual(result.exception.code, 3)
                self.assertIn(message, text.getvalue())
                self.assertFalse(output.exists())
                self.assertFalse(evidence.exists())

    def test_direct_feed_preserves_exact_official_response(self):
        from work.model_lab.source_evidence_import import import_evidence

        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp) / "work"
            for directory in ("ee_model/data", "pipeline", "model_lab"):
                (work / directory).mkdir(parents=True)
            shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", work / "ee_model/data")
            shutil.copy(WORK / "pipeline/capture_feed.py", work / "pipeline")
            shutil.copy(WORK / "model_lab/source_monitor.py", work / "model_lab")
            raw = json.dumps({"rounds": [
                {"drawNumber": str(n), "drawDate": "2026-12-01", "drawName": "CEC"}
                for n in range(1000, 1101)
            ]}).encode()
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = raw
            response.__enter__.return_value.geturl.return_value = (
                "https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json"
            )
            evidence = work / "evidence"
            with mock.patch.dict(os.environ, {"EE_WORK": str(work), "IRCC_EVIDENCE_DIR": str(evidence)}), \
                 mock.patch.object(sys, "argv", ["fetch_ircc.py", str(work / "out.txt")]), \
                 mock.patch("urllib.request.urlopen", return_value=response), \
                 contextlib.redirect_stdout(io.StringIO()) as text:
                runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
            sha = hashlib.sha256(raw).hexdigest()
            self.assertIn(f"OFFICIAL CAPTURE OK: {sha}", text.getvalue())
            self.assertEqual((evidence / "snapshots" / sha).read_bytes(), raw)
            imported = import_evidence(evidence, work / "imported", restore_monitor_state=True)
            self.assertEqual(imported["reports_checked"], 1)

    def test_watcher_without_new_rounds_does_not_claim_feed_is_current(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "ee_model/data").mkdir(parents=True)
            (work / "feed").mkdir()
            shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", work / "ee_model/data")
            (work / "feed/watcher_rounds.txt").write_text("# no new rounds\n")
            output = work / "out.txt"
            args = ["fetch_ircc.py", str(output)]
            with mock.patch.dict(os.environ, {"EE_WORK": str(work)}), \
                 mock.patch.object(sys, "argv", args), \
                 mock.patch("urllib.request.urlopen", side_effect=OSError("unavailable")) as fetch, \
                 mock.patch("time.sleep"), \
                 contextlib.redirect_stdout(io.StringIO()) as text:
                with self.assertRaises(SystemExit) as result:
                    runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
            self.assertEqual(result.exception.code, 3)
            self.assertEqual(fetch.call_count, 3)
            self.assertIn("freshness is unknown", text.getvalue())
            self.assertFalse(output.exists())

    def test_watcher_new_rows_are_explicitly_a_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "ee_model/data").mkdir(parents=True)
            (work / "feed").mkdir()
            shutil.copy(WORK / "ee_model/data/ircc_rounds.csv", work / "ee_model/data")
            line = "|".join(["999", "2026-12-12", "CEC", "1000", "500", ""] + ["0"] * 18)
            (work / "feed/watcher_rounds.txt").write_text(line + "\n")
            output = work / "out.txt"
            with mock.patch.dict(os.environ, {"EE_WORK": str(work)}), \
                 mock.patch.object(sys, "argv", ["fetch_ircc.py", str(output)]), \
                 mock.patch("urllib.request.urlopen", side_effect=OSError("unavailable")), \
                 mock.patch("time.sleep"), \
                 contextlib.redirect_stdout(io.StringIO()) as text:
                runpy.run_path(str(WORK / "pipeline/fetch_ircc.py"), run_name="__main__")
            self.assertIn("WATCHER FALLBACK:", text.getvalue())
            self.assertTrue(text.getvalue().startswith("WATCHER FALLBACK:"))
            self.assertEqual(output.read_text(), line + "\n")


class MachineWorkflowTests(unittest.TestCase):
    def test_interrupted_workflow_intent_restores_replay_before_running_machine(self):
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        check = workflow.split("- name: Check for interrupted machine work", 1)[1]
        check = check.split("- name: Preserve machine replay intent", 1)[0]
        check_script = textwrap.dedent(check.split("run: |\n", 1)[1])
        restore = workflow.split("- name: Require replay validation after interruption", 1)[1]
        restore = restore.split("- name: Restore private simulation checkpoint", 1)[0]
        restore_script = textwrap.dedent(restore.split("run: |\n", 1)[1])
        self.assertIn("steps.replay_intent.outputs.pending == 'true'", restore)
        self.assertLess(workflow.index("- name: Preserve machine replay intent"),
                        workflow.index("- name: Run the machine"))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "output"
            env = {**os.environ, "RUNNER_TEMP": temp, "GITHUB_OUTPUT": str(output),
                   "GITHUB_REPOSITORY": "owner/repo", "GITHUB_RUN_ID": "42"}
            result = subprocess.run(
                ["bash", "-e", "-c", "gh() { echo 123; }\n" + check_script],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(output.read_text().strip(), "pending=true")
            state_path = root / "work/pipeline/machine_state.json"
            state_path.parent.mkdir(parents=True)
            state_path.write_text('{"status":"ok"}')
            result = subprocess.run(
                ["bash", "-e", "-c", restore_script],
                cwd=root, env=env, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            state = json.loads(state_path.read_text())
            self.assertTrue(state["pending_category_replays"])
            self.assertTrue(state["pending_rebuild"])
            self.assertEqual(state["status"], "review")
        clear = workflow.split("- name: Clear completed machine replay intents", 1)[1]
        clear = clear.split("- name:", 1)[0]
        self.assertIn("steps.machine.outcome == 'success'", clear)
        self.assertIn("steps.save_results.outcome == 'success'", clear)

    def test_queued_run_starts_from_latest_main(self):
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        checkout = workflow.split("- uses: actions/checkout@v7", 1)[1]
        checkout = checkout.split("- uses: actions/setup-python@v7", 1)[0]
        self.assertIn("ref: main", checkout)
        self.assertIn("git fetch --no-tags origin main", checkout)
        self.assertIn("git merge --ff-only origin/main", checkout)

    def test_conflicting_save_aborts_each_rebase_and_preserves_state(self):
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        step = workflow.split("- name: Save results", 1)[1]
        step = step.split("- name: Schedule snapshot follow-up", 1)[0]
        script = textwrap.dedent(step.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)

            def git(*args):
                return subprocess.run(
                    ["git", *args], cwd=repo, check=True, capture_output=True, text=True,
                )

            git("init", "-q", "-b", "main")
            git("config", "user.name", "test")
            git("config", "user.email", "test@example.invalid")
            for name in ("site/data/placeholder", "site/index.html", "site/draws.xml",
                         "work/ee_model/placeholder", "work/hist/placeholder",
                         "work/pipeline/machine_state.json", "work/sandbox/data/placeholder",
                         "work/bt3/placeholder", "work/nov22/placeholder"):
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"status":"base"}\n')
            git("add", ".")
            git("commit", "-qm", "base")
            git("checkout", "-qb", "upstream")
            state = repo / "work/pipeline/machine_state.json"
            state.write_text('{"status":"upstream"}\n')
            git("commit", "-qam", "upstream")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            git("checkout", "-q", "main")
            state.write_text('{"status":"ok"}\n')
            result = subprocess.run(
                ["bash", "-e", "-c", """
                    git() {
                      case "$1" in
                        fetch) return 0 ;;
                        push) echo unexpected-push; return 0 ;;
                        *) command git "$@" ;;
                      esac
                    }
                    sleep() { :; }
                """ + script],
                cwd=repo, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((result.stdout + result.stderr).count("CONFLICT (content)"), 3)
            self.assertNotIn("unexpected-push", result.stdout)
            self.assertEqual(json.loads(state.read_text()), {"status": "ok"})
            self.assertEqual(git("diff", "--name-only", "--diff-filter=U").stdout, "")
            self.assertEqual(git("status", "--porcelain").stdout, "")
            self.assertFalse((repo / ".git/rebase-merge").exists())
            self.assertFalse((repo / ".git/rebase-apply").exists())

    def test_save_keeps_the_quick_rounds_public_files_when_only_they_clash(self):
        """round-quick.yml publishes a new round while a long run works; the long run's save keeps main's newer public files."""
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        step = workflow.split("- name: Save results", 1)[1]
        step = step.split("- name: Schedule snapshot follow-up", 1)[0]
        script = textwrap.dedent(step.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)

            def git(*args):
                return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

            git("init", "-q", "-b", "main")
            git("config", "user.name", "test")
            git("config", "user.email", "test@example.invalid")
            for name in ("site/data/rounds.json", "site/data/meta.json", "site/data/forecasts.json", "site/index.html",
                         "site/draws.xml", "work/pipeline/machine_state.json", "work/ee_model/placeholder", "work/hist/placeholder",
                         "work/sandbox/data/placeholder", "work/bt3/placeholder", "work/nov22/placeholder"):
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('{"v":"base"}\n')
            git("add", ".")
            git("commit", "-qm", "base")
            git("checkout", "-qb", "upstream")
            for name in ("site/data/rounds.json", "site/data/meta.json", "site/index.html"):
                (repo / name).write_text('{"v":"quick"}\n')
            git("commit", "-qam", "quick round")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            git("checkout", "-q", "main")
            for name in ("site/data/meta.json", "site/data/forecasts.json", "work/pipeline/machine_state.json"):
                (repo / name).write_text('{"v":"long"}\n')
            result = subprocess.run(
                ["bash", "-e", "-c", """
                    git() {
                      case "$1" in
                        fetch) return 0 ;;
                        push) echo pushed; return 0 ;;
                        *) command git "$@" ;;
                      esac
                    }
                    sleep() { :; }
                """ + script],
                cwd=repo, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("pushed", result.stdout)
            read = lambda name: json.loads((repo / name).read_text())["v"]
            self.assertEqual([read(n) for n in ("site/data/rounds.json", "site/data/meta.json", "site/data/forecasts.json",
                                                "work/pipeline/machine_state.json")], ["quick", "quick", "long", "long"])
            self.assertEqual(git("status", "--porcelain").stdout, "")
            self.assertFalse((repo / ".git/rebase-merge").exists())

    def test_unhealthy_state_check_runs_before_failure_alert(self):
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        health_check = workflow.index("- name: Fail when machine state is not healthy")
        alert = workflow.index("- name: Alert if something needs a look")
        self.assertLess(health_check, alert)
        alert_step = workflow[alert:]
        self.assertIn("if: always()", alert_step)
        self.assertIn('"${{ job.status }}" != "success"', alert_step)

    def test_method_event_notice_does_not_claim_automatic_rollback(self):
        workflow = (ROOT / ".github/workflows/machine.yml").read_text()
        notice = workflow.split("- name: Alert if the machine switched a forecast method", 1)[1]
        notice = notice.split("- name: Alert if the weekly re-test", 1)[0]
        self.assertIn("Automatic promotion and rollback are paused", notice)
        self.assertNotIn("reverts automatically", notice)


class WeightApprovalTests(unittest.TestCase):
    def test_learned_weights_are_only_a_proposal(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "pipeline").mkdir()
            (work / "ee_model/live").mkdir(parents=True)
            for name in ("learn_weights.py", "scoring_comparability.py", "approved_model_weights.json", "machine_state.json"):
                shutil.copy(WORK / "pipeline" / name, work / "pipeline")
            state_path = work / "pipeline/machine_state.json"
            original = state_path.read_bytes()
            (work / "ee_model/live/accuracy_all.csv").write_text(
                "type,date,error,source,round,size,size_used,scenario\n"
                "Healthcare,2026-11-20,1,hc_model,1,1000,1000,\n"
                "Healthcare,2026-11-20,20,pool simulation,1,1000,1000,\n"
                "Healthcare,2026-11-21,1,hc_model,2,2000,1000,\n"
                "Healthcare,2026-11-21,20,pool simulation,2,2000,2000,\n"
            )
            result = subprocess.run([sys.executable, "-I", str(work / "pipeline/learn_weights.py")],
                                    env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            proposal = json.loads((work / "pipeline/model_weight_proposal.json").read_text())
            self.assertTrue(proposal["verification_required"])
            self.assertNotEqual(proposal["approved"]["main"], proposal["proposed"]["main"])
            self.assertEqual(proposal["proposed"]["n_scored"], 1)
            self.assertEqual(state_path.read_bytes(), original)

    def test_invalid_approved_weights_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "pipeline").mkdir()
            for name in ("learn_weights.py", "scoring_comparability.py"):
                shutil.copy(WORK / "pipeline" / name, work / "pipeline")
            (work / "pipeline/approved_model_weights.json").write_text(
                '{"Healthcare":{"main":0.8,"sandbox":0.8}}'
            )
            result = subprocess.run([sys.executable, "-I", str(work / "pipeline/learn_weights.py")],
                                    env={**os.environ, "EE_WORK": str(work)}, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must sum to 1", result.stderr)
            self.assertFalse((work / "pipeline/model_weight_proposal.json").exists())


if __name__ == "__main__":
    unittest.main()
