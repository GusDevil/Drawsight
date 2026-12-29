"""The quick round job publishes a new round only when everything checks out; any doubt leaves it to the machine."""
import importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def load(work):
    with mock.patch.dict(os.environ, {'EE_WORK': work, 'SITE_DIR': f'{work}/site'}):
        spec = importlib.util.spec_from_file_location('quick_round_under_test', ROOT / 'work/pipeline/quick_round.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class QuickRound(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        w = self.w = self.tmp.name
        for d in ('ee_model/data', 'hist', 'site/data', 'ee_model/live'): os.makedirs(f'{w}/{d}')
        self.csv = f'{w}/ee_model/data/ircc_rounds.csv'
        Path(self.csv).write_text('round,date,type,name,size,crs,draw\n460,2026-12-16,French,F,3000,424,460\n')
        Path(f'{w}/hist/ee_rounds_all.csv').write_text('round\n460\n')
        Path(f'{w}/site/data/rounds.json').write_text(json.dumps([{'n': 460}]))
        self.rf = f'{w}/new.txt'; Path(self.rf).write_text('461|2026-12-17|Researchers|500|518|2026-12-13\n')
        self.out = f'{w}/github_output'; Path(self.out).write_text('')
        self.q = load(w)

    def run_with(self, results, rounds_file=True, round_type='Researchers'):
        calls = []
        def step(name, cmd, cwd, timeout=600):
            calls.append(name)
            if name == 'ingest' and 'NEW ROUND' in results.get('ingest', (True, ''))[1]:
                with open(self.csv, 'a') as f: f.write(f'461,2026-12-17,{round_type},R,500,518,461\n')
            return results.get(name, (True, ''))
        argv = ['quick_round.py'] + (['--rounds-file', self.rf] if rounds_file else [])
        with mock.patch.object(self.q, 'step', step), mock.patch.object(sys, 'argv', argv), \
             mock.patch.dict(os.environ, {'GITHUB_OUTPUT': self.out}), self.assertRaises(SystemExit) as stop:
            self.q.main(); raise SystemExit(0)
        self.assertEqual(stop.exception.code, 0)
        return calls, Path(self.out).read_text()

    def test_publishes_a_clean_new_round(self):
        calls, out = self.run_with({'ingest': (True, 'NEW ROUND #461 2026-12-17 Researchers')})
        self.assertEqual(calls, ['ingest', 'score', 'export']); self.assertEqual(out, 'new=true\n')

    def test_watcher_rows_or_a_failed_capture_wait_for_the_machine(self):
        for fetched in ((True, 'WATCHER FALLBACK: 1 new'), (False, 'FETCH FAILED'), (True, 'FEED OK via canada.ca: 1 new\nOFFICIAL CAPTURE FAILED: x')):
            calls, out = self.run_with({'fetch': fetched}, rounds_file=False)
            self.assertEqual((calls, out), (['fetch'], ''))

    def test_a_band_sum_warning_rolls_the_round_back(self):
        before = Path(self.csv).read_text()
        calls, out = self.run_with({'ingest': (True, 'NEW ROUND #461\nWARNING: bands do not add up')})
        self.assertEqual((calls, out), (['ingest'], '')); self.assertEqual(Path(self.csv).read_text(), before)

    def test_an_unknown_round_type_or_a_round_already_on_the_site_publishes_nothing(self):
        before = Path(self.csv).read_text()
        calls, out = self.run_with({'ingest': (True, 'NEW ROUND #461')}, round_type='Other: something new')
        self.assertEqual((calls, out), (['ingest'], '')); self.assertEqual(Path(self.csv).read_text(), before)
        Path(f'{self.w}/site/data/rounds.json').write_text(json.dumps([{'n': 460}, {'n': 461}]))
        calls, out = self.run_with({'ingest': (True, 'NEW ROUND #461')})
        self.assertEqual((calls, out), (['ingest'], ''))

    def test_a_failed_export_publishes_nothing(self):
        calls, out = self.run_with({'ingest': (True, 'NEW ROUND #461'), 'export': (False, 'boom')})
        self.assertEqual((calls, out), (['ingest', 'score', 'export'], ''))

    def test_workflow_publishes_only_after_the_evidence_is_archived(self):
        wf = (ROOT / '.github/workflows/round-quick.yml').read_text()
        self.assertIn("group: round-quick", wf)
        self.assertNotIn('group: machine', wf, 'must not wait behind the machine lock')
        self.assertIn("if: steps.round.outputs.new == 'true'", wf.split('Archive official evidence', 1)[1].split('run:', 1)[0])
        for later in ('Refresh the round pages', 'Save the round'):
            self.assertIn("if: steps.evidence_archive.outcome == 'success'", wf.split(later, 1)[1].split('run:', 1)[0])
        self.assertIn('git add -A site/data site/*.html site/draws.xml', wf)
        self.assertNotIn('git add -A work', wf, 'the machine saves work/ itself')


if __name__ == '__main__':
    unittest.main()
