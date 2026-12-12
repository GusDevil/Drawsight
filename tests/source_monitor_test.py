import io
import hashlib
import json
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

from work.model_lab.source_monitor import check_sources, fetch, save_observation, validate_content


class SourceMonitorTests(unittest.TestCase):
    def setUp(self):
        self.source = {"id": "rounds", "url": "https://www.canada.ca/feed", "format": "rounds_json", "topic": "draws"}
        self.first = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01"}]}'
        self.second = b'{"rounds":[{"drawNumber":"2","drawDate":"2026-01-02"}]}'

    def test_baseline_unchanged_and_change_preserve_evidence(self):
        rows, state, blobs = check_sources([self.source], {}, "one", lambda url: self.first)
        digest = hashlib.sha256(self.first).hexdigest()
        self.assertEqual(rows[0]["status"], "baseline")
        self.assertIn("observed_at", rows[0])
        self.assertEqual(blobs[digest], self.first)
        rows, state, _ = check_sources([self.source], state, "two", lambda url: self.first)
        self.assertEqual(rows[0]["status"], "unchanged")
        rows, state, blobs = check_sources([self.source], state, "three", lambda url: self.second)
        self.assertEqual(rows[0]["status"], "changed")
        self.assertEqual(rows[0]["previous_sha256"], digest)
        self.assertEqual(state["rounds"]["last_successful_at"], "three")
        self.assertEqual(len(blobs), 1)

    def test_observations_are_retained_separately(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = {"checked_at": "2026-01-01T00:00:00+00:00", "sources": [{"sha256": "abc"}]}
            first = save_observation(root, report)
            second = save_observation(root, report)
            self.assertNotEqual(first, second)
            self.assertEqual(json.loads(first.read_text(encoding="utf-8")), report)
            self.assertEqual(json.loads(second.read_text(encoding="utf-8")), report)

    def test_failure_retains_last_good_state(self):
        _, state, _ = check_sources([self.source], {}, "one", lambda url: self.first)

        def fail(url):
            raise urllib.error.URLError("DNS unavailable")

        rows, after, blobs = check_sources([self.source], state, "two", fail)
        self.assertEqual(rows[0]["status"], "unavailable")
        self.assertEqual(rows[0]["last_successful_at"], "one")
        self.assertEqual(after, state)
        self.assertFalse(blobs)

    def test_invalid_or_error_page_is_not_success(self):
        for data in (b"", b'{"rounds":[]}', b"<html>not json</html>",
                     b'{"rounds":[{"drawNumber":"1","drawDate":123}]}',
                     b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01"},{"drawNumber":"1","drawDate":"2026-01-01"}]}'):
            rows, state, _ = check_sources([self.source], {}, "one", lambda url: data)
            self.assertEqual(rows[0]["status"], "unavailable")
            self.assertEqual(state, {})
        html = {"format": "html"}
        with self.assertRaisesRegex(ValueError, "challenge"):
            validate_content(html, b"<html><title>Access Denied</title></html>")

    def test_round_revisions_additions_and_removals(self):
        first = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01","dd1":"2"},{"drawNumber":"2","drawDate":"2026-01-02"}]}'
        second = b'{"rounds":[{"drawNumber":"1","drawDate":"2026-01-01","dd1":"3"},{"drawNumber":"3","drawDate":"2026-01-03","drawDistributionAsOn":"January 2, 2026"}]}'
        _, state, blobs = check_sources([self.source], {}, "one", lambda url: first)
        rows, _, _ = check_sources([self.source], state, "two", lambda url: second, blobs.__getitem__)
        summary = rows[0]["rounds"]
        self.assertEqual(summary["latest_draw_number"], "3")
        self.assertEqual(summary["latest_draw_snapshot_as_of"], "January 2, 2026")
        self.assertEqual(summary["added_rounds"], ["3"])
        self.assertEqual(summary["removed_rounds"], ["2"])
        self.assertEqual(summary["revised_rounds"], [{"draw_number": "1", "changed_fields": ["dd1"]}])

    def test_corrupt_saved_rounds_do_not_replace_baseline(self):
        _, state, _ = check_sources([self.source], {}, "one", lambda url: self.first)
        rows, after, _ = check_sources([self.source], state, "two", lambda url: self.second, lambda digest: b"bad")
        self.assertEqual(rows[0]["status"], "unavailable")
        self.assertIn("hash mismatch", rows[0]["error"])
        self.assertEqual(after, state)

    def test_letter_suffixed_round_numbers(self):
        data = b'{"rounds":[{"drawNumber":"91b","drawDate":"2018-05-30"},{"drawNumber":"91a","drawDate":"2018-05-30"}]}'
        rows, _, _ = check_sources([self.source], {}, "one", lambda url: data)
        self.assertEqual(rows[0]["status"], "baseline")
        self.assertEqual(rows[0]["rounds"]["latest_draw_number"], "91b")

    def test_atom_feed_rejects_empty_or_invalid_response(self):
        source = {"format": "atom"}
        validate_content(source, b'<feed xmlns="http://www.w3.org/2005/Atom"><entry/></feed>')
        for data in (b"<feed", b'<feed xmlns="http://www.w3.org/2005/Atom"/>', b"<html/>"):
            with self.assertRaises(ValueError):
                validate_content(source, data)

    def test_statcan_archive_requires_expected_csv_and_data_rows(self):
        source = {"format": "statcan_zip_csv"}
        valid = io.BytesIO()
        with zipfile.ZipFile(valid, "w") as archive:
            archive.writestr("table.csv", "REF_DATE,GEO,VALUE\n2021,Canada,12\n")
        validate_content(source, valid.getvalue())

        invalid = io.BytesIO()
        with zipfile.ZipFile(invalid, "w") as archive:
            archive.writestr("table.csv", "heading,other\nno,data\n")
        with self.assertRaisesRegex(ValueError, "expected data columns"):
            validate_content(source, invalid.getvalue())

    def test_statcan_wds_resolves_only_the_official_download_url(self):
        api = b'{"status":"SUCCESS","object":"https://www150.statcan.gc.ca/n1/tbl/csv/98100316-eng.zip"}'
        zipped = io.BytesIO()
        with zipfile.ZipFile(zipped, "w") as archive:
            archive.writestr("98100316.csv", "REF_DATE,GEO,VALUE\n2021,Canada,12\n")

        def response(data):
            item = mock.MagicMock()
            item.__enter__.return_value.read.return_value = data
            return item

        opener = mock.MagicMock()
        opener.open.side_effect = [response(api), response(zipped.getvalue())]
        with mock.patch("urllib.request.build_opener", return_value=opener):
            result = fetch("https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/98100316/en")
        self.assertEqual(result, zipped.getvalue())
        self.assertEqual(opener.open.call_count, 2)

        api = b'{"status":"SUCCESS","object":"https://example.com/table.zip"}'
        opener.open.side_effect = [response(api)]
        with mock.patch("urllib.request.build_opener", return_value=opener):
            with self.assertRaisesRegex(ValueError, "unapproved"):
                fetch("https://www150.statcan.gc.ca/t1/wds/rest/getFullTableDownloadCSV/98100316/en")


if __name__ == "__main__":
    unittest.main()
