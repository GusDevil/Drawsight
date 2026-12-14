import hashlib
import http.client
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from work.model_lab.source_monitor import SOURCES, check_sources, fetch, save_observation, validate_content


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

    def test_candidate_age_data_requires_expected_tabular_rows(self):
        source = {"format": "ircc_candidates_age_csv"}
        header = b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_INVITATION_CATEGORY\tEN_AGE\tTOTAL\n"
        validate_content(source, header + b"2025\tOntario\tCanadian Experience Class\t19 to 29 years old\t--\n")
        for data in (header, b"<html>not data</html>", header + b"2025\tOntario\tCEC\t19 to 29\tbad\n"):
            with self.assertRaises(ValueError):
                validate_content(source, data)

    def test_candidate_attribute_data_requires_expected_tabular_rows(self):
        source = {"format": "ircc_candidates_attribute_csv", "attribute": "EN_OCCUPATION"}
        header = b"EN_YEAR\tEN_PROVINCE_TERRITORY\tEN_OCCUPATION\tTOTAL\n"
        validate_content(source, header + b"2025\tOntario\t1234 Example occupation\t5\n")
        for data in (
            header,
            b"<html>not data</html>",
            b"EN_YEAR\tEN_PROVINCE_TERRITORY\tTOTAL\n2025\tOntario\t5\n",
            header + b"2025\tOntario\t\t5\n",
            header + b"2025\tOntario\t1234 Example occupation\tbad\n",
        ):
            with self.assertRaises(ValueError):
                validate_content(source, data)

    def test_candidate_calibration_sources_match_official_catalog_urls(self):
        sources = {source["id"]: source for source in SOURCES}
        expected = {
            "ircc_candidates_canadian_education_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-CdnEduLvl.csv",
                 "EN_CANADIAN_EDUCATION_LEVEL"),
            "ircc_candidates_foreign_education_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-FrnEduLvl.csv",
                 "EN_FOREIGN_EDUCATION_LEVEL"),
            "ircc_candidates_ita_score_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-ITA_score.csv",
                 "EN_ITA_SCORE"),
            "ircc_candidates_occupation_cec_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_CEC.csv",
                 "EN_OCCUPATION"),
            "ircc_candidates_occupation_fsw_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_FSW.csv",
                 "EN_OCCUPATION"),
            "ircc_candidates_occupation_fst_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_FST.csv",
                 "EN_OCCUPATION"),
            "ircc_candidates_occupation_pnp_csv":
                ("https://www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_candidates-Occ_PNP.csv",
                 "EN_OCCUPATION"),
        }
        for source_id, (url, attribute) in expected.items():
            with self.subTest(source_id=source_id):
                self.assertEqual(sources[source_id]["url"], url)
                self.assertEqual(sources[source_id]["format"], "ircc_candidates_attribute_csv")
                self.assertEqual(sources[source_id]["attribute"], attribute)
                header = f"EN_YEAR\tEN_PROVINCE_TERRITORY\t{attribute}\tTOTAL\n"
                row = f"2025\tOntario\tSample attribute\t5\n"
                validate_content(sources[source_id], (header + row).encode())

    def test_candidate_catalog_requires_matching_successful_dataset(self):
        source = {"format": "ircc_candidates_catalog"}
        validate_content(source, b'{"success":true,"result":{"id":"593e9165-c6ce-4f9b-b519-03d315f92cd4"}}')
        for data in (b"[]", b'{"success":false}', b'{"success":true,"result":{"id":"other"}}'):
            with self.assertRaises(ValueError):
                validate_content(source, data)

    def test_ati_index_rejects_unrelated_or_challenge_pages(self):
        source = {"format": "canada_ati_index"}
        validate_content(source, b'<html><title>ATI</title><a href="/en/search/ati">Search</a></html>')
        for data in (b"<html><title>Other</title></html>",
                     b'<html><title>Access Denied</title><a href="/en/search/ati"></a></html>'):
            with self.assertRaises(ValueError):
                validate_content(source, data)

    def test_ati_datastore_requires_the_expected_bilingual_published_record(self):
        source = {"format": "canada_ati_datastore"}
        payload = {
            "success": True,
            "result": {
                "resource_id": "19383ca2-b01a-487d-88f7-e1ffbc7d39c2",
                "fields": [{"id": name} for name in
                           ("year", "month", "request_number", "summary_en", "summary_fr")],
                "records": [{
                    "year": 2026, "month": 12, "request_number": "A-2026-001",
                    "summary_en": "Published summary", "summary_fr": "Sommaire publié",
                }],
            },
        }
        validate_content(source, json.dumps(payload).encode())
        for mutate in (
            lambda value: value.update(success=False),
            lambda value: value["result"].update(resource_id="wrong"),
            lambda value: value["result"].update(records=[]),
            lambda value: value["result"]["records"][0].update(summary_fr=""),
        ):
            invalid = json.loads(json.dumps(payload))
            mutate(invalid)
            with self.assertRaises(ValueError):
                validate_content(source, json.dumps(invalid).encode())

    def test_fetch_retries_transient_connection_reset(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b"<html><title>ATI</title></html>"
        opener = mock.MagicMock()
        opener.open.side_effect = [http.client.RemoteDisconnected("connection reset"), response]
        url = "https://open.canada.ca/en/search/ati"
        with mock.patch("urllib.request.build_opener", return_value=opener), \
             mock.patch("work.model_lab.source_monitor.time.sleep") as sleep:
            self.assertEqual(fetch(url), b"<html><title>ATI</title></html>")
        self.assertEqual(opener.open.call_count, 2)
        sleep.assert_called_once_with(0.5)

    def test_fetch_stops_after_bounded_transient_connection_retries(self):
        opener = mock.MagicMock()
        opener.open.side_effect = http.client.RemoteDisconnected("connection reset")
        with mock.patch("urllib.request.build_opener", return_value=opener), \
             mock.patch("work.model_lab.source_monitor.time.sleep") as sleep:
            with self.assertRaises(http.client.RemoteDisconnected):
                fetch("https://open.canada.ca/en/search/ati")
        self.assertEqual(opener.open.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [0.5, 1.0])

    def test_statcan_metadata_requires_successful_wds_response(self):
        source = {"format": "statcan_wds_metadata"}
        validate_content(source, b'{"status":"SUCCESS","object":{"productId":98100316}}')
        validate_content(source, b'[{"status":"SUCCESS","object":{"productId":98100316}}]')
        with self.assertRaisesRegex(ValueError, "did not succeed"):
            validate_content(source, b'{"status":"FAILURE","object":null}')

    def test_statcan_wds_metadata_uses_post_with_valid_product_id(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"status":"SUCCESS","object":{}}'
        opener = mock.MagicMock()
        opener.open.return_value = response
        url = "https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata?productId=98100316"
        with mock.patch("urllib.request.build_opener", return_value=opener):
            self.assertEqual(fetch(url), b'{"status":"SUCCESS","object":{}}')
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), [{"productId": 98100316}])
        with self.assertRaisesRegex(ValueError, "valid product ID"):
            fetch("https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata?productId=bad")

    def test_statcan_wds_bounded_data_requires_successful_response(self):
        source = {"format": "statcan_wds_data"}
        validate_content(source, b'[{"status":"SUCCESS","object":{"vectorId":"1","vectorDataPoint":[{}]}}]')
        with self.assertRaisesRegex(ValueError, "did not succeed"):
            validate_content(source, b'[{"status":"FAILURE","object":null}]')

    def test_statcan_wds_bounded_data_uses_coordinate_and_latest_period(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'[{"status":"SUCCESS","object":{}}]'
        opener = mock.MagicMock()
        opener.open.return_value = response
        url = ("https://www150.statcan.gc.ca/t1/wds/rest/"
               "getDataFromCubePidCoordAndLatestNPeriods"
               "?productId=98100316&coordinate=1.1.1.1.1.1.1&latestN=1")
        with mock.patch("urllib.request.build_opener", return_value=opener):
            self.assertEqual(fetch(url), b'[{"status":"SUCCESS","object":{}}]')
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), [{
            "productId": 98100316,
            "coordinate": "1.1.1.1.1.1.1.0.0.0",
            "latestN": 1,
        }])


if __name__ == "__main__":
    unittest.main()
