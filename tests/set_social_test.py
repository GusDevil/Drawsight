import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import set_social  # noqa: E402


class SetSocialTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.app = Path(self.dir) / "app.js"
        shutil.copy(Path(__file__).resolve().parents[1] / "site" / "assets" / "app.js", self.app)
        set_social.main(["--telegram", "", "--facebook", "", "--instagram", ""], app=self.app)  # start from no links, whatever the live app.js has

    def tearDown(self):
        shutil.rmtree(self.dir)

    def social(self):
        return set_social.LINE.search(self.app.read_text(encoding="utf-8")).groups()

    def test_sets_keeps_and_clears_addresses(self):
        set_social.main(["--telegram", "https://t.me/drawsight", "--instagram", "https://www.instagram.com/drawsight/"], app=self.app)
        self.assertEqual(self.social(), ("https://t.me/drawsight", "", "https://www.instagram.com/drawsight/"))
        set_social.main(["--facebook", "https://www.facebook.com/drawsight"], app=self.app)
        self.assertEqual(self.social()[:2], ("https://t.me/drawsight", "https://www.facebook.com/drawsight"))
        set_social.main(["--telegram", ""], app=self.app)
        self.assertEqual(self.social()[0], "")

    def test_accepts_a_facebook_share_link(self):
        # the owner's Page link is a share link (opens the Page); facebook.com/<page name> can replace it later
        set_social.main(["--facebook", "https://www.facebook.com/share/1AF4ibUtsg/"], app=self.app)
        self.assertEqual(self.social()[1], "https://www.facebook.com/share/1AF4ibUtsg/")

    def test_refuses_anything_but_the_platforms_own_https_page(self):
        for platform, url in [("telegram", "http://t.me/x"), ("telegram", "https://evil.example/x"), ("facebook", "https://t.me/x"),
                              ("instagram", "https://www.instagram.com/x?ref=1"), ("facebook", "https://www.facebook.com/x'+alert(1)+'"),
                              ("telegram", "https://t.me/"), ("instagram", "javascript:alert(1)")]:
            with self.assertRaises(SystemExit, msg=url):
                set_social.main(["--" + platform, url], app=self.app)
        self.assertEqual(self.social(), ("", "", ""))  # nothing refused was written


if __name__ == "__main__":
    unittest.main()
