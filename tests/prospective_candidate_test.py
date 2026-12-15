import copy
import hashlib
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from work.model_lab.frozen_forecast_archive import FILES
from work.model_lab.prospective_candidate import (
    predict, run, verify_forecast_snapshot, verify_round_history, verify_source_snapshot,
)
from work.model_lab.source_monitor import SOURCES, check_sources, save_observation


class ProspectiveCandidateTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 12, 18, tzinfo=timezone.utc)
        self.rounds = [
            {"round": str(i + 1), "date": date(2026, 1, 1) + timedelta(days=14 * i),
             "type": "CEC", "size": 2000, "cutoff": 500 + i}
            for i in range(12)
        ]
        self.site = {
            "made_at": "2026-12-12T12:00",
            "types": {
                "CEC": {"next": {"source": "sandbox", "rows": [
                    {"size": 2000, "cutoff": 520, "low": 510, "high": 530},
                    {"size": 3000, "cutoff": 510, "low": 500, "high": 520},
                ]}},
                "Unknown": {"next": None},
            },
        }

    def test_pairs_same_forecast_with_all_sizes_and_past_only_intervals(self):
        result = predict(self.rounds, self.site, self.now)
        cec = result["categories"]["CEC"]
        self.assertEqual(len(cec["by_size"]), 2)
        self.assertEqual(cec["by_size"][0]["challenger"], cec["by_size"][1]["challenger"])
        self.assertEqual(cec["by_size"][0]["baseline"], 520)
        self.assertEqual(cec["by_size"][1]["baseline"], 510)
        self.assertEqual(cec["calibration_rounds"], 11)
        self.assertEqual(cec["size_policy"], "log_interpolate_within_grid_v1")
        self.assertIsNotNone(cec["by_size"][0]["challenger_low"])
        self.assertIn("Unknown", result["excluded"])

    def test_only_verified_mean_of_past_cutoffs_is_size_independent(self):
        site = copy.deepcopy(self.site)
        site["types"]["CEC"]["next"] = {
            "source": "mean_last3",
            "rows": [{"size": 2000, "cutoff": 510, "low": 500, "high": 520}],
        }
        result = predict(self.rounds, site, self.now)
        self.assertEqual(result["categories"]["CEC"]["size_policy"], "mean_last3_size_independent_v1")
        site["types"]["CEC"]["next"]["rows"][0]["cutoff"] = 509
        result = predict(self.rounds, site, self.now)
        self.assertEqual(result["categories"]["CEC"]["size_policy"], "log_interpolate_within_grid_v1")

    def test_same_day_and_future_rounds_are_rejected(self):
        for day in (self.now.date(), self.now.date() + timedelta(days=1)):
            rounds = self.rounds + [{"round": "99", "date": day, "type": "CEC", "size": 2000, "cutoff": 550}]
            with self.assertRaisesRegex(ValueError, "same-day or future"):
                predict(rounds, self.site, self.now)

    def test_rejects_stale_or_ambiguous_site_time(self):
        for stamp in ("2026-12-10T12:00", "2026-11-01T01:30"):
            site = copy.deepcopy(self.site)
            site["made_at"] = stamp
            with self.assertRaises(ValueError):
                predict(self.rounds, site, self.now)

    def test_precise_site_time_requires_timezone_and_is_used(self):
        site = copy.deepcopy(self.site)
        site["generated_at_utc"] = "2026-12-12T17:00:45+00:00"
        result = predict(self.rounds, site, self.now)
        self.assertEqual(result["site_generated_at"], "2026-12-12T17:00:45+00:00")
        site["generated_at_utc"] = "2026-12-12T17:00:45"
        with self.assertRaisesRegex(ValueError, "must include a timezone"):
            predict(self.rounds, site, self.now)

    def test_rejects_duplicate_size_or_invalid_baseline_interval(self):
        site = copy.deepcopy(self.site)
        site["types"]["CEC"]["next"]["rows"].append(site["types"]["CEC"]["next"]["rows"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            predict(self.rounds, site, self.now)
        site = copy.deepcopy(self.site)
        site["types"]["CEC"]["next"]["rows"][0]["low"] = 521
        with self.assertRaisesRegex(ValueError, "Invalid"):
            predict(self.rounds, site, self.now)

    def test_checks_every_archived_input_and_source_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = []
            for name in FILES:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                data = name.encode()
                path.write_bytes(data)
                entries.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
            manifest = {
                "schema_version": 1, "files": entries, "source_revision": "a" * 40,
                "official_evidence_manifest_sha256": "b" * 64,
                "run_id": "123", "attempt": "1",
                "official_evidence_prefix": "official-source-evidence/machine/123-1/",
            }
            manifest_bytes = json.dumps(manifest).encode()
            (root / "manifest.json").write_bytes(manifest_bytes)
            manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
            self.assertEqual(verify_forecast_snapshot(root, manifest_hash), manifest)
            (root / FILES[0]).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash or size"):
                verify_forecast_snapshot(root, manifest_hash)

            manifest["official_evidence_manifest_sha256"] = None
            data = json.dumps(manifest).encode()
            (root / "manifest.json").write_bytes(data)
            (root / FILES[0]).write_bytes(FILES[0].encode())
            with self.assertRaisesRegex(ValueError, "linked official-source"):
                verify_forecast_snapshot(root, hashlib.sha256(data).hexdigest())

    def test_round_reconciliation_distinguishes_suffixes_and_rejects_mismatch(self):
        official = [
            {"drawNumber": "91a", "drawDate": "2018-05-30", "drawName": "Federal Skilled Trades",
             "drawSize": "500", "drawCRS": "288"},
            {"drawNumber": "91b", "drawDate": "2018-05-30", "drawName": "Provincial Nominee Program",
             "drawSize": "200", "drawCRS": "902"},
        ]
        rounds = [
            {"round": "91", "date": date(2018, 5, 30), "type": "FST", "size": 500, "cutoff": 288},
            {"round": "91", "date": date(2018, 5, 30), "type": "PNP", "size": 200, "cutoff": 902},
        ]
        verify_round_history(rounds, official)
        rounds[0]["cutoff"] = 289
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify_round_history(rounds, official)

    def test_checks_linked_official_source_and_rejects_corruption(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = next(s for s in SOURCES if s["id"] == "ircc_rounds_complete")
            raw = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01"}]}'
            rows, _, blobs = check_sources([source], {}, "2026-01-02T00:00:00+00:00", lambda _: raw)
            (root / "snapshots").mkdir()
            for sha, content in blobs.items():
                (root / "snapshots" / sha).write_bytes(content)
            save_observation(root, {"sources": rows})
            entries = []
            for folder in ("observations", "snapshots"):
                for path in (root / folder).glob("*"):
                    data = path.read_bytes()
                    entries.append({"path": path.relative_to(root).as_posix(), "bytes": len(data),
                                    "sha256": hashlib.sha256(data).hexdigest()})
            manifest = {"schema_version": 1, "kind": "machine", "run_id": "123", "attempt": "1",
                        "files": entries}
            data = json.dumps(manifest).encode()
            (root / "manifest.json").write_bytes(data)
            expected = hashlib.sha256(data).hexdigest()
            _, feed = verify_source_snapshot(root, expected, "123", "1")
            self.assertEqual(feed[0]["drawNumber"], "1")
            (root / entries[0]["path"]).write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError, "hash or size"):
                verify_source_snapshot(root, expected, "123", "1")

    def test_builds_paired_candidate_from_linked_archives(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source_dir, forecast_dir = root / "source", root / "forecast"
            source_dir.mkdir()
            forecast_dir.mkdir()
            official = {"rounds": [
                {"drawNumber": "1", "drawDate": "2026-01-01", "drawName": "Canadian Experience Class",
                 "drawSize": "2,000", "drawCRS": "500"},
                {"drawNumber": "2", "drawDate": "2026-01-15", "drawName": "Canadian Experience Class",
                 "drawSize": "3,000", "drawCRS": "510"},
            ]}
            source = next(s for s in SOURCES if s["id"] == "ircc_rounds_complete")
            rows, _, blobs = check_sources(
                [source], {}, "2026-12-12T16:00:00+00:00", lambda _: json.dumps(official).encode())
            rows[0]["observed_at"] = "2026-12-12T16:00:30+00:00"
            (source_dir / "snapshots").mkdir()
            for sha, content in blobs.items():
                (source_dir / "snapshots" / sha).write_bytes(content)
            save_observation(source_dir, {"sources": rows})

            def entries(folder, paths):
                result = []
                for path in paths:
                    data = path.read_bytes()
                    result.append({"path": path.relative_to(folder).as_posix(), "bytes": len(data),
                                   "sha256": hashlib.sha256(data).hexdigest()})
                return result

            paths = [p for d in ("observations", "snapshots") for p in (source_dir / d).glob("*")]
            source_manifest = {"schema_version": 1, "kind": "machine", "run_id": "123", "attempt": "1",
                               "files": entries(source_dir, paths)}
            source_bytes = json.dumps(source_manifest).encode()
            (source_dir / "manifest.json").write_bytes(source_bytes)
            for name in FILES:
                path = forecast_dir / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
            (forecast_dir / "work/ee_model/data/ircc_rounds.csv").write_text(
                "round,date,type,itas,crs\n1,2026-01-01,CEC,2000,500\n2,2026-01-15,CEC,3000,510\n")
            (forecast_dir / "site/data/forecasts.json").write_text(json.dumps(self.site))
            forecast_manifest = {
                "schema_version": 1, "run_id": "123", "attempt": "1", "source_revision": "a" * 40,
                "recorded_at": "2026-12-12T17:30:00+00:00",
                "official_evidence_prefix": "official-source-evidence/machine/123-1/",
                "official_evidence_manifest_sha256": hashlib.sha256(source_bytes).hexdigest(),
                "files": entries(forecast_dir, [forecast_dir / name for name in FILES]),
            }
            forecast_bytes = json.dumps(forecast_manifest).encode()
            (forecast_dir / "manifest.json").write_bytes(forecast_bytes)
            result = run(forecast_dir, source_dir, hashlib.sha256(forecast_bytes).hexdigest(), self.now)
            self.assertEqual(result["categories"]["CEC"]["by_size"][0]["challenger"], 510)
            self.assertEqual(result["forecast_archive"]["run_id"], "123")

            site = copy.deepcopy(self.site)
            site["made_at"] = "2026-12-12T11:00"
            site["generated_at_utc"] = "2026-12-12T16:00:45+00:00"
            site_path = forecast_dir / "site/data/forecasts.json"

            def save_forecast():
                site_path.write_text(json.dumps(site))
                forecast_manifest["files"] = entries(forecast_dir, [forecast_dir / name for name in FILES])
                data = json.dumps(forecast_manifest).encode()
                (forecast_dir / "manifest.json").write_bytes(data)
                return hashlib.sha256(data).hexdigest()

            result = run(forecast_dir, source_dir, save_forecast(), self.now)
            self.assertEqual(result["site_generated_at"], "2026-12-12T16:00:45+00:00")
            del site["generated_at_utc"]
            with self.assertRaisesRegex(ValueError, "out of order"):
                run(forecast_dir, source_dir, save_forecast(), self.now)


if __name__ == "__main__":
    unittest.main()
