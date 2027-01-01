import json
import re
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def plain(fragment):
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


class HomeGuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (SITE / "index.html").read_text(encoding="utf-8")
        cls.section = re.search(r'<section id="home-guide".*?</section>', cls.html, re.S).group(0)
        cls.facts = json.loads((ROOT / "content/facts.json").read_text(encoding="utf-8"))

    def test_editorial_section_is_long_enough_and_outside_the_machine_blocks(self):
        body = re.sub(r"<script.*?</script>", "", self.section, flags=re.S)
        self.assertGreaterEqual(len(plain(body).split()), 750)
        start, end = self.html.index("<!-- HOME_INTRO_START -->"), self.html.index("<!-- HOME_INTRO_END -->")
        self.assertFalse(start < self.html.index('id="home-guide"') < end)
        for link in ("record.html", "how.html", "lookback.html"):
            self.assertIn(f'href="{link}"', self.section)

    def test_faq_json_ld_parses_matches_the_page_and_every_answer_cites_a_fact(self):
        blob = re.search(r'<script type="application/ld\+json">(\{[^<]*"@type":"FAQPage".*?)</script>', self.html, re.S).group(1)
        faq = json.loads(blob)
        self.assertEqual(faq["@type"], "FAQPage")
        self.assertEqual(len(faq["mainEntity"]), 6)
        visible = re.findall(r"<h4>(.*?)</h4>\s*<p>(.*?)</p>", self.section, re.S)
        self.assertEqual(len(visible), 6)
        for question, (h4, answer_html) in zip(faq["mainEntity"], visible):
            self.assertEqual(question["name"], plain(h4))
            self.assertEqual(question["acceptedAnswer"]["text"], plain(answer_html))
            ids = re.search(r"<!--\s*fact:\s*([a-z0-9_,\s]+?)\s*-->", answer_html)
            self.assertIsNotNone(ids, plain(h4))
            for fact_id in re.split(r"\s*,\s*", ids.group(1)):
                self.assertIn(fact_id, self.facts, fact_id)

    def test_every_fact_cited_in_the_section_exists(self):
        for group in re.findall(r"<!--\s*fact:\s*([a-z0-9_,\s]+?)\s*-->", self.section):
            for fact_id in re.split(r"\s*,\s*", group):
                self.assertIn(fact_id, self.facts, fact_id)

    def test_robots_allow_the_adsense_crawler_and_googlebot_and_keep_the_sitemap(self):
        robots = (SITE / "robots.txt").read_text(encoding="utf-8")
        for agent in ("Mediapartners-Google", "Googlebot"):
            self.assertRegex(robots, rf"User-agent: {agent}\nAllow: /\n")
        self.assertIn("Sitemap: https://expressentrydrawsight.com/sitemap.xml", robots)
        self.assertNotRegex(robots, r"(?m)^Disallow: /\s*$")

    def test_reserved_ad_heights_and_labelled_placement(self):
        css = (SITE / "assets/style.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.ad\.ad-mid \.ad-box[^{]*\{ min-height: 90px; \}")
        self.assertRegex(css, r"max-width: 640px\) \{ \.ad\.ad-mid \.ad-box[^{]*\{ min-height: 100px; \}")
        self.assertRegex(css, r"\.ad\.ad-article \.ad-box[^{]*\{ min-height: 250px; \}")
        slot = '<aside class="ad ad-mid" aria-label="Advertisement" data-slot="home"><div class="ad-label">Advertisement</div><div class="ad-box"></div></aside>'
        self.assertEqual(self.html.count(slot), 1)
        self.assertGreater(self.html.index(slot), self.html.index("<!-- HOME_INTRO_END -->"))
        self.assertGreater(self.html.index(slot), self.html.index('id="sightline"'))
        self.assertEqual(self.html.count('class="ad ad-'), 1)
        self.assertEqual((SITE / "ads.txt").read_text(encoding="utf-8").count("pub-5928139543583447"), 1)


if __name__ == "__main__":
    unittest.main()
