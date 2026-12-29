import json
import math
import tempfile
import unittest

import pandas as pd

from work.pipeline import live_proof as LP


def rounds(rows):
    return pd.DataFrame(rows, columns=['round', 'date', 'type', 'itas', 'crs']).assign(date=lambda d: pd.to_datetime(d.date))


R = rounds([
    (1, '2026-10-05', 'French', 5000, 410), (2, '2026-10-19', 'French', 5000, 400),
    (3, '2026-11-04', 'French', 3000, 430), (4, '2026-11-18', 'French', 4000, 420),
    (5, '2026-11-25', 'French', 6000, 405),
])
H = [
    dict(made_at='2026-11-01T10:00', type='French', source='average (site headline)', primary=True,
         by_size={'4000': dict(forecast=420.0), '5000': dict(forecast=410.0)}),
    dict(made_at='2026-11-01T12:00', type='French', source='pool simulation', by_size={'3000': 432.0, '5000': 412.0}),
    dict(made_at='2026-11-02T23:59', type='French', source='average (site headline)', primary=True,
         by_size={'3000': dict(forecast=428.0), '5000': dict(forecast=409.0)}),
    dict(made_at='2026-11-03T08:00', type='French', source='average (site headline)', primary=True,   # inside the week: not locked
         by_size={'3000': dict(forecast=400.0)}),
]


class AtSizeTests(unittest.TestCase):
    def test_interpolates_on_log_size_and_never_extrapolates_by_default(self):
        e = dict(source='x', by_size={'4000': 420.0, '6000': 400.0})
        v, status = LP.at_size(e, 5000)
        self.assertEqual(status, 'ok')
        self.assertAlmostEqual(v, 420 - 20 * math.log(5000 / 4000) / math.log(1.5))
        self.assertEqual(LP.at_size(e, 3000), (None, 'outside'))
        v, status = LP.at_size(e, 3000, extrapolate=True)
        self.assertEqual(status, 'extrapolated')
        self.assertGreater(v, 420)

    def test_size_independent_tables(self):
        self.assertEqual(LP.at_size(dict(source='next_round', by_size={'any': 700.0}), 1999), (700.0, 'any'))
        self.assertEqual(LP.at_size(dict(source='mean_last3 (site headline)', by_size={'772': dict(forecast=730.0)}), 1999), (730.0, 'any'))
        self.assertEqual(LP.at_size(dict(source='last_size_adj (site headline)', by_size={'229': 300.0}), 400), (None, 'outside'))
        self.assertEqual(LP.at_size(dict(source='x', cec_first={'4000': 1}, no_cec={'4000': 2}), 4000), (None, 'none'))


class LockTests(unittest.TestCase):
    def test_lock_keeps_latest_per_source_made_before_monday(self):
        lock = LP.build_lock(H, R, pd.Timestamp('2026-11-02'), {'French'})
        self.assertEqual(len(lock['entries']), 2)   # the Nov 2 23:59 and Nov 3 entries are not before Monday Nov 2
        lock = LP.build_lock(H, R, pd.Timestamp('2026-11-03'), {'French'})
        heads = [e for e in lock['entries'] if e['source'].startswith('average')]
        self.assertEqual([e['made_at'] for e in heads], ['2026-11-02T23:59'])
        self.assertAlmostEqual(sum(lock['size_probs']['French'].values()), 1, places=3)

    def test_locks_are_written_once_and_later_edits_are_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            now = pd.Timestamp('2026-11-04T09:00')
            locks, mm = LP.ensure_locks(H, R, d, now, {'French'})
            self.assertEqual(mm, [])
            saved = json.load(open(f'{d}/2026-11-02.json'))
            edited = [dict(h) for h in H]
            edited[0]['by_size'] = {'4000': dict(forecast=999.0)}
            _, mm = LP.ensure_locks(edited, R, d, now, {'French'})
            self.assertEqual([m['week_start'] for m in mm], ['2026-11-02'])
            self.assertEqual(json.load(open(f'{d}/2026-11-02.json')), saved)   # never replaced
            saved['entries'] = []
            json.dump(saved, open(f'{d}/2026-11-02.json', 'w'))
            with self.assertRaisesRegex(ValueError, 'does not match its own hash'):
                LP.ensure_locks(H, R, d, now, {'French'})


class ScoreAndGateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.locks, _ = LP.ensure_locks(H, R, self.dir.name, pd.Timestamp('2026-11-30'), {'French'})
        self.rows = LP.score_rounds(R, H, self.locks, pd.Timestamp('2026-11-01'))

    def tearDown(self):
        self.dir.cleanup()

    def test_rounds_are_scored_from_the_lock_at_the_actual_size(self):
        locked = [r for r in self.rows if r['basis'] == 'locked' and r['round'] == 3 and r['headline']]
        self.assertEqual(len(locked), 1)
        self.assertEqual(locked[0]['status'], 'outside')   # the Nov 1 lock lists 4,000 and 5,000; IRCC used 3,000
        self.assertIsNotNone(locked[0]['extrapolated_miss'])
        r4 = [r for r in self.rows if r['basis'] == 'locked' and r['round'] == 4 and r['headline']][0]
        self.assertEqual(r4['made_at'], '2026-11-03T08:00')   # Nov 18 is in the week of Nov 16: every entry was made before it
        self.assertEqual(r4['repeat_last_miss'], 10.0)   # last French cutoff before Nov 16 is 430

    def test_gate_needs_past_and_live_wins_over_repeat_last(self):
        tests = {'types': {'French': {'rows': [dict(round=i, date='2025-01-01', actual=400, avg_sim_ens=401, repeat_last=410) for i in range(5)]}}}
        g = LP.gate(tests, {'French': 'avg_sim_ens'}, self.rows)['French']
        self.assertTrue(g['verdict'].startswith('not proven yet'))
        self.assertFalse(g['proven'])
        tests['types']['French']['rows'] = [dict(r, avg_sim_ens=420) for r in tests['types']['French']['rows']]
        self.assertTrue(LP.gate(tests, {'French': 'avg_sim_ens'}, self.rows)['French']['verdict'].startswith('fails on past rounds'))

    def test_spread_reports_best_middle_and_worst(self):
        self.assertEqual(LP.spread([-3, 1, 10]), dict(n=3, mae=4.7, best=1, middle=3, worst=10, within5=0.67))

    def test_round_size_is_scored_on_its_own(self):
        rows, summary = LP.size_scores(R, self.locks, pd.Timestamp('2026-11-01'))
        r3, r5 = ([r for r in rows if r['round'] == n][0] for n in (3, 5))
        self.assertTrue(r3['actual_listed'])     # the pool simulation lists 3,000
        self.assertFalse(r5['actual_listed'])    # nothing lists 6,000
        self.assertEqual(r3['repeat_last_size'], 5000)
        self.assertEqual(summary['rounds'], 3)


class CoverageTests(unittest.TestCase):
    def test_round_types_without_a_method_are_flagged(self):
        r = rounds([(9, '2026-12-01', 'General', 1000, 500), (10, '2026-12-02', 'French', 3000, 420)])
        flags = LP.coverage(r, {'French': 'avg_sim_ens', 'General': None}, pd.Timestamp('2026-11-01'))
        self.assertEqual([f['type'] for f in flags], ['General'])


if __name__ == '__main__':
    unittest.main()


class SnapshotLockTests(unittest.TestCase):
    """The forecasts recalculated after the week's pool snapshot become that week's locked forecast (owner, 2026-12-29)."""
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.snap = dict(as_of='2027-01-03', snapshot_sha256='a' * 64, observed_at='2027-01-05T15:00:00+00:00')
        self.history = [dict(type='CEC', source='m', made_at='2027-01-04T09:00', forecast=530),
                        dict(type='CEC', source='m', made_at='2027-01-05T11:30', forecast=541)]
        self.rounds = pd.DataFrame(dict(date=pd.to_datetime([]), type=[], itas=[], crs=[], round=[]))
        self.now = pd.Timestamp('2027-01-05T12:00')

    def lock(self, standing):
        return LP.snapshot_locks(self.history, self.rounds, self.dir, self.now, {'CEC'}, self.snap, standing)

    def test_waits_for_the_recalculation_then_locks_once_with_a_timestamp(self):
        self.assertEqual(self.lock('b' * 64)[0], {})   # simulations don't carry the snapshot yet
        locks, bad = self.lock('a' * 64)
        lock = locks[pd.Timestamp('2027-01-04')][0]
        self.assertEqual((lock['basis'], lock['locked_at'], bad), ('pool_snapshot', '2027-01-05T12:00', []))
        self.assertEqual(lock['entries'][0]['forecast'], 541)   # the recalculated forecast
        self.history.append(dict(type='CEC', source='m', made_at='2027-01-05T13:00', forecast=560))
        self.now = pd.Timestamp('2027-01-05T14:00')
        locks, _ = self.lock('a' * 64)
        self.assertEqual(len(locks[pd.Timestamp('2027-01-04')]), 1)   # never replaced by a later update
        self.assertEqual(locks[pd.Timestamp('2027-01-04')][0]['entries'][0]['forecast'], 541)

    def test_rounds_use_the_snapshot_lock_only_from_the_next_day(self):
        snaps, _ = self.lock('a' * 64)
        monday_lock = dict(week_start='2027-01-04', entries=[])
        locks = {pd.Timestamp('2027-01-04'): monday_lock}
        self.assertIs(LP.official_lock(locks, snaps, pd.Timestamp('2027-01-05')), monday_lock)   # same day as the lock: the Monday lock
        self.assertEqual(LP.official_lock(locks, snaps, pd.Timestamp('2027-01-07'))['basis'], 'pool_snapshot')
