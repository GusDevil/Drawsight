import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from work.model_lab.pool_replay import ROOT, prepare_isolated_copy


class RepublishedSnapshotTests(unittest.TestCase):
    def test_a_table_republished_unchanged_under_a_new_date_is_not_applied_again(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("republished_test_run", work / "sandbox/src/run.py")
                run = importlib.util.module_from_spec(spec); spec.loader.exec_module(run)
                bands = [b[0] for b in run.E.BANDS]
                row = lambda n, d, a, v: dict(round=n, date=pd.Timestamp(d), asof=pd.Timestamp(a), type='CEC', itas=100, crs=500, **{b: v for b in bands})
                df = pd.DataFrame([row(1, '2023-06-27', '2023-06-27', 10), row(2, '2023-06-28', '2023-06-28', 10), row(3, '2023-07-04', '2023-07-04', 11)])
                with patch.object(run.pd, 'read_csv', return_value=df):
                    ev = run.load_events('2023-01-01')
                self.assertEqual([e[2] is not None for e in ev], [True, False, True])


    def test_a_table_taken_before_a_replayed_pnp_round_loses_those_invitees(self):
        with tempfile.TemporaryDirectory() as temp_dir, patch.dict(sys.modules):
            root = Path(temp_dir); prepare_isolated_copy(ROOT, root); work = root / "work"
            with patch.object(sys, "path", [str(work / "sandbox/src"), *sys.path]):
                spec = importlib.util.spec_from_file_location("stale_table_test_run", work / "sandbox/src/run.py")
                run = importlib.util.module_from_spec(spec); spec.loader.exec_module(run)
                bands = [b[0] for b in run.E.BANDS]
                def row(n, d, a, typ, itas, v, top):
                    return dict(round=n, date=pd.Timestamp(d), asof=pd.Timestamp(a), type=typ, itas=itas, crs=500, **{b: v for b in bands[:-1]}, **{bands[-1]: top})
                # IRCC: Nov 25 PNP round (777) carries an older table; the Nov 26 round carries a table taken Nov 24, before that PNP round
                df = pd.DataFrame([row(1, '2025-11-25', '2025-11-23', 'PNP', 777, 10, 800), row(2, '2025-11-26', '2025-11-24', 'CEC', 1000, 11, 779),
                                   row(3, '2025-11-28', '2025-11-24', 'Healthcare', 50, 12, 5)])
                with patch.object(run.pd, 'read_csv', return_value=df):
                    ev = run.load_events('2025-01-01')
                self.assertEqual(ev[1][2][-1], 2)          # 779 less the 777 PNP invitees still counted
                self.assertEqual(ev[1][2][0], 11)          # other bands kept as IRCC published them
                df.loc[0, 'type'] = 'CEC'                  # another round type in between: no exact correction, the table is skipped
                with patch.object(run.pd, 'read_csv', return_value=df):
                    self.assertIsNone(run.load_events('2025-01-01')[1][2])

if __name__ == "__main__":
    unittest.main()
