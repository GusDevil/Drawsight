import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work/pipeline"))
import ircc_calendar as C


def test_weekend_and_holidays_are_closed():
    assert C.closed_reason("2026-12-19") == "weekend"
    assert C.closed_reason("2026-12-25") == "Christmas Day"
    assert C.closed_reason("2026-12-28") == "Boxing Day"
    assert C.closed_reason("2026-09-30")
    assert C.closed_reason("2026-12-30") == "holiday break"
    assert C.is_draw_day("2026-12-23")


def test_place_in_week_snaps_to_open_weekday():
    fridays = [dt.date(2026, 11, 6) + dt.timedelta(days=7 * i) for i in range(6)]
    assert C.place_in_week("2026-12-21", fridays) == dt.date(2026, 12, 23)
    assert C.place_in_week("2026-12-14", fridays) == dt.date(2026, 12, 18)
    assert C.place_in_week("2026-12-28", fridays) is None
    tuesdays = [dt.date(2026, 12, 1), dt.date(2026, 12, 8), dt.date(2026, 12, 15)]
    assert C.place_in_week("2026-12-21", tuesdays, dt.date(2026, 12, 23)) == dt.date(2026, 12, 23)   # Tuesday gone: next open day


def test_closed_days_lower_chance():
    fridays = [dt.date(2026, 11, 6) + dt.timedelta(days=7 * i) for i in range(6)]
    assert C.open_share("2026-12-14", fridays) == 1.0
    assert C.open_share("2026-12-21", fridays) < 1.0


def test_later_share_skips_closed_days():
    wds = [1, 2, 2, 3, 3, 3]   # past rounds: a Tuesday, two Wednesdays, three Thursdays
    assert C.later_open_share(wds, "2026-12-14", 2) == (3 + 0.5 * 2) / 6   # ordinary week: the Thursdays are still to come
    assert C.later_open_share(wds, "2026-12-21", 2) == 0.5 * 2 / 3         # Dec 24-25 closed: the rest of Wednesday, among Mon-Wed rounds
    assert C.later_open_share(wds, "2026-12-21", 3) == 0                   # closed Thursday, closed Friday: nothing left
    assert C.later_open_share([3, 4], "2026-12-21", 0) == 2.5 / 3          # no past round on an open day: spread over Mon-Wed


def test_in_week_chance_with_closed_days():
    # a week chance p0 with closed days k, then the open days still to come: equals P(round later | none yet) when rounds that would
    # fall on closed days are lost (wd mass 0.1 Mon, 0.3 Tue, 0.4 Wed, 0.2 Thu-Fri closed; Wednesday half gone)
    p0, k, s = 0.5, 0.8, 0.2 / 0.8
    q = p0 * k; p_now = q * s / (1 - q + q * s)
    assert abs(p_now - 0.5 * 0.2 / (1 - 0.5 * 0.6)) < 1e-12


def load_tests(loader, tests, pattern):   # CI runs unittest discovery, which skips plain test functions
    import unittest
    return unittest.TestSuite(unittest.FunctionTestCase(f) for n, f in sorted(globals().items()) if n.startswith('test_'))
