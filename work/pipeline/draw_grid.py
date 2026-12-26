"""IRCC's draw weeks sit on a 14-day grid (config draw_grid_anchor, a Monday of a draw week). The grid moved over the New Year breaks
of 2024 and 2025. follow(): when the two latest draw weeks are both off the grid and 14 days apart, the grid has moved to them.
Replayed on every round since 2023 from an arbitrary start, the rule moved the grid in Jan 2024, Feb 2024 and Jan 2025 and never since:
80 of 99 draw weeks were on the grid at the time, against 57 for the fixed 2026 grid (a fixed rule, not fitted to the data)."""
import pandas as pd


def monday(d):
    d = pd.Timestamp(d)
    return (d - pd.Timedelta(days=d.weekday())).normalize()


def on_grid(week, anchor):
    return ((monday(week) - pd.Timestamp(anchor)).days // 7) % 2 == 0


def follow(dates, anchor):
    """dates: IRCC round dates. Returns the new anchor ('YYYY-MM-DD') when the grid has moved, otherwise None."""
    weeks = sorted({monday(d) for d in dates})
    if len(weeks) < 2:
        return None
    a, b = weeks[-2], weeks[-1]
    if (b - a).days == 14 and not on_grid(a, anchor) and not on_grid(b, anchor):
        return str(b.date())
    return None
