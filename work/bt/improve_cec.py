"""CEC: test model variants walk-forward; pick on Jan-Jun 2026, score on Jul-Oct 2026.
Also a 4-week-horizon test that mimics the Nov forecast (forecast from a snapshot >= 26 days old)."""
import numpy as np, pandas as pd, json
import poolcore as pc
from poolcore import CEC, cec_case, cec_pool, cec_R0, latest_snapshot, PUB, SNAPS

GR = np.arange(300, 2501, 50); GL = np.arange(3, 31, 1)

def fit(train_idx, t, window, sdR, sdL, delta):
    pc.DELTA = delta
    cases = [(cec_case(j), CEC.crs[j]) for j in train_idx if cec_case(j) is not None][-window:]
    R0 = cec_R0(t); best = None
    for R in GR:
        for L in GL:
            err = sum((cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], R, L)[-1] - o) ** 2 for c, o in cases)
            err += ((R - R0) / sdR) ** 2 + ((L - 10) / sdL) ** 2
            if best is None or err < best[0]: best = (err, R, L)
    return best[1], best[2]

VARIANTS = {
    "base (window 8, turnover 4%)": dict(window=8, sdR=400, sdL=10, delta=0.04),
    "window 4": dict(window=4, sdR=400, sdL=10, delta=0.04),
    "window 12": dict(window=12, sdR=400, sdL=10, delta=0.04),
    "turnover 2%": dict(window=8, sdR=400, sdL=10, delta=0.02),
    "turnover 6%": dict(window=8, sdR=400, sdL=10, delta=0.06),
    "looser priors": dict(window=8, sdR=1000, sdL=25, delta=0.04),
}
idx26 = [i for i in range(len(CEC)) if CEC.date[i].year == 2026]
out = {}
for name, v in VARIANTS.items():
    rows = []
    for i in idx26:
        R, L = fit(range(i), CEC.date[i], **v)
        pc.DELTA = v["delta"]
        c = cec_case(i); known = cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], R, L)[-1]
        prev = CEC.iloc[:i]
        sizes = prev.itas.values
        cb = cec_case(i, size_override=int(sizes[-1])); blind_last = cec_pool(cb["snap"], cb["last_cut"], cb["days_since"], cb["events"], R, L)[-1]
        cm = cec_case(i, size_override=int(np.median(sizes[-3:]))); blind_med3 = cec_pool(cm["snap"], cm["last_cut"], cm["days_since"], cm["events"], R, L)[-1]
        rows.append(dict(date=str(CEC.date[i].date()), actual=int(CEC.crs[i]), naive=int(prev.crs.values[-1]), known=int(known),
                         blind_last=int(blind_last), blind_med3=int(blind_med3)))
    out[name] = rows
    e = np.array([r["known"] - r["actual"] for r in rows])
    print(f"{name:30s} MAE {np.abs(e).mean():.2f}  dev {np.abs(e[:10]).mean():.2f}  hold {np.abs(e[10:]).mean():.2f}  bias {e.mean():+.2f}")

# bias correction (walk-forward: subtract mean of the previous 6 out-of-sample errors), on the base variant
base = out["base (window 8, turnover 4%)"]
errs = []
for k, r in enumerate(base):
    prior = [b["known"] - b["actual"] for b in base[max(0, k - 6):k]]
    r["known_bc"] = r["known"] - (np.mean(prior) if len(prior) >= 3 else 0.0)
# blind ensembles
for r in base:
    r["blind_avg"] = (r["blind_last"] + r["naive"]) / 2
    r["blind_med3_avg"] = (r["blind_med3"] + r["naive"]) / 2
json.dump(out, open("cec_variants.json", "w"), indent=1)
def show(key):
    e = np.array([r[key] - r["actual"] for r in base])
    within3 = np.mean(np.abs(e) <= 3.0001); within5 = np.mean(np.abs(e) <= 5.0001)
    print(f"  {key:15s} MAE {np.abs(e).mean():.2f} dev {np.abs(e[:10]).mean():.2f} hold {np.abs(e[10:]).mean():.2f} | within3 {within3:.0%} (hold {np.mean(np.abs(e[10:])<=3.0001):.0%}) within5 {within5:.0%}")
for k in ["known", "known_bc", "naive", "blind_last", "blind_med3", "blind_avg", "blind_med3_avg"]: show(k)

# ---------- 4-week-horizon test (the Nov setting): snapshot published >= 26 days before the round
H = []
for i in idx26:
    t = CEC.date[i]
    ok = [s for s in SNAPS if PUB[s] <= t - pd.Timedelta(days=26)]
    if not ok: continue
    s = max(ok)
    prevc = CEC[CEC.date <= s]
    if len(prevc) == 0: continue
    last = prevc.iloc[-1]
    between = CEC[(CEC.date > s) & (CEC.date < t)]
    ev = [((r.date - s).days, int(r.itas)) for r in between.itertuples()] + [((t - s).days, int(CEC.itas[i]))]
    train = [j for j in range(i) if CEC.date[j] < PUB[s]]
    R, L = fit(train, PUB[s], **VARIANTS["base (window 8, turnover 4%)"])
    pc.DELTA = 0.04
    T = cec_pool(s, int(last.crs), (s - last.date).days, ev, R, L)[-1]
    H.append(dict(date=str(t.date()), snapshot=str(s.date()), horizon=(t - s).days, n_between=len(between), pred=int(T), actual=int(CEC.crs[i])))
eh = np.array([h["pred"] - h["actual"] for h in H])
print("horizon test n=%d horizon %d-%d days: MAE %.2f bias %+.2f sd %.2f within3 %.0f%% within5 %.0f%%" % (
    len(H), min(h["horizon"] for h in H), max(h["horizon"] for h in H), np.abs(eh).mean(), eh.mean(), eh.std(ddof=1), 100*np.mean(np.abs(eh)<=3), 100*np.mean(np.abs(eh)<=5)))
for h in H: print(h)
json.dump(dict(base=base, horizon=H), open("cec_improve.json", "w"), indent=1)
