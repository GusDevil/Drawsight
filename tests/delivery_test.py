import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import delivery as d  # noqa: E402


class Delivery(unittest.TestCase):
    """How each line is said (owner, 2026-12-29): the words and numbers never change, only the pace and pauses."""
    def test_contractions_never_touch_a_number_or_a_word_that_matters(self):
        t = 'It is valid for 60 days. You are not behind, and you do not need to pay 1,365 dollars. Here it is.'
        out = d.for_the_ear(t)
        self.assertEqual(re.findall(r'[\d,]+\d', out), re.findall(r'[\d,]+\d', t))
        self.assertIn("It's valid", out); self.assertIn("You're not behind", out); self.assertIn("don't need", out)
        self.assertTrue(out.endswith('Here it is.'))   # no contraction at a sentence's end

    def test_intent_follows_what_the_line_is(self):
        self.assertEqual(d.intent({'scene': 'hook', 'show': 'Just one more refresh?'}), 'hook')
        self.assertEqual(d.intent({'scene': 'hook', 'show': 'A joke.', 'joke': True}), 'joke')
        self.assertEqual(d.intent({'scene': 2, 'show': 'It is valid for 60 days.', 'fact': True}), 'number')
        self.assertEqual(d.intent({'scene': 0, 'show': 'IRCC will never ask you to pay with gift cards.'}), 'warning')
        self.assertEqual(d.intent({'scene': 0, 'show': 'Quiet weeks are part of Express Entry.'}), 'reassure')
        self.assertEqual(d.intent({'scene': 'end', 'show': 'Check your own CRS score, free, at expressentrydrawsight.com.'}), 'cta')
        self.assertEqual(d.intent({'scene': 'end', 'show': "Source: IRCC's official pages."}), 'source')
        self.assertTrue(all(k in d.STYLE for k in ('hook', 'joke', 'number', 'fact', 'warning', 'reassure', 'cta', 'source', 'plain')))

    def test_a_joke_gets_a_beat_before_its_punchline(self):
        parts = d.phrases('Why did the invitation bring a calendar? Because its days were numbered.', 'joke')
        self.assertEqual([p for p, _ in parts], ['Why did the invitation bring a calendar?', 'Because its days were numbered.'])
        self.assertEqual(parts[1][1], d.BEAT)

    def test_long_lines_breathe_without_scraps_and_keep_every_word(self):
        t = ('Registered nurses with at least 12 months of full-time work in a listed job in the past 3 years can be invited, '
             'even if, for a while, the work was part-time. Then the round lands.')
        parts = d.phrases(t, 'plain')
        self.assertEqual(' '.join(p for p, _ in parts), t)
        self.assertTrue(all(len(p.split()) >= 4 for p, _ in parts))
        self.assertEqual(parts[-1][1], d.SENTENCE)
