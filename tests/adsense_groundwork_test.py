import json
import re
import unittest
from pathlib import Path

from home_guide_test import plain


ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GUIDES = (
    "express-entry-process", "express-entry-programs", "express-entry-documents",
    "how-to-calculate-crs", "crs-cutoff-guide", "proof-of-funds",
)


class AdsenseGroundworkTests(unittest.TestCase):
    def test_reserved_slots_and_sensitive_pages_in_all_languages(self):
        labels = {"": "Advertisement", "fr": "Publicité", "hi": "विज्ञापन", "zh": "广告"}
        for language, label in labels.items():
            directory = SITE / language
            for name in ("index", *GUIDES):
                with self.subTest(language=language, page=name):
                    page = (directory / f"{name}.html").read_text(encoding="utf-8")
                    slots = re.findall(r'<aside class="ad ad-(mid|article)" aria-label="([^"]+)" data-slot="([^"]+)"><div class="ad-label">([^<]+)</div><div class="ad-box"></div></aside>', page)
                    self.assertEqual(slots, [("mid", label, "home", label)] if name == "index" else
                                     [("article", label, "article", label)])
                    if name == "index":
                        self.assertGreater(page.index("<!-- RESERVED_AD_START -->"), page.index('id="home-live"'))
                    else:
                        self.assertEqual(len(re.findall(r'<h2\b', page[:page.index("<!-- RESERVED_AD_START -->")])), 2)
            for name in ("calculator", "readiness", "immigration-scams"):
                page = (directory / f"{name}.html").read_text(encoding="utf-8")
                self.assertNotIn("<!-- RESERVED_AD_START -->", page, f"{language}/{name}")
        source = (SITE / "assets/app.js").read_text(encoding="utf-8")
        self.assertIn("manualAdsReady: false", source)
        self.assertIn("SITE.manualAdsReady && AD_PAGES.has(page)", source)
        self.assertNotIn("adSlot('calculator')", (SITE / "assets/calc.js").read_text(encoding="utf-8"))

    def test_translated_faqs_match_structured_data_and_fact_ids(self):
        facts = json.loads((ROOT / "content/facts.json").read_text(encoding="utf-8"))
        for language in ("fr", "hi", "zh"):
            page = (SITE / language / "index.html").read_text(encoding="utf-8")
            scripts = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', page, re.S)
            faq = next(item for item in map(json.loads, scripts) if item.get("@type") == "FAQPage")
            section = re.search(r'<section id="home-guide".*?</section>', page, re.S).group()
            visible = re.findall(r"<h4>(.*?)</h4>\s*<p>(.*?)</p>", section, re.S)
            self.assertEqual(len(visible), 6)
            self.assertEqual(len(faq["mainEntity"]), 6)
            for (question, answer), entry in zip(visible, faq["mainEntity"]):
                self.assertEqual(plain(question), entry["name"])
                self.assertEqual(plain(answer), entry["acceptedAnswer"]["text"])
                cited = re.search(r"<!--\s*fact:\s*([a-z0-9_,\s]+?)\s*-->", answer)
                self.assertIsNotNone(cited)
                for fact_id in re.split(r"\s*,\s*", cited.group(1)):
                    self.assertIn(fact_id, facts)


if __name__ == "__main__":
    unittest.main()
