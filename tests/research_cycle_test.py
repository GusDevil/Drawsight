import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from work.model_lab.candidate_attribute_evidence import ATTRIBUTE_SOURCES
from work.model_lab.research_cycle import (
    AGE_SOURCE_ID, ROOT, digest, review_findings, run_cycle, run_stage, summarize_candidate_sources,
)


class ResearchCycleTests(unittest.TestCase):
    def test_stage_rejects_success_without_valid_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            result = run_stage("missing", [sys.executable, "-c", "print('done')"],
                               folder, folder / "result.json")
            self.assertEqual(result["status"], "failed")
            self.assertIn("not created", result["error"])
            self.assertIn("done", (folder / result["log"]).read_text())

    def test_source_failures_are_review_findings(self):
        sources = {
            "sources": [
                {"id": "draws", "status": "unavailable"},
                {"id": "policy", "status": "changed"},
            ],
            "known_coverage_gaps": ["Other provinces not covered"],
        }
        findings = review_findings(None, None, sources)
        self.assertIn("draws", next(f["sources"] for f in findings if f.get("sources") == ["draws"]))
        self.assertIn("source_review", {f["kind"] for f in findings})
        self.assertIn("evidence_gap", {f["kind"] for f in findings})

    def test_candidate_summaries_follow_verified_capture_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_state = root / "source-state"
            snapshot_dir = source_state / "snapshots"
            snapshot_dir.mkdir(parents=True)
            data = {
                AGE_SOURCE_ID: b"age data",
                "ircc_candidates_catalog": b"catalog data",
                "ircc_candidates_canadian_education_csv": b"education data",
            }
            hashes = {}
            for source_id, contents in data.items():
                hashes[source_id] = hashlib.sha256(contents).hexdigest()
                (snapshot_dir / hashes[source_id]).write_bytes(contents)
            source_report = {
                "sources": [
                    {"id": AGE_SOURCE_ID, "status": "baseline", "sha256": hashes[AGE_SOURCE_ID]},
                    {"id": "ircc_candidates_catalog", "status": "unchanged",
                     "sha256": hashes["ircc_candidates_catalog"]},
                    {"id": "ircc_candidates_canadian_education_csv", "status": "changed",
                     "sha256": hashes["ircc_candidates_canadian_education_csv"]},
                    {"id": "ircc_candidates_foreign_education_csv", "status": "unavailable"},
                ],
            }
            (root / "sources.json").write_text(json.dumps(source_report), encoding="utf-8")
            observation_dir = source_state / "observations"
            observation_dir.mkdir()
            (observation_dir / f"{'1' * 32}.json").write_text(
                json.dumps({"sources": [{"id": AGE_SOURCE_ID, "status": "baseline"}]}), encoding="utf-8",
            )
            (observation_dir / f"{'2' * 32}.json").write_text(json.dumps(source_report), encoding="utf-8")
            commands = []

            def fake_stage(name, command, folder, artifact=None):
                commands.append((name, command))
                capture = Path(command[command.index("--source-dir") + 1])
                self.assertEqual(len(list((capture / "observations").glob("*.json"))), 1)
                artifact.write_text(json.dumps({"source": name}), encoding="utf-8")
                return {"status": "ok", "artifact": artifact.name, "artifact_sha256": digest(artifact),
                        "log": f"{name}.log"}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                stage, report = summarize_candidate_sources(source_state, source_report, root, sys.executable)

            self.assertEqual(stage["status"], "degraded")
            self.assertEqual(report["sources"][AGE_SOURCE_ID]["status"], "ok")
            self.assertEqual(report["sources"]["ircc_candidates_canadian_education_csv"]["status"], "ok")
            self.assertEqual(report["sources"]["ircc_candidates_foreign_education_csv"]["status"], "unavailable")
            self.assertEqual(len(commands), 2)
            age_command = next(command for name, command in commands if name == f"candidate_{AGE_SOURCE_ID}")
            self.assertIn("--age-sha256", age_command)
            attribute_command = next(command for name, command in commands
                                     if name == "candidate_ircc_candidates_canadian_education_csv")
            self.assertIn("--source-id", attribute_command)
            self.assertIn(hashes["ircc_candidates_canadian_education_csv"], attribute_command)

    def test_candidate_age_summary_is_blocked_without_catalog_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_state = root / "source-state"
            snapshot_dir = source_state / "snapshots"
            snapshot_dir.mkdir(parents=True)
            age_data = b"age data"
            age_hash = hashlib.sha256(age_data).hexdigest()
            (snapshot_dir / age_hash).write_bytes(age_data)
            source_report = {"sources": [
                {"id": AGE_SOURCE_ID, "status": "baseline", "sha256": age_hash},
                {"id": "ircc_candidates_catalog", "status": "unavailable"},
            ]}
            (root / "sources.json").write_text(json.dumps(source_report), encoding="utf-8")
            with patch("work.model_lab.research_cycle.run_stage") as run:
                stage, report = summarize_candidate_sources(source_state, source_report, root, sys.executable)
            self.assertEqual(stage["status"], "degraded")
            self.assertEqual(report["sources"][AGE_SOURCE_ID]["status"], "blocked")
            run.assert_not_called()

    def test_candidate_evidence_gaps_are_included_in_review_findings(self):
        findings = review_findings(None, None, None, candidate_attributes={
            "sources": {
                "available_source": {"status": "ok"},
                "missing_source": {"status": "unavailable"},
            },
        })
        candidate_finding = next(item for item in findings if item["kind"] == "candidate_attribute_evidence")
        self.assertEqual(candidate_finding["analyzed_sources"], ["available_source"])
        self.assertEqual(candidate_finding["coverage_gaps"], ["missing_source"])

    def test_candidate_summary_uses_current_capture_not_accumulated_history(self):
        source_id = "ircc_candidates_canadian_education_csv"
        source = ATTRIBUTE_SOURCES[source_id]
        header = b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_INVITATION_CATEGORY\tEN_CANADIAN_EDUCATION_LEVEL\tTOTAL\n"
        old_data = header + b"2025\tOntario\tCEC\tBachelor\t90\n"
        current_data = header + b"2025\tOntario\tCEC\tBachelor\t100\n"
        old_hash = hashlib.sha256(old_data).hexdigest()
        current_hash = hashlib.sha256(current_data).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_state = root / "source-state"
            snapshot_dir = source_state / "snapshots"
            observation_dir = source_state / "observations"
            snapshot_dir.mkdir(parents=True)
            observation_dir.mkdir()
            (snapshot_dir / old_hash).write_bytes(old_data)
            (snapshot_dir / current_hash).write_bytes(current_data)
            old_row = {**source, "status": "baseline", "sha256": old_hash,
                       "observed_at": "2026-12-11T20:00:00+00:00"}
            current_row = {**source, "status": "changed", "sha256": current_hash,
                           "observed_at": "2026-12-12T20:00:00+00:00"}
            (observation_dir / f"{'3' * 32}.json").write_text(
                json.dumps({"sources": [old_row]}), encoding="utf-8",
            )
            (observation_dir / f"{'4' * 32}.json").write_text(
                json.dumps({"sources": [current_row]}), encoding="utf-8",
            )
            cycle_dir = root / "cycle"
            cycle_dir.mkdir()
            source_report = {"sources": [current_row]}
            (cycle_dir / "sources.json").write_text(json.dumps(source_report), encoding="utf-8")

            stage, report = summarize_candidate_sources(source_state, source_report, cycle_dir, sys.executable)

            self.assertEqual(stage["status"], "degraded")
            outcome = report["sources"][source_id]
            self.assertEqual(outcome["status"], "ok")
            result = json.loads((cycle_dir / outcome["artifact"]).read_text(encoding="utf-8"))
            self.assertEqual(result["source"]["sha256"], current_hash)
            self.assertEqual(result["groups"][0]["published_numeric_sum"], 100)

    def test_reconciliation_is_explicitly_retrospective(self):
        reconstruction = {
            "seed": 7, "snapshots": [{
                "as_of": "2026-01-01", "actual_total": 10, "before_total": 8, "after_total": 10,
                "bands": [{"actual": 10, "before": 8, "after": 10}],
            }],
        }
        findings = review_findings(None, None, None, reconstruction)
        row = next(f for f in findings if f["kind"] == "retrospective_reconciliation")
        self.assertEqual(row["before_mean_band_absolute_error"], 2)
        self.assertEqual(row["after_mean_band_absolute_error"], 0)
        self.assertIn("retrospective", row["detail"])

    def test_offline_cycle_records_dependencies_and_never_promotes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rounds = root / "rounds.csv"
            rounds.write_text("test data", encoding="utf-8")
            history_hash = digest(rounds)
            seen = []

            def fake_stage(name, command, folder, artifact=None):
                seen.append(name)
                report = {"input_sha256": history_hash}
                if name == "pool_bands":
                    report["summaries"] = {"2026-01-01": None}
                elif name == "snapshot_vintage":
                    report.update(targets_checked=1, targets_with_all_inputs_archived=0)
                elif name == "collaboration":
                    report.update(summaries={"2026-01-01": {"overall": None}}, excluded=[])
                elif name == "advancement":
                    report.update(summaries={}, temporal_audit={}, review_status="research_only")
                if artifact:
                    artifact.write_text(json.dumps(report), encoding="utf-8")
                return {"status": "ok", "exit_code": 0}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                folder, report = run_cycle(rounds, root / "cycles", root / "sources", offline=True)
            self.assertEqual(report["status"], "incomplete")
            self.assertEqual(report["stages"]["sources"]["status"], "skipped")
            self.assertEqual(report["stages"]["candidate_attributes"]["status"], "skipped")
            self.assertEqual(report["stages"]["timing"]["status"], "skipped")
            self.assertEqual(report["stages"]["synthetic_evidence"]["status"], "skipped")
            self.assertEqual(report["stages"]["snapshot_vintage"]["status"], "degraded")
            self.assertLess(seen.index("cec_pool"), seen.index("collaboration"))
            self.assertLess(seen.index("collaboration"), seen.index("category_reliability"))
            self.assertLess(seen.index("collaboration"), seen.index("size_challenger"))
            self.assertTrue((folder / "report.json").is_file())
            self.assertTrue(any("never deploy" in rule for rule in report["guardrails"]))

    def test_synthetic_evidence_depends_on_successful_reconstruction(self):
        rounds = ROOT / "work/ee_model/data/ircc_rounds.csv"
        history_hash = digest(rounds)
        for reconstruction_succeeds in (True, False):
            with self.subTest(reconstruction_succeeds=reconstruction_succeeds), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                seen = []

                def fake_stage(name, command, folder, artifact=None):
                    seen.append(name)
                    if name == "reconstruction" and not reconstruction_succeeds:
                        return {"status": "failed", "exit_code": 1}
                    report = {"input_sha256": history_hash}
                    if name == "pool_bands":
                        report["summaries"] = {}
                    elif name == "snapshot_vintage":
                        report.update(targets_checked=1, targets_with_all_inputs_archived=0)
                    elif name == "collaboration":
                        report.update(summaries={}, excluded=[])
                    elif name == "advancement":
                        report.update(summaries={}, temporal_audit={}, review_status="research_only")
                    elif name == "reconstruction":
                        report.update(seed=7, snapshots=[])
                    if artifact:
                        artifact.parent.mkdir(parents=True, exist_ok=True)
                        artifact.write_text(json.dumps(report), encoding="utf-8")
                    return {"status": "ok", "exit_code": 0}

                with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                    _, report = run_cycle(rounds, root / "cycles", root / "sources", offline=True,
                                          reconstruct_as_of="2026-12-12")
                if reconstruction_succeeds:
                    self.assertEqual(report["stages"]["synthetic_evidence"]["status"], "ok")
                    self.assertLess(seen.index("reconstruction"), seen.index("synthetic_evidence"))
                else:
                    self.assertEqual(report["stages"]["synthetic_evidence"]["status"], "blocked")
                    self.assertNotIn("synthetic_evidence", seen)

    def test_failed_cec_stage_blocks_collaboration_but_keeps_other_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rounds = root / "rounds.csv"
            rounds.write_text("history", encoding="utf-8")
            history_hash = digest(rounds)

            def fake_stage(name, command, folder, artifact=None):
                if name == "cec_pool":
                    return {"status": "failed", "exit_code": 1}
                value = {"input_sha256": history_hash}
                if name == "pool_bands":
                    value["summaries"] = {"2026-01-01": None}
                elif name == "snapshot_vintage":
                    value.update(targets_checked=1, targets_with_all_inputs_archived=0)
                if artifact:
                    artifact.write_text(json.dumps(value), encoding="utf-8")
                return {"status": "ok", "exit_code": 0}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                _, report = run_cycle(rounds, root / "cycles", root / "sources", offline=True)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["stages"]["collaboration"]["status"], "blocked")
            self.assertEqual(report["stages"]["category_reliability"]["status"], "blocked")
            self.assertEqual(report["stages"]["size_challenger"]["status"], "blocked")
            self.assertEqual(report["stages"]["pool_bands"]["status"], "ok")

    def test_optional_third_party_archive_is_separate_from_official_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rounds = root / "rounds.csv"
            rounds.write_text("history", encoding="utf-8")
            history_hash = digest(rounds)
            commands = {}

            def fake_stage(name, command, folder, artifact=None):
                commands[name] = command
                value = {"input_sha256": history_hash}
                if name == "pool_bands":
                    value["summaries"] = {}
                elif name == "snapshot_vintage":
                    value.update(targets_checked=1, targets_with_all_inputs_archived=0)
                elif name == "collaboration":
                    value.update(summaries={}, excluded=[])
                elif name == "advancement":
                    value.update(summaries={}, temporal_audit={}, review_status="research_only")
                if artifact:
                    artifact.write_text(json.dumps(value), encoding="utf-8")
                return {"status": "ok", "exit_code": 0}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                _, report = run_cycle(rounds, root / "cycles", root / "sources", offline=True,
                                      third_party_archive=root / "archive")
            self.assertEqual(report["stages"]["third_party_vintage"]["status"], "ok")
            self.assertEqual(report["stages"]["snapshot_vintage"]["status"], "degraded")
            self.assertIn(str((root / "archive").resolve()), commands["third_party_vintage"])
            self.assertEqual(report["status"], "incomplete")

    def test_unavailable_official_source_marks_cycle_incomplete(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rounds = root / "rounds.csv"
            rounds.write_text("history", encoding="utf-8")
            history_hash = digest(rounds)

            def fake_stage(name, command, folder, artifact=None):
                if name == "sources":
                    source_report = {
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "sources": [{"id": "ircc", "status": "unavailable"}],
                        "known_coverage_gaps": ["Not exhaustive"],
                    }
                    (Path(command[-1]) / "latest_report.json").write_text(json.dumps(source_report))
                    return {"status": "failed", "exit_code": 1, "started_at": "2025-01-01T00:00:00+00:00"}
                value = {"input_sha256": history_hash}
                if name == "research_references":
                    value = {"sources": [], "coverage_gaps": []}
                elif name == "pool_bands":
                    value["summaries"] = {"2026-01-01": None}
                elif name == "snapshot_vintage":
                    value.update(targets_checked=1, targets_with_all_inputs_archived=0)
                if name == "collaboration":
                    value.update(summaries={"2026-01-01": {"overall": None}}, excluded=[],
                                 latest_input_date="2026-01-01")
                if name == "advancement":
                    value.update(summaries={}, temporal_audit={}, review_status="research_only")
                if artifact:
                    artifact.write_text(json.dumps(value), encoding="utf-8")
                return {"status": "ok", "exit_code": 0}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                folder, report = run_cycle(rounds, root / "cycles", root / "sources")
            self.assertEqual(report["status"], "incomplete")
            self.assertEqual(report["stages"]["sources"]["status"], "degraded")
            self.assertEqual(report["stages"]["candidate_attributes"]["status"], "degraded")
            self.assertTrue((folder / "sources.json").exists())
            self.assertIn("ircc", next(f["sources"] for f in report["findings"] if f.get("sources")))

    def test_changing_history_during_run_invalidates_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rounds = root / "rounds.csv"
            rounds.write_text("before", encoding="utf-8")
            history_hash = digest(rounds)

            def fake_stage(name, command, folder, artifact=None):
                value = {"input_sha256": history_hash}
                if name == "pool_bands":
                    value["summaries"] = {"2026-01-01": None}
                    rounds.write_text("changed", encoding="utf-8")
                if name == "snapshot_vintage":
                    value.update(targets_checked=1, targets_with_all_inputs_archived=0)
                if name == "collaboration":
                    value.update(summaries={"2026-01-01": {"overall": None}}, excluded=[])
                if name == "advancement":
                    value.update(summaries={}, temporal_audit={}, review_status="research_only")
                if artifact:
                    artifact.write_text(json.dumps(value), encoding="utf-8")
                return {"status": "ok", "exit_code": 0}

            with patch("work.model_lab.research_cycle.run_stage", side_effect=fake_stage):
                _, report = run_cycle(rounds, root / "cycles", root / "sources", offline=True)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["stages"]["input_integrity"]["status"], "failed")
            self.assertNotIn("pool_comparison", {f["kind"] for f in report["findings"]})


if __name__ == "__main__":
    unittest.main()
