"""Meta-layer: run several learn/unlearn settings side by side and, before each round, weight them by how well
each has done on that round type so far (discounted). Walk-forward: only earlier rounds are used."""
import numpy as np, pandas as pd, json, itertools
import adaptive as A
CONFIGS = {f"lam{lam}_ev{int(ev)}_cu{h}": dict(lam=lam, use_events=ev, use_cusum=h is not None, cusum_h=h or 99)
           for lam, ev, h in itertools.product([0.7, 0.85, 1.0], [True, False], [3.0, 6.0, None])}
runs = {name: A.run(**cfg) for name, cfg in CONFIGS.items()}
base = runs[list(runs)[0]][["k", "date", "type", "itas", "actual"]].copy()
for name, df in runs.items():
    base[name] = df["ens"].values; base[name + "_b"] = df["ens_blind"].values; base[name + "_q"] = df["q90"].values
rep = A.run(lam=1.0, use_events=False, use_cusum=False)["repeat"].values
base["repeat"] = rep
LAM_META = 0.9
mem = {}; out = []
for i, r in base.iterrows():
    names = [n for n in CONFIGS if pd.notna(r[n])]
    if not names: out.append((np.nan, np.nan, np.nan, None)); continue
    m = mem.setdefault(r.type, {})
    w = {n: (1.0 / (m[n][0] / m[n][1] + 1.0) if n in m and m[n][1] > 0 else None) for n in names}
    known = [v for v in w.values() if v is not None]; d = np.mean(known) if known else 1.0
    w = {n: (v if v is not None else d) for n, v in w.items()}; tot = sum(w.values())
    f = sum(w[n] * r[n] for n in names) / tot; fb = sum(w[n] * r[n + "_b"] for n in names) / tot
    q = sum(w[n] * r[n + "_q"] for n in names) / tot
    best = max(w, key=w.get)
    out.append((f, fb, q, best))
    for n in names:
        a = m.get(n, [0.0, 0.0]); m[n] = [LAM_META * a[0] + (r[n] - r.actual) ** 2, LAM_META * a[1] + 1]
base["meta"], base["meta_b"], base["meta_q"], base["meta_best"] = zip(*out)
base.to_pickle("meta_runs.pkl")
def summ(e):
    e = e.dropna(); return dict(n=int(len(e)), mae=round(float(e.abs().mean()), 1), w3=int(round((e.abs() <= 3).mean() * 100)), w5=int(round((e.abs() <= 5).mean() * 100)), w10=int(round((e.abs() <= 10).mean() * 100)))
ok = base[base.meta.notna()].copy()
cols = {"meta (learns how much to remember)": "meta", "single best fixed setting": None, "plain (no forgetting)": "lam1.0_ev0_cuNone", "adaptive default": "lam0.85_ev1_cu6.0", "repeat last cutoff": "repeat"}
# best single config chosen on rounds before 2020 only (honest selection), then scored on all
pre = ok[ok.date < "2020-01-01"]
bestcfg = min(CONFIGS, key=lambda n: (pre[n] - pre.actual).abs().mean())
cols["single best fixed setting"] = bestcfg
res = {}
for lab, c in cols.items():
    res[lab] = dict(all=summ(ok[c] - ok.actual), exPNP=summ(ok[ok.type != "PNP"][c] - ok[ok.type != "PNP"].actual),
                    since2023=summ(ok[ok.date >= "2023-01-01"][c] - ok[ok.date >= "2023-01-01"].actual))
res["meta_blind"] = dict(all=summ(ok.meta_b - ok.actual), exPNP=summ(ok[ok.type != "PNP"].meta_b - ok[ok.type != "PNP"].actual))
res["meta_coverage90"] = int(round(((ok.meta - ok.actual).abs() <= ok.meta_q).mean() * 100))
res["best_fixed_setting_chosen_pre2020"] = bestcfg
bytype = {}
for t, g in ok.groupby("type"):
    bytype[t] = dict(meta=summ(g.meta - g.actual), plain=summ(g["lam1.0_ev0_cuNone"] - g.actual), repeat=summ(g.repeat - g.actual))
res["by_type"] = bytype
yr = {}
for y, g in ok.groupby(ok.date.dt.year):
    yr[int(y)] = dict(meta=summ(g.meta - g.actual), repeat=summ(g.repeat - g.actual), plain=summ(g["lam1.0_ev0_cuNone"] - g.actual), exPNP_meta=summ(g[g.type != "PNP"].meta - g[g.type != "PNP"].actual))
res["by_year"] = yr
json.dump(res, open("meta_results.json", "w"), indent=1)
for lab in cols: print(f"{lab:38s} all {res[lab]['all']} | ex-PNP {res[lab]['exPNP']} | since 2023 {res[lab]['since2023']}")
print("meta blind", res["meta_blind"]); print("coverage", res["meta_coverage90"], "best fixed (pre-2020):", bestcfg)
for t, v in bytype.items(): print(f"  {t:15s} meta {v['meta']}  plain {v['plain']}  repeat {v['repeat']}")
for y, v in yr.items(): print(f"  {y} meta {v['meta']} repeat {v['repeat']} plain {v['plain']} | ex-PNP meta {v['exPNP_meta']}")
