"""IRCC draw calendar: which days a round can land on.

IRCC runs Express Entry rounds Monday to Friday, never on a federal holiday, and has not
drawn between Dec 24 and Jan 1 (first rounds of the year came Jan 5 to 8 in 2022 to 2026).
Each round type also has a usual weekday (PNP Monday, CEC Tuesday, categories Wed to Fri),
learned from the last 12 months of rounds.
"""
import datetime as dt
from collections import Counter

# Weekday used when a type has too little history (0=Mon)
FALLBACK_WEEKDAY = 3
MIN_SAMPLES = 4
CHRISTMAS_BLACKOUT = ((12, 24), (1, 1))  # inclusive, month/day


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def _nth_weekday(y, month, weekday, n):
    d = dt.date(y, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))
    return d


def holidays(y):
    """Federal holidays observed by IRCC offices in year y, as {date: name}. Weekend holidays move to the next Monday."""
    victoria = dt.date(y, 5, 24)
    victoria -= dt.timedelta(days=(victoria.weekday() - 0) % 7)
    base = [
        (dt.date(y, 1, 1), "New Year's Day"),
        (_easter(y) - dt.timedelta(days=2), 'Good Friday'),
        (victoria, 'Victoria Day'),
        (dt.date(y, 7, 1), 'Canada Day'),
        (_nth_weekday(y, 9, 0, 1), 'Labour Day'),
        (dt.date(y, 9, 30), 'National Day for Truth and Reconciliation'),
        (_nth_weekday(y, 10, 0, 2), 'Thanksgiving'),
        (dt.date(y, 11, 11), 'Remembrance Day'),
        (dt.date(y, 12, 25), 'Christmas Day'),
        (dt.date(y, 12, 26), 'Boxing Day'),
    ]
    out = {}
    for d, name in base:
        while d.weekday() >= 5 or d in out:
            d += dt.timedelta(days=1)
        out[d] = name
    return out


def holiday_name(d):
    d = _date(d)
    return holidays(d.year).get(d) or (holidays(d.year + 1).get(d) if d.month == 12 else None)


def _date(d):
    if isinstance(d, dt.datetime):
        return d.date()
    if isinstance(d, dt.date):
        return d
    if hasattr(d, 'to_pydatetime'):
        return d.to_pydatetime().date()
    return dt.date.fromisoformat(str(d)[:10])


def in_christmas_break(d):
    d = _date(d)
    return (d.month, d.day) >= CHRISTMAS_BLACKOUT[0] or (d.month, d.day) <= CHRISTMAS_BLACKOUT[1]


def closed_reason(d):
    """Why IRCC will not draw on this day, or None if it is a possible draw day."""
    d = _date(d)
    if d.weekday() >= 5:
        return 'weekend'
    name = holiday_name(d)
    if name:
        return name
    if in_christmas_break(d):
        return 'holiday break'
    return None


def is_draw_day(d):
    return closed_reason(d) is None


def week_days(monday):
    m = _date(monday)
    return [m + dt.timedelta(days=i) for i in range(5)]


def open_days(monday):
    return [d for d in week_days(monday) if is_draw_day(d)]


def week_notes(monday):
    """Closed weekdays in a draw week with the reason, for display."""
    return [dict(date=str(d), day=d.strftime('%a'), reason=closed_reason(d)) for d in week_days(monday) if not is_draw_day(d)]


def week_factor(monday):
    """Share of the week's normal draw days still open (1.0 for an ordinary week)."""
    return len(open_days(monday)) / 5


def usual_weekday(dates, today=None, months=12):
    """Most common weekday of recent rounds (Mon to Fri only), or None with too little history."""
    ds = [_date(x) for x in dates]
    if today is not None:
        t = _date(today)
        ds = [x for x in ds if (t - x).days <= months * 31]
    wd = Counter(x.weekday() for x in ds if x.weekday() < 5)
    if sum(wd.values()) < MIN_SAMPLES:
        return None
    return wd.most_common(1)[0][0]


def place_in_week(monday, dates, today=None):
    """Most likely draw date for a type in the Monday-to-Friday week starting at monday, or None if no draw day is open.

    dates: that type's past round dates. A closed usual day moves to the next open day that week, else the previous one.
    """
    days = week_days(monday)
    wd = usual_weekday(dates, today)
    target = days[FALLBACK_WEEKDAY if wd is None else wd]
    openers = [d for d in open_days(monday) if today is None or d >= _date(today)]   # never a day already gone
    if not openers:
        return None
    later = [d for d in openers if d >= target]
    return later[0] if later else openers[-1]


def later_open_share(weekdays, monday, wd_today):
    """Share of a type's chance within the open days of the week of monday still to come once wd_today is half gone: its past rounds'
    weekdays (Mon=0) on this week's open days, those after wd_today plus half of wd_today. The week's chance already carries its closed
    days (open_share), so the share is taken among open days only; a type with no past round on them spreads evenly over them.
    A closed Thursday before a closed Friday gives 0."""
    ok = [d.weekday() for d in open_days(monday)]
    w = [x for x in weekdays if x in ok] or ok
    return (sum(x > wd_today for x in w) + 0.5 * sum(x == wd_today for x in w)) / max(len(w), 1)


def open_share(monday, dates, today=None, floor=0.25, months=12):
    """Chance multiplier for a type in a week with closed days.

    Share of the type's recent rounds that fell on a weekday still open that week. A type that usually draws on a closed day
    can still move to another day, so the result never drops below floor. Ordinary weeks return 1.0.
    """
    if len(open_days(monday)) == 5:
        return 1.0
    ds = [_date(x) for x in dates]
    if today is not None:
        t = _date(today)
        ds = [x for x in ds if (t - x).days <= months * 31]
    wds = [x.weekday() for x in ds if x.weekday() < 5]
    if len(wds) < MIN_SAMPLES:
        return max(week_factor(monday), floor)
    ok = {d.weekday() for d in open_days(monday)}
    return max(sum(w in ok for w in wds) / len(wds), floor)
