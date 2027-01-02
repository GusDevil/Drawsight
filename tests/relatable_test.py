"""Pool moments and Behind the forecast (tools/relatable.py): every script's numbers come from what it cites, every
caption carries the source and 'not immigration advice', nothing posts without motion Reels, and the Remotion
composition is registered."""
import json, os, sys, unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import relatable  # noqa: E402

QUEUE = json.loads((ROOT / 'content/queue.json').read_text())


class Scripts(unittest.TestCase):
    def test_every_script_and_opening_passes_its_checks(self):
        for s in relatable.scripts():
            self.assertGreaterEqual(len(s['hooks']), 2, s['id'])   # openings rotate (A/B)
            for h in s['hooks']: relatable.check(s, h, QUEUE, str(ROOT / 'site'))   # raises on a number not in what it cites

    def test_pin_acts_beats_with_known_faces_only(self):
        s = json.loads(json.dumps(relatable.scripts()[0]))
        s['beats'][0].update(mood='worried', pose='shrug')
        relatable.check(s, s['hooks'][0], QUEUE, str(ROOT / 'site'))
        s['beats'][0]['mood'] = 'smug'
        with self.assertRaises(ValueError): relatable.check(s, s['hooks'][0], QUEUE, str(ROOT / 'site'))

    def test_captions_carry_source_and_not_advice_and_ids_are_unique(self):
        ids = [s['id'] for s in relatable.scripts()]
        self.assertEqual(len(ids), len(set(ids)))
        for s in relatable.scripts():
            c = relatable.caption(s)
            self.assertIn('IRCC', c); self.assertIn('not immigration advice', c.lower())
            self.assertTrue(relatable.tag(s).startswith(('Video: Pool moment: ', 'Video: Behind the forecast: ')))

    def test_nothing_planned_without_motion_reels(self):
        with mock.patch.dict(os.environ, {'MOTION_REELS': ''}):
            self.assertEqual(relatable.posts(str(ROOT / 'site'), '', [], datetime(2026, 12, 30, 11, 5)), [])

    def test_composition_is_registered(self):
        self.assertIn('id="RelatableMoment"', (ROOT / 'video/src/Root.tsx').read_text())

    def test_slot_is_clear_of_the_example_story_hours(self):
        hours = json.loads((ROOT / 'content/playbook.json').read_text())['stories']['example_hours']
        self.assertFalse(set(range(relatable.HOUR, relatable.HOUR + relatable.WINDOW)) & set(hours))


if __name__ == '__main__':
    unittest.main()
