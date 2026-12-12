import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from work.model_lab.source_evidence_import import import_evidence
from work.model_lab.source_monitor import SOURCES
from work.pipeline.capture_feed import capture


class ProductionFeedCaptureTests(unittest.TestCase):
    def test_captures_exact_validated_feed_for_archive(self):
        source_monitor = Path(__file__).resolve().parents[1] / "work/model_lab/source_monitor.py"
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            monitor_path = work / "model_lab/source_monitor.py"
            monitor_path.parent.mkdir(parents=True)
            monitor_path.write_bytes(source_monitor.read_bytes())
            feed_url = next(source["url"] for source in SOURCES if source["id"] == "ircc_rounds_complete")
            raw = json.dumps({
                "rounds": [
                    {"drawNumber": str(number), "drawDate": "2026-01-01"}
                    for number in range(1, 102)
                ]
            }).encode()
            evidence = work / "evidence"

            digest = capture(work, evidence, feed_url, raw)

            self.assertEqual(digest, hashlib.sha256(raw).hexdigest())
            self.assertEqual((evidence / "snapshots" / digest).read_bytes(), raw)
            report_path = next((evidence / "observations").glob("*.json"))
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["sources"][0]["sha256"], digest)
            restored = import_evidence(evidence, work / "restored")
            self.assertEqual(restored["files_added"], 2)

    def test_rejects_a_feed_from_an_unapproved_url(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            monitor_path = work / "model_lab/source_monitor.py"
            monitor_path.parent.mkdir(parents=True)
            monitor_path.write_bytes((Path(__file__).resolve().parents[1] / "work/model_lab/source_monitor.py").read_bytes())

            with self.assertRaisesRegex(ValueError, "approved official source"):
                capture(work, work / "evidence", "https://example.com/feed", b'{"rounds":[]}')


if __name__ == "__main__":
    unittest.main()
