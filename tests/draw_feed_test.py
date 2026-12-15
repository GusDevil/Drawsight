import json
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.generate_draw_feed import render_feed


class DrawFeedTest(unittest.TestCase):
    def test_orders_escapes_and_limits_public_rounds(self):
        rows = [
            {"n": n, "date": f"2026-01-{n:02}", "type": "CEC", "name": "A & B",
             "size": 1000, "cutoff": 500, "pool": {"private": "do not publish"}}
            for n in range(1, 23)
        ]
        xml = render_feed(rows)
        root = ET.fromstring(xml)
        items = root.findall("./channel/item")
        self.assertEqual(len(items), 20)
        self.assertEqual(items[0].findtext("guid"), "drawsight-ircc-round-22-CEC")
        self.assertIn("A & B", items[0].findtext("title"))
        self.assertIn("1,000", items[0].findtext("description"))
        self.assertNotIn("do not publish", xml)
        self.assertNotIn("<pubDate>", xml)

    def test_missing_values_and_invalid_rounds(self):
        row = {"n": 1, "date": "2026-01-01", "type": "CEC", "name": "CEC"}
        self.assertIn("unavailable", render_feed([row]))
        for invalid in ([row, row], [{**row, "date": "2026-02-31"}],
                        [{**row, "size": True}], []):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                render_feed(invalid)

    def test_published_feed_matches_rounds(self):
        rounds = json.loads(Path("site/data/rounds.json").read_text(encoding="utf-8"))
        self.assertEqual(render_feed(rounds), Path("site/draws.xml").read_text(encoding="utf-8"))

    def test_same_round_number_in_distinct_categories_has_distinct_guids(self):
        row = {"n": 91, "date": "2018-05-30", "type": "PNP", "name": "PNP"}
        items = ET.fromstring(render_feed([row, {**row, "type": "FST"}])).findall("./channel/item")
        self.assertEqual(len({item.findtext("guid") for item in items}), 2)


if __name__ == "__main__":
    unittest.main()
