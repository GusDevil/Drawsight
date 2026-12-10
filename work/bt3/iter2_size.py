"""Iteration 2 (Dec 1, 2026): which size will IRCC choose for the next healthcare round?
Walk-forward: each healthcare round since Feb 2024 is predicted from earlier rounds only; score = average log probability given
to the size actually chosen (higher is better), on 3 groups (small <=1500 / mid 2000-3000 / large >=3500) and on exact sizes
(500-step). Rule fixed in advance: replace the current method only if a candidate beats it on BOTH scores."""
import re, json, numpy as np, pandas as pd
D = pd.read_csv("/home/claude/ee_model/data/ircc_rounds.csv", parse_dates=["date"])
def ver(n):
    m = re.search(r"Version\s*(\d)", str(n)); return int(m.group(1)) if m else 1
C = D[(D.date >= "2023-01-01") & D.type.isin(["Healthcare", "STEM", "Trades", "Education"])].copy()
C["ver"] = C.name.map(ver); C["nth"] = C.groupby(["type", "ver"]).cumcount() + 1; C["launch"] = C.nth <= 2
H = C[C.type == "Healthcare"].reset_index(drop=True)
CAND = [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000]
def grp(s): return "small" if s <= 1500 else "mid" if s <= 3000 else "large"
def snap(s): return min(CAND, key=lambda c: abs(c - s))
def dist_from(weights_by_round, sizes, prior=1.0, within_prior=0.25, within_sizes=None):
    """group shares from weighted past rounds (+prior per group); exact sizes within a group from within_sizes (+smoothing)."""
    gw = {g: prior for g in ("small", "mid", "large")}
    for w, s in zip(weights_by_round, sizes): gw[grp(s)] += w
    gt = sum(gw.values()); p = {}
    ws = within_sizes if within_sizes is not None else sizes
    for g in gw:
        cands = [c for c in CAND if grp(c) == g]; w = {c: within_prior for c in cands}
        for s in ws:
            if grp(s) == g: w[snap(s)] += 1
        t = sum(w.values())
        for c in cands: p[c] = gw[g] / gt * w[c] / t
    return p
def M_current(i):
    past = H.iloc[:i]; same = past[past.launch == H.launch[i]]
    return dist_from([1.0] * len(same), same.itas.tolist(), within_sizes=past.itas.tolist())
def M_recency(hl):
    def f(i):
        past = H.iloc[:i]; same = past[past.launch == H.launch[i]]
        w = [0.5 ** ((i - 1 - j) / hl) for j in same.index]
        return dist_from(w, same.itas.tolist(), within_sizes=past.itas.tolist())
    return f
def M_nocontext_recency(hl):
    def f(i):
        past = H.iloc[:i]; w = [0.5 ** ((i - 1 - j) / hl) for j in past.index]
        return dist_from(w, past.itas.tolist(), within_sizes=past.itas.tolist())
    return f
def M_cross(hl):
    """group shares from healthcare + STEM + trades + education rounds (same launch status), recency-weighted by days"""
    def f(i):
        t = H.date[i]; past = C[(C.date < t) & (C.launch == H.launch[i])]
        w = [0.5 ** (((t - d).days / 365) / hl) for d in past.date]
        return dist_from(w, past.itas.tolist(), within_sizes=H.iloc[:i].itas.tolist())
    return f
def M_last(i):
    """the next round tends to resemble the last non-launch round: 50% on its group, rest as current"""
    base = M_current(i); last = H.iloc[:i]; last = last[~last.launch]
    if not len(last): return base
    g = grp(last.itas.iloc[-1]); p = {c: 0.5 * v for c, v in base.items()}
    cands = [c for c in CAND if grp(c) == g]; tot = sum(base[c] for c in cands)
    for c in cands: p[c] += 0.5 * base[c] / tot
    return p
def M_uniform(i): return {c: 1 / len(CAND) for c in CAND}
MODELS = {"current (launch context, all past rounds equal)": M_current, "uniform": M_uniform,
          "launch context, recent rounds weigh more (half-life 3)": M_recency(3), "launch context, half-life 6": M_recency(6),
          "no context, half-life 3": M_nocontext_recency(3),
          "healthcare+STEM+trades+education rounds, half-life 1 year": M_cross(1.0), "same, half-life 2 years": M_cross(2.0),
          "lean towards the last non-launch round's group": M_last}
TEST = [i for i in range(len(H)) if H.date[i] >= pd.Timestamp("2024-02-01")]
out = {}
for nm, f in MODELS.items():
    lg, le = [], []
    for i in TEST:
        p = f(i); s = snap(H.itas[i]); g = grp(H.itas[i])
        le.append(np.log(p[s])); lg.append(np.log(sum(v for c, v in p.items() if grp(c) == g)))
    out[nm] = dict(group=float(np.mean(lg)), exact=float(np.mean(le)))
    print(f"{nm:58s} groups {np.mean(lg):6.3f} | exact sizes {np.mean(le):6.3f}   (n={len(TEST)})")
print("\nactual sizes tested:", [(str(H.date[i].date()), int(H.itas[i]), "launch" if H.launch[i] else "") for i in TEST])
json.dump(out, open("/home/claude/bt3/iter2_size.json", "w"), indent=1)
# what each method says for the NEXT (non-launch) healthcare round
H.loc[len(H)] = dict(date=pd.Timestamp.today().normalize(), itas=0, launch=False, ver=int(H.ver.iloc[-1]))
for nm, f in MODELS.items():
    p = f(len(H) - 1); g = {k: round(sum(v for c, v in p.items() if grp(c) == k), 3) for k in ("small", "mid", "large")}
    print(f"next round, {nm:58s} {g}  3500: {p[3500]:.2f} 4000: {p[4000]:.2f}")
