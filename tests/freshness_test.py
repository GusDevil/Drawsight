import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import freshness

PAGE = '<main><p>Proof of funds for a family of 1 is $15,263.</p><p>Date modified: 2026-12-01</p></main>'
SRC = {'ircc_proof_of_funds': {'id': 'ircc_proof_of_funds', 'topic': 'proof of funds', 'url': 'https://www.canada.ca/x'}}


class LastMinute(unittest.TestCase):
    def setUp(self):
        freshness._SEEN.clear(); freshness._RUN.clear(); freshness._SEEN['pages'] = {}
        self.opened = []

    def run_check(self, html):
        freshness._RUN.clear()
        return freshness.check(['ircc_proof_of_funds'], fetch=lambda u: html.encode(), known=SRC, open_issue=self.opened.append)

    def test_first_sight_and_cosmetic_edits_never_hold(self):
        self.assertEqual(self.run_check(PAGE), '')
        self.assertEqual(self.run_check(PAGE.replace('2026-12-01', '2026-12-29')), '')
        self.assertEqual(self.opened, [])

    def test_a_real_change_holds_the_post_and_opens_the_hold(self):
        self.run_check(PAGE)
        why = self.run_check(PAGE.replace('$15,263', '$15,900'))
        self.assertIn('changed just now', why)
        self.assertEqual(len(self.opened), 1)
        self.assertIn('policy-hold', ' '.join(self.opened[0]['labels']))

    def test_unreadable_page_does_not_block(self):
        def down(u): raise TimeoutError()
        self.assertEqual(freshness.check(['ircc_proof_of_funds'], fetch=down, known=SRC, open_issue=self.opened.append), '')


if __name__ == '__main__': unittest.main()
