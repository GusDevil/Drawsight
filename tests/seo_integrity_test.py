import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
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
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])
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
    def test_static_internal_links_resolve(self):
        site = Path("site")
        pages = {}
        for path in site.glob("*.html"):
            page = PageMetadata()
            page.feed(path.read_text(encoding="utf-8"))
            pages[path.name] = page
        for name, page in pages.items():
            for href in page.links:
                url = urlsplit(href)
                if url.scheme or url.netloc:
                    continue
                target = unquote(url.path).lstrip("/") or name
                if target.endswith("/"):
                    target += "index.html"
                if target.endswith(".html"):
                    self.assertTrue((site / target).is_file(), f"{name}: broken link {href}")
                    if url.fragment and target in pages:
                        self.assertIn(unquote(url.fragment), pages[target].ids, f"{name}: broken link {href}")

    def test_sitemap_and_indexable_page_metadata_are_consistent(self):
        site = Path("site")
        base = "https://expressentrydrawsight.com/"
        self.assertIn(f"Sitemap: {base}sitemap.xml", (site / "robots.txt").read_text(encoding="utf-8"))
        sitemap = ET.parse(site / "sitemap.xml")
        locations = [node.text for node in sitemap.findall("{*}url/{*}loc")]
        self.assertEqual(len(locations), len(set(locations)), "duplicate sitemap URL")
        expected = set()
        titles, descriptions = set(), set()
        live = [l["code"] for l in json.loads((site.parent / "i18n/languages.json").read_text())["languages"] if l["status"] == "live"]
        pages = [(path, "") for path in site.glob("*.html")] + [(path, code + "/") for code in live for path in (site / code).glob("*.html")]
        for path, folder in pages:
            page = PageMetadata()
            page.feed(path.read_text(encoding="utf-8"))
            for block in page.schema:
                self.assertIsInstance(json.loads(block), dict, path.name)
            robots = [m.get("content", "").lower() for m in page.meta if m.get("name") == "robots"]
            if any("noindex" in value for value in robots):
                continue
            # Cloudflare answers /page.html with a 307 to /page, so canonical URLs are the extensionless ones
            url = base + folder + ("" if path.name == "index.html" else path.stem)
            expected.add(url)
            self.assertEqual(page.canonicals, [url], path.name)
            og_url = [m.get("content") for m in page.meta if m.get("property") == "og:url"]
            self.assertEqual(og_url, [url], path.name)
            self.assertNotRegex("".join(page.schema), r"expressentrydrawsight\.com/[a-z0-9-]+\.html", path.name)
            # Chinese and Hindi say as much in fewer characters
            self.assertGreaterEqual(len(description := [m.get("content", "") for m in page.meta if m.get("name") == "description"][0]), 50 if not folder else 20, path.name)
            self.assertEqual(page.titles, 1, path.name)
            self.assertTrue(page.title.strip(), path.name)
            self.assertNotIn(page.title, titles, folder + path.name)
            titles.add(page.title)
            description = [m.get("content", "") for m in page.meta if m.get("name") == "description"]
            self.assertEqual(len(description), 1, path.name)
            self.assertTrue(description[0].strip(), path.name)
            self.assertNotIn(description[0], descriptions, folder + path.name)
            descriptions.add(description[0])
        self.assertEqual(set(locations), expected)


if __name__ == "__main__":
    unittest.main()
