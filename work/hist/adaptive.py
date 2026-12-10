"""Self-correcting forecaster for Express Entry cutoffs, run walk-forward over every round since 2015.

Learn:   several simple forecasters per round type; combine them with weights from their recent accuracy
         (inverse discounted squared error, Bates-Granger), updated after every round.
Unlearn: old errors fade (forgetting factor); a rule or regime event from the policy timeline, or a run of
         unusually large errors (CUSUM), resets the learning window so pre-break patterns stop counting.
Rerun:   prediction ranges come from the model's own recent misses (conformal), so stated ranges stay honest.
"""
import numpy as np, pandas as pd, json, sys

R = pd.read_csv("ee_rounds_all.csv", parse_dates=["date"]).sort_values(["date", "rnum"]).reset_index(drop=True)
EV = pd.read_csv("policy_events.csv", parse_dates=["date"])
BREAK_EVENTS = EV[EV.tag.isin(["rule", "regime"])].date.tolist()
FAMILY = {"General": "MAIN", "CEC": "MAIN", "FSW": "MAIN"}
fam = lambda t: FAMILY.get(t, t)

def flow(prev, g, n):
    if len(prev) < 4: return None
    p = prev.iloc[-11:]
    gg = p.date.diff().dt.days.values[1:]; nn = p.itas.values[1:].astype(float); dT = p.crs.diff().values[1:]
    A = np.c_[gg, -nn]; c, *_ = np.linalg.lstsq(A, dT, rcond=None)
    if c[0] < 0 or c[1] < 0: return None
    return prev.crs.iloc[-1] + c[0] * g - c[1] * n

def level(prev, g, n):
    if len(prev) < 5: return None
    p = prev.iloc[-11:]
    gg = p.date.diff().dt.days.values[1:]; nn = p.itas.values[1:] / 1000; T = p.crs.values[1:]
    A = np.c_[np.ones(len(T)), np.log(np.maximum(gg, 1)), -nn]; c, *_ = np.linalg.lstsq(A, T, rcond=None)
    if c[1] < 0 or c[2] < 0: return None
    return c[0] + c[1] * np.log(max(g, 1)) - c[2] * n / 1000

def sizeadj(prev, g, n):
    if len(prev) < 4: return None
    p = prev.iloc[-21:]
    x = np.log(p.itas.values[1:] / p.itas.values[:-1]); dT = p.crs.diff().values[1:]
    if np.sum(x ** 2) < 1e-6: return prev.crs.iloc[-1]
    k = -np.sum(x * dT) / np.sum(x ** 2)
    if k < 0: return None
    return prev.crs.iloc[-1] - k * np.log(n / prev.itas.iloc[-1])

def run(lam=0.85, use_events=True, use_cusum=True, cusum_h=5.0, verbose=False):
    state = {}   # per type: window_start date, error memory per forecaster, cusum, ens errors
    out = []
    for k, r in R.iterrows():
        t = r.type; f = fam(t)
        hist = R.iloc[:k]
        st = state.setdefault(t, dict(start=pd.Timestamp("2000-01-01"), mem={}, s=0.0, errs=[]))
        same_all = hist[hist.type == t]
        related = hist[hist.type.map(fam) == f]
        if len(same_all) == 0 and len(related) == 0:
            out.append(dict(k=k, date=r.date, type=t, itas=r.itas, actual=r.crs, ens=None)); continue
        last_same = same_all.iloc[-1] if len(same_all) else None
        # event-based unlearning: a rule/regime event since this type's last round
        ev_flag = False
        if use_events and last_same is not None:
            evs = [e for e in BREAK_EVENTS if last_same.date < e <= r.date]
            if evs:
                ev_flag = True; st["start"] = max(evs); st["mem"] = {}; st["s"] = 0.0
        same = same_all[same_all.date >= st["start"]]
        anchor = same_all if len(same) == 0 else same          # persistence still uses the last known cutoff
        g = (r.date - (last_same.date if last_same is not None else related.iloc[-1].date)).days
        fc = {}
        fc["repeat"] = float(last_same.crs) if last_same is not None else float(related.iloc[-1].crs)
        if f == "MAIN" and len(related): fc["family"] = float(related.iloc[-1].crs)
        for name, fn in (("flow", flow), ("level", level), ("size", sizeadj)):
            v = fn(same, g, r.itas) if len(same) else None
            if v is not None and np.isfinite(v): fc[name] = float(v)
        # blind versions (size unknown: median of last 3 same-type sizes)
        nb = float(np.median(anchor.itas.values[-3:])) if len(anchor) else float(r.itas)
        fb = {}
        for name in fc:
            if name in ("repeat", "family"): fb[name] = fc[name]
            else:
                fn = {"flow": flow, "level": level, "size": sizeadj}[name]
                v = fn(same, g, nb); fb[name] = float(v) if v is not None and np.isfinite(v) else fc["repeat"]
        # weights from discounted squared errors (Bates-Granger), forgetting factor lam
        w = {}
        for name in fc:
            m = st["mem"].get(name)
            w[name] = 1.0 / (m[0] / m[1] + 1.0) if m and m[1] > 0 else None
        known = [x for x in w.values() if x is not None]
        default = np.mean(known) if known else 1.0
        w = {n: (x if x is not None else default) for n, x in w.items()}
        tot = sum(w.values())
        ens = sum(w[n] * fc[n] for n in fc) / tot
        ensb = sum(w[n] * fb[n] for n in fc) / tot
        # conformal-style range: 90th percentile of this type's recent absolute ensemble errors
        recent = [abs(e) for e in st["errs"][-25:]]
        if len(recent) >= 6: q = float(np.quantile(recent, 0.9))
        else:
            pool = [abs(o["err"]) for o in out[-60:] if o.get("err") is not None]
            q = float(np.quantile(pool, 0.9)) if len(pool) >= 10 else 10.0
        if ev_flag: q *= 1.5
        err = ens - r.crs
        out.append(dict(k=k, date=r.date, type=t, itas=int(r.itas), actual=int(r.crs), ens=ens, ens_blind=ensb, err=err,
                        err_blind=ensb - r.crs, repeat=fc["repeat"], q90=q, event=ev_flag, weights={n: round(w[n] / tot, 2) for n in w}))
        # learn: update discounted error memory of each forecaster
        for name in fc:
            m = st["mem"].get(name, [0.0, 0.0])
            st["mem"][name] = [lam * m[0] + (fc[name] - r.crs) ** 2, lam * m[1] + 1.0]
        st["errs"].append(err)
        # data-based unlearning: CUSUM on standardized absolute errors
        if use_cusum:
            scale = max(2.0, float(np.median([abs(e) for e in st["errs"][-10:]])))
            st["s"] = max(0.0, st["s"] + abs(err) / scale - 1.0)
            if st["s"] > cusum_h:
                st["start"] = r.date; st["mem"] = {}; st["s"] = 0.0
                out[-1]["cusum_break"] = True
    return pd.DataFrame(out)

if __name__ == "__main__":
    full = run()
    plain = run(lam=1.0, use_events=False, use_cusum=False)
    full.to_pickle("adaptive_full.pkl"); plain.to_pickle("adaptive_plain.pkl")
    def era(d):
        y = d.year
        return {2015: "2015-16 launch", 2016: "2015-16 launch", 2017: "2017-19 steady all-program", 2018: "2017-19 steady all-program",
                2019: "2017-19 steady all-program", 2020: "2020 COVID", 2021: "2021 CEC surge, then pause", 2022: "2022 PNP-only, then restart",
                2023: "2023 categories begin", 2024: "2024 caps and CEC focus", 2025: "2025 reforms", 2026: "2026"}[y]
    def summ(df, col):
        e = df[col].dropna()
        return dict(n=len(e), mae=round(e.abs().mean(), 1), w3=round((e.abs() <= 3).mean() * 100), w5=round((e.abs() <= 5).mean() * 100), w10=round((e.abs() <= 10).mean() * 100))
    f = full[full.ens.notna()].copy(); p = plain[plain.ens.notna()].copy()
    f["rep_err"] = f.repeat - f.actual; f["era"] = f.date.map(era); p["era"] = p.date.map(era)
    f["covered"] = f.err.abs() <= f.q90
    res = {"all": dict(adaptive=summ(f, "err"), adaptive_blind=summ(f, "err_blind"), plain=summ(p, "err"), repeat=summ(f, "rep_err"),
                       coverage90=round(f.covered.mean() * 100))}
    nonpnp = f[f.type != "PNP"]; nonpnp_p = p[p.type != "PNP"]
    res["excluding PNP"] = dict(adaptive=summ(nonpnp, "err"), plain=summ(nonpnp_p, "err"), repeat=summ(nonpnp, "rep_err"), coverage90=round(nonpnp.covered.mean() * 100))
    res["by_era"] = {e: dict(adaptive=summ(g, "err"), repeat=summ(g, "rep_err"), plain=summ(p[p.era == e], "err"), coverage90=round(g.covered.mean() * 100))
                     for e, g in f.groupby("era", sort=False)}
    res["by_type"] = {t: dict(adaptive=summ(g, "err"), repeat=summ(g, "rep_err"), plain=summ(p[p.type == t], "err")) for t, g in f.groupby("type")}
    res["cusum_breaks"] = [(str(r.date.date()), r.type) for r in full.itertuples() if getattr(r, "cusum_break", False) is True]
    json.dump(res, open("adaptive_results.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))
