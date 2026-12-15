import json
import tempfile
import unittest
from pathlib import Path

from tools.generate_category_pages import CATEGORIES, END, START, update_pages


class CategorySeoGenerationTests(unittest.TestCase):
    def test_generates_latest_public_rounds_without_copying_other_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory)
            for filename, _ in CATEGORIES.values():
                (site / filename).write_text(
                    f"<main><p>Guide for {filename}</p><div id=\"category-results\">{START}loading{END}</div>"
                    f"<p>Next steps for {filename}</p></main>",
                    encoding="utf-8",
                )
            rounds = [
                {"n": 1, "date": "2026-01-01", "type": "CEC", "size": 20, "cutoff": 510,
                 "pool": {"private": "do not copy"}, "name": "<script>ignored</script>"},
                {"n": 2, "date": "2026-02-01", "type": "CEC", "size": None, "cutoff": None},
                *[
                    {"n": n, "date": f"2026-02-{n:02d}", "type": "CEC", "size": n, "cutoff": 500 + n}
                    for n in range(3, 9)
                ],
                {"n": 9, "date": "2026-02-09", "type": "CEC", "size": None, "cutoff": None},
                {"n": 50, "date": "2026-03-01", "type": "French", "size": 100, "cutoff": 400},
                {"n": 51, "date": "2026-03-02", "type": "PNP", "size": 200, "cutoff": 650},
                {"n": 52, "date": "2026-03-03", "type": "Healthcare", "size": 300, "cutoff": 450},
                {"n": 53, "date": "2026-03-04", "type": "STEM", "size": 400, "cutoff": 480},
                {"n": 54, "date": "2026-03-05", "type": "Trades", "size": 500, "cutoff": 490},
            ]
            rounds_path = site / "rounds.json"
            rounds_path.write_text(json.dumps(rounds), encoding="utf-8")

            changed = update_pages(rounds_path, site)
            self.assertEqual(len(changed), 6)
            cec = (site / "cec-draws.html").read_text(encoding="utf-8")
            self.assertEqual(cec.count("<tr>"), 6)
            self.assertIn("#9</td>", cec)
            self.assertIn("#8</td>", cec)
            self.assertNotIn("#2</td>", cec)
            self.assertNotIn("#1</td>", cec)
            self.assertNotIn("do not copy", cec)
            self.assertNotIn("<script>ignored</script>", cec)
            self.assertIn("—", cec)
            self.assertIn("#50</td>", (site / "french-draws.html").read_text(encoding="utf-8"))
            self.assertIn("#51</td>", (site / "pnp-draws.html").read_text(encoding="utf-8"))
            self.assertIn("#52</td>", (site / "healthcare-draws.html").read_text(encoding="utf-8"))
            self.assertIn("#53</td>", (site / "stem-draws.html").read_text(encoding="utf-8"))
            self.assertIn("#54</td>", (site / "trade-draws.html").read_text(encoding="utf-8"))
            for filename, _ in CATEGORIES.values():
                content = (site / filename).read_text(encoding="utf-8")
                self.assertIn(f"Guide for {filename}", content)
                self.assertIn(f"Next steps for {filename}", content)
            self.assertEqual(update_pages(rounds_path, site), [])

    def test_rejects_malformed_round_and_missing_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory)
            for filename, _ in CATEGORIES.values():
                (site / filename).write_text(f"{START}{END}", encoding="utf-8")
            rounds_path = site / "rounds.json"
            rounds_path.write_text(json.dumps([
                {"n": 1, "date": "not-a-date", "type": "CEC", "size": 10, "cutoff": 500}
            ]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid date"):
                update_pages(rounds_path, site)

            (site / "cec-draws.html").write_text("no markers", encoding="utf-8")
            rounds_path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "marker pair"):
                update_pages(rounds_path, site)

    def test_validation_failure_does_not_change_other_pages(self):
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory)
            for filename, _ in CATEGORIES.values():
                (site / filename).write_text(f"{START}original{END}", encoding="utf-8")
            rounds_path = site / "rounds.json"
            rounds_path.write_text(json.dumps([
                {"n": 1, "date": "2026-01-01", "type": "CEC", "size": 10, "cutoff": 500},
                {"n": 2, "date": "2026-02-01", "type": "French", "size": "<bad>", "cutoff": 450},
            ]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invitations"):
                update_pages(rounds_path, site)
            for filename, _ in CATEGORIES.values():
                self.assertEqual((site / filename).read_text(encoding="utf-8"), f"{START}original{END}")


if __name__ == "__main__":
    unittest.main()
