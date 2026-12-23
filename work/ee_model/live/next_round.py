"""Next-round cutoff forecasts for every round type, using only data already in ee_model/data/ircc_rounds.csv.
Usage: python3 next_round.py [as_of_date YYYY-MM-DD] [--nolog]   -> prints the forecasts; a run for today without --nolog also writes
live/forecasts_latest.json and logs to forecast_history.jsonl (a past-dated run must not overwrite the live forecast or log).
Methods (the combination that scored best in the 2025 and 2026 walk-forward backtests):
  CEC         0.5*(pool model from the latest published snapshot) + 0.5*(simple average: level + flow + repeat)
  French      0.5*(sequential pool model) + 0.5*(adaptive meta-ensemble with partial resets)
  Healthcare  same as French, plus the healthcare bias correction (config hc_bias, +3; replaced by live errors once >=3 exist)
  PNP         median of the last 4 PNP cutoffs
  others      repeat the last cutoff of that type
Ranges = 90% of absolute misses in the 2025-2026 backtests (err90.json).
CAUTION: before the first post-Nov 3, 2026 round of a type, these are NO-CHANGE baselines (they cannot see the rescore);
use registry.json (made with the full rescore model, data_ircc/final7.py) for those rounds instead."""
import sys, os, json, itertools, importlib, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), '..', '..', 'pipeline')); import ircc_calendar as IC
from scoring_comparability import recent_source_bias
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
CFG = json.load(open(f"{L}/config.json")); ERR = json.load(open(f"{L}/err90.json"))
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"]).sort_values(["date", "round"])
args = [a for a in sys.argv[1:] if not a.startswith("--")]; LIVE = not args and "--nolog" not in sys.argv
asof = pd.Timestamp(args[0]) if args else pd.Timestamp.today().normalize()
T = T[T.date <= asof]
D = T[["date", "type", "itas", "crs"]].reset_index(drop=True)
ns = {"np": np, "pd": pd}
exec(open(f"{B}/bt/improve_cat.py").read().split("MODELS = {")[0].replace('D = pd.read_csv("draws_all.csv", parse_dates=["date"])', ''), ns)
naive, flow, level, med4 = ns["naive"], ns["flow"], ns["level"], ns["med4"]
def avg3(prev, g, n):
    v = [f(prev, g, n) for f in (level, flow, naive)]; v = [x for x in v if x is not None]; return float(np.mean(v))
# Source-specific live bias: mean comparable error of the last 6 rounds, if >= 3.
LOG = f"{L}/accuracy_all.csv"
live = pd.read_csv(LOG) if os.path.exists(LOG) else pd.DataFrame(columns=["type", "error", "source", "round"])
if "error" not in live.columns: live["error"] = np.nan  # rows with no pre-round forecast (e.g. unforecast PNP) carry no error
def live_bias(t):
    return recent_source_bias(live, t, "next_round")
BANDS = [("0-300", 0, 300, "dd17"), ("301-350", 301, 350, "dd16"), ("351-400", 351, 400, "dd15"), ("401-410", 401, 410, "dd14"), ("411-420", 411, 420, "dd13"),
         ("421-430", 421, 430, "dd12"), ("431-440", 431, 440, "dd11"), ("441-450", 441, 450, "dd10"), ("451-460", 451, 460, "dd8"), ("461-470", 461, 470, "dd7"),
         ("471-480", 471, 480, "dd6"), ("481-490", 481, 490, "dd5"), ("491-500", 491, 500, "dd4"), ("501-600", 501, 600, "dd2"), ("601-1200", 601, 1200, "dd1")]
def snapshots(since):
    w = T[(T.date >= since) & T["asof"].notna() & (T["dd18"] > 0)].drop_duplicates("asof").sort_values("asof")   # zero bands: no table
    S = pd.DataFrame({"band": [b[0] for b in BANDS], "lo": [b[1] for b in BANDS], "hi": [b[2] for b in BANDS]})
    for _, s in w.iterrows(): S[s["asof"].strftime("%Y-%m-%d")] = [int(s[b[3]]) for b in BANDS]
    return S
def next_date(t):
    nd = CFG.get("next_dates", {}).get(t)
    def on_open_day(d):
        d = pd.Timestamp(d)
        while not IC.is_draw_day(d): d += pd.Timedelta(days=1)
        return d
    if nd and pd.Timestamp(nd) > asof: return on_open_day(nd)
    prev = D[D.type == t]; g = prev.date.diff().dt.days.dropna().values[-3:]
    d = prev.date.iloc[-1] + pd.Timedelta(days=int(np.median(g)) if len(g) else 14)
    return on_open_day(max(d, asof + pd.Timedelta(days=1)))
out = {"as_of": str(asof.date()), "last_round": int(T["round"].max()), "last_round_date": str(T.date.max().date()), "types": {}}
# ---------------- CEC pool model (poolcore, run in a scratch work dir)
work = f"{L}/work"; os.makedirs(work, exist_ok=True)
t_cec = next_date("CEC"); since = T.date.max() - pd.Timedelta(days=600)
dd = D[D.date >= since].copy(); dd = pd.concat([dd, pd.DataFrame([dict(date=t_cec, type="CEC", itas=CFG["sizes"]["CEC"][0], crs=0)])])
dd.to_csv(f"{work}/draws_all.csv", index=False); snapshots(since).to_csv(f"{work}/snapshots_all.csv", index=False)
cwd = os.getcwd(); os.chdir(work); sys.path.insert(0, f"{B}/bt")
pc = importlib.import_module("poolcore"); os.chdir(cwd)
i = len(pc.CEC) - 1
Rf, Lf, R0, ntr, res = pc.fit_cec(i)
prevC = D[D.type == "CEC"]; gC = (t_cec - prevC.date.iloc[-1]).days
cec = {}
for n in CFG["sizes"]["CEC"] + CFG.get("extra_sizes", {}).get("CEC", []):
    c = pc.cec_case(i, size_override=n); pool = pc.cec_pool(c["snap"], c["last_cut"], c["days_since"], c["events"], Rf, Lf)[-1]
    a = avg3(prevC, gC, n); f = 0.5 * (pool + a); b = live_bias("CEC"); f = f - b if b is not None else f
    cec[n] = dict(forecast=round(f, 1), low=round(f - ERR["CEC"]), high=round(f + ERR["CEC"]), pool=int(pool), simple_avg=round(a, 1), snapshot=str(c["snap"].date()))
out["types"]["CEC"] = dict(date=str(t_cec.date()), by_size=cec, live_bias=live_bias("CEC"))
# ---------------- sequential pool models (French, healthcare) + adaptive meta
src = open(f"{B}/bt/seq_models.py").read()
X = np.arange(0, 1201)
lastsnap = T[T["asof"].notna() & (T["dd18"] > 0)].sort_values("asof").iloc[-1]
def shape_last():
    d = np.zeros(X.shape)
    for name, lo, hi, k in BANDS:
        if name in ("601-1200", "501-600"): continue
        d[lo:hi + 1] = float(lastsnap[k]) / (hi - lo + 1)
    return d / d[470]
g = {"np": np, "X": X, "SHAPE": shape_last()}
exec(src[src.index("def draw"):src.index("GRIDS")].replace('SHAPE = shape_from("2025-12-14")', "").replace("def shape_from", "def _unused"), g)
GRIDS = {"French": dict(rho=[90, 130, 180, 250, 350, 500, 700], R=np.arange(400, 3001, 100), L=[15, 25, 40, 60, 90]),
         "Healthcare": dict(rho=[60, 100, 150, 220, 300, 420, 600], R=np.arange(100, 1501, 50), L=[5, 10, 20, 35, 60])}
PRIOR = {"French": (1600, 50), "Healthcare": (350, 15)}
sys.path.insert(0, f"{B}/hist"); os.chdir(f"{B}/hist"); A = importlib.import_module("adaptive3"); os.chdir(cwd)
Rall = pd.read_csv(f"{B}/hist/ee_rounds_all.csv", parse_dates=["date"]); Rall = Rall[Rall.date <= asof]
fut = []
for t in ("French", "Healthcare", "PNP"):
    fut.append(dict(round="F" + t, date=next_date(t), type=t, name="future", itas=CFG["sizes"].get(t, [int(D[D.type == t].itas.iloc[-1])])[len(CFG["sizes"].get(t, [0])) // 2], crs=np.nan, rnum=10 ** 6))
fut.append(dict(round="FCEC", date=t_cec, type="CEC", name="future", itas=3000, crs=np.nan, rnum=10 ** 6))
A.R = pd.concat([Rall, pd.DataFrame(fut)]).sort_values(["date", "rnum"]).reset_index(drop=True)
CONFIGS = {f"lam{l}_ev{int(e)}_cu{h}": dict(lam=l, use_events=e, use_cusum=h is not None, cusum_h=h or 99, minkeep=3, shrink=0.3)
           for l, e, h in itertools.product([0.7, 0.85, 1.0], [True, False], [3.0, 6.0, None])}
runs = {k: A.run(**c) for k, c in CONFIGS.items()}
base = runs[list(runs)[0]][["date", "type", "actual"]].copy()
for k, df in runs.items(): base[k] = df["ens"].values
mem = {}; metas = []
for _, r in base.iterrows():
    names = [k for k in CONFIGS if pd.notna(r[k])]
    if not names: metas.append(np.nan); continue
    m = mem.setdefault(r.type, {})
    w = {k: (1.0 / (m[k][0] / m[k][1] + 1.0) if k in m and m[k][1] > 0 else None) for k in names}
    kn = [v for v in w.values() if v is not None]; dflt = np.mean(kn) if kn else 1.0
    w = {k: (v if v is not None else dflt) for k, v in w.items()}; tot = sum(w.values())
    metas.append(sum(w[k] * r[k] for k in names) / tot)
    if pd.notna(r.actual):
        for k in names:
            a = m.get(k, [0.0, 0.0]); m[k] = [0.9 * a[0] + (r[k] - r.actual) ** 2, 0.9 * a[1] + 1]
base["meta"] = metas
meta_next = {t: float(base[(base.type == t) & base.actual.isna()].meta.iloc[-1]) for t in ("French", "Healthcare", "PNP", "CEC")}
for kind in ("French", "Healthcare"):
    G = D[D.type == kind].reset_index(drop=True); O = pd.Timestamp(CFG["seq_origin"][kind]); o = G[G.date == O].index[0]; oc = int(G.crs[o])
    rounds = G.iloc[o + 1:].reset_index(drop=True); tn = next_date(kind)
    ev = [((r.date - O).days, int(r.itas)) for r in rounds.itertuples()]
    C = D[(D.type == "CEC") & (D.date > O)]; cuts = [((r.date - O).days, int(r.crs)) for r in C.itertuples()] if kind == "Healthcare" else None
    k = len(rounds); best = None; R0_, L0_ = PRIOR[kind]
    for rho in GRIDS[kind]["rho"]:
        for Rr in GRIDS[kind]["R"]:
            for Ll in GRIDS[kind]["L"]:
                o_ = g["run"](kind, oc, ev + [((tn - O).days, 1000)], rho, Rr, Ll, cuts)
                err = sum((o_[j] - rounds.crs[j]) ** 2 for j in range(k)) + ((Rr - R0_) / (R0_ * 0.6)) ** 2 + ((Ll - L0_) / (L0_ * 0.8)) ** 2
                if best is None or err < best[0]: best = (err, rho, Rr, Ll)
    prev = D[D.type == kind]; gk = (tn - prev.date.iloc[-1]).days; mid = CFG["sizes"][kind][len(CFG["sizes"][kind]) // 2]
    bias = live_bias(kind); bias = bias if bias is not None else (-CFG["hc_bias"] if kind == "Healthcare" else 0.0)
    by = {}
    for n in CFG["sizes"][kind] + CFG.get("extra_sizes", {}).get(kind, []):
        seq = g["run"](kind, oc, ev + [((tn - O).days, n)], best[1], best[2], best[3], cuts)[-1]
        meta_n = meta_next[kind] + (avg3(prev, gk, n) - avg3(prev, gk, mid))
        f = 0.5 * (seq + meta_n) - bias
        by[n] = dict(forecast=round(f, 1), low=round(f - ERR[kind]), high=round(f + ERR[kind]), seq=int(seq), adaptive=round(meta_n, 1))
    out["types"][kind] = dict(date=str(tn.date()), by_size=by, bias_applied=-bias, seq_origin=str(O.date()), seq_params=dict(rho=best[1], R=float(best[2]), L=best[3]))
prev = D[D.type == "PNP"]; tn = next_date("PNP"); f = med4(prev, 0, 0)
out["types"]["PNP"] = dict(date=str(tn.date()), forecast=round(f, 1), low=round(f - ERR["PNP"]), high=round(f + ERR["PNP"]))
for t in sorted(set(D[D.date >= asof - pd.Timedelta(days=365)].type) - {"CEC", "French", "Healthcare", "PNP"}):
    prev = D[D.type == t]; f = float(prev.crs.iloc[-1])
    out["types"][t] = dict(last_date=str(prev.date.iloc[-1].date()), forecast=f, low=round(f - ERR["other"]), high=round(f + ERR["other"]), method="repeat last")
rs = pd.Timestamp(CFG["rescore_date"])
for t, v in out["types"].items():
    first_after = ((D.type == t) & (D.date >= rs)).any()
    v["post_rescore_rounds_seen"] = bool(first_after)
    if not first_after and pd.Timestamp(v.get("date", v.get("last_date"))) >= rs:
        v["warning"] = "no-change baseline: no post-Nov 3 round of this type yet; use registry.json (rescore model) for this round"
if LIVE: json.dump(out, open(f"{L}/forecasts_latest.json", "w"), indent=1, default=str)
# log every forecast so the next round can be scored against what was said before it happened
with open(f"{L}/forecast_history.jsonl", "a") if LIVE else open(os.devnull, "w") as fh:
    for t, v in out["types"].items():
        rec = dict(made_at=str(asof.date()), source="next_round", type=t, expected_date=v.get("date", v.get("last_date")), baseline_only=("warning" in v))
        rec["by_size"] = {str(k): dict(forecast=x["forecast"], low=x["low"], high=x["high"]) for k, x in v["by_size"].items()} if "by_size" in v else {"any": dict(forecast=v["forecast"], low=v["low"], high=v["high"])}
        fh.write(json.dumps(rec) + "\n")
print(json.dumps(out, indent=1, default=str))
