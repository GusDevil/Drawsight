"""Pre-registered combination methods (Dec 24 2026, from the step 2a scoreboard; members and weights fixed, never tuned).
  combo_pnp        PNP: where a simulation call exists, the mean of avg_sim_size and size_gap_eq (0.25 simulation + 0.25 last_size_adj +
                   0.5 size_gap_eq); otherwise size_gap_eq alone.
  combo_pnp_guard  the same with the rule-change guard: in a type's first 2 rounds after a CRS rule change, history-only members get no
                   weight (the simulation carries the new rules, history methods the old ones); with no other member left it is combo_pnp.
  combo_hc         Healthcare: the mean of the simulation, the healthcare equation and the statistical ensemble; all three or no call.
Scoreboard evidence (walk-forward, Jul 2025-Dec 2026): in PNP the simulation and the equations err differently (error correlation
0.6-0.7), in healthcare all three families are close (2.4-3.2); in CEC and French one family dominates and averaging hurt, so no
combination is defined there."""
import pandas as pd

# IRCC's effective dates of major Express Entry rule changes (2020-03-23, 2022-07-06 and 2023-06-28 are the first program-only,
# resumed all-program and category rounds); also used by export_site's after-change margins
RULE_CHANGES = ('2016-11-19', '2017-06-06', '2020-03-23', '2022-07-06', '2023-06-28', '2025-03-25', '2026-11-03')
GUARD_ROUNDS = 2
SLOPE = -15.658          # healthcare equation's size coefficient (points per unit of ln size), used by last_size_adj
HISTORY_ONLY = frozenset({'repeat_last', 'mean_last3', 'median_last4', 'last_size_adj', 'size_gap_eq', 'ev_min'})
PNP_WITH_SIM = {'simulation': 0.25, 'last_size_adj': 0.25, 'size_gap_eq': 0.5}
HC = {'simulation': 1 / 3, 'equation': 1 / 3, 'ensemble': 1 / 3}


def guard_active(prev_dates, target_date, changes=RULE_CHANGES):
    """True when the target round is among its type's first GUARD_ROUNDS rounds on or after the latest rule change before it.
    prev_dates: dates of the type's earlier rounds."""
    t = pd.Timestamp(target_date)
    past = [pd.Timestamp(d) for d in changes if pd.Timestamp(d) <= t]
    if not past: return False
    return sum(1 for d in prev_dates if pd.Timestamp(d) >= past[-1]) < GUARD_ROUNDS


def combine(weights, calls, guard=False):
    """Weighted mean of fixed members. All members must have a call. With the guard on, history-only members are dropped and the
    rest renormalised; if nothing is left the unguarded mean is used."""
    if any(calls.get(m) is None for m in weights): return None
    w = {m: v for m, v in weights.items() if not (guard and m in HISTORY_ONLY)} or weights
    return sum(v * float(calls[m]) for m, v in w.items()) / sum(w.values())


def pnp(calls, guard=False):
    if calls.get('simulation') is not None: return combine(PNP_WITH_SIM, calls, guard)
    return None if calls.get('size_gap_eq') is None else float(calls['size_gap_eq'])


def hc(calls):
    return combine(HC, calls)
