import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET


class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.titles = 0
        self.in_title = False
        self.in_schema = False
        self.schema = []
        self.meta = []
        self.canonicals = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "title":
            self.titles += 1
            self.in_title = True
        if tag == "meta":
            self.meta.append(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.in_schema = True
            self.schema.append("")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_schema = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_schema:
            self.schema[-1] += data


class SeoIntegrityTest(unittest.TestCase):
    def test_sitemap_and_indexable_page_metadata_are_consistent(self):
        site = Path("site")
        base = "https://expressentrydrawsight.com/"
        self.assertIn(f"Sitemap: {base}sitemap.xml", (site / "robots.txt").read_text(encoding="utf-8"))
        sitemap = ET.parse(site / "sitemap.xml")
        locations = [node.text for node in sitemap.findall("{*}url/{*}loc")]
        self.assertEqual(len(locations), len(set(locations)), "duplicate sitemap URL")
        expected = set()
        titles, descriptions = set(), set()
        for path in site.glob("*.html"):
            page = PageMetadata()
            page.feed(path.read_text(encoding="utf-8"))
            for block in page.schema:
                self.assertIsInstance(json.loads(block), dict, path.name)
            robots = [m.get("content", "").lower() for m in page.meta if m.get("name") == "robots"]
            if any("noindex" in value for value in robots):
                continue
            url = base if path.name == "index.html" else base + path.name
            expected.add(url)
            self.assertEqual(page.canonicals, [url], path.name)
            self.assertEqual(page.titles, 1, path.name)
            self.assertTrue(page.title.strip(), path.name)
            self.assertNotIn(page.title, titles, path.name)
            titles.add(page.title)
            description = [m.get("content", "") for m in page.meta if m.get("name") == "description"]
            self.assertEqual(len(description), 1, path.name)
            self.assertTrue(description[0].strip(), path.name)
            self.assertNotIn(description[0], descriptions, path.name)
            descriptions.add(description[0])
        self.assertEqual(set(locations), expected)


if __name__ == "__main__":
    unittest.main()
