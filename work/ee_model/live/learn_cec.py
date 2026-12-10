"""Learn from the FIRST post-Nov 3 CEC round, once. Usage: python3 learn_cec.py
The first CEC round under the new points is the first real test of how big the rule change is. Compare its cutoff with the primary
CEC forecast made before it (structural: 3,000 -> 558, 548-568), measured as a share of the predicted jump from the last
pre-change CEC cutoff (519, Oct 15, 2026):
    form = (actual - 519) / (predicted - 519)       1 = jump exactly as predicted; 0.5 = half the jump; 1.3 = 30% bigger.
Healthcare's rule effect is a different sub-pool, so only half the surprise is transferred (a stated assumption, not data):
    kappa prior mean for hc_model.py = 1 + 0.5 * (form - 1), clipped to [0.5, 1.8]. Saved in config.json "cec_learning".
After that, each post-Nov 3 healthcare round updates kappa directly inside hc_model.py."""
import os, json, numpy as np, pandas as pd
B = os.environ.get("EE_BASE", "/home/claude"); L = f"{B}/ee_model/live"
CFG = json.load(open(f"{L}/config.json"))
if CFG.get("cec_learning"): print("CEC LEARNING: already done", CFG["cec_learning"]); raise SystemExit
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date"]).sort_values(["date", "round"])
RS = pd.Timestamp(CFG.get("rescore_date", "2026-11-03"))
post = T[(T.type == "CEC") & (T.date >= RS)]
if post.empty: print("CEC LEARNING: no post-Nov 3 CEC round yet"); raise SystemExit
r = post.iloc[0]
pre_level = float(T[(T.type == "CEC") & (T.date < RS)].crs.iloc[-1])
H = [json.loads(l) for l in open(f"{L}/forecast_history.jsonl") if l.strip()]
cands = [h for h in H if h["type"] == "CEC" and h.get("primary") and pd.Timestamp(h["made_at"]) < r.date and "by_size" in h]
if not cands: print("CEC LEARNING: no primary CEC forecast logged before the round; nothing learned"); raise SystemExit
h = max(cands, key=lambda h: pd.Timestamp(h["made_at"]))
sizes = sorted(h["by_size"], key=lambda k: float(k))
xs = np.array([float(k) for k in sizes]); ys = np.array([float(h["by_size"][k]["forecast"] if isinstance(h["by_size"][k], dict) else h["by_size"][k]) for k in sizes])
pred = float(np.interp(np.log(r.itas), np.log(xs), ys))          # interpolate on log size inside the logged sizes
# Dec 9 2026 (site build): beyond the logged sizes, extend the size effect with the slope of the two nearest logged sizes instead of
# holding it flat (larger rounds have lower cutoffs in every model and in IRCC's history). Round #458 had 6,000 invitations, above the
# largest logged size (4,000). Flat would give 553 (form 0.91, kappa 0.95); extended gives ~547 (form ~1.1, kappa ~1.05).
if np.log(r.itas) > np.log(xs[-1]) and len(xs) > 1:
    pred = float(ys[-1] + (ys[-1] - ys[-2]) / (np.log(xs[-1]) - np.log(xs[-2])) * (np.log(r.itas) - np.log(xs[-1])))
elif np.log(r.itas) < np.log(xs[0]) and len(xs) > 1:
    pred = float(ys[0] + (ys[1] - ys[0]) / (np.log(xs[1]) - np.log(xs[0])) * (np.log(r.itas) - np.log(xs[0])))
form = (float(r.crs) - pre_level) / (pred - pre_level) if pred != pre_level else 1.0
kmean = float(np.clip(1 + 0.5 * (form - 1), 0.5, 1.8))
CFG["cec_learning"] = dict(round=int(r["round"]), date=str(r.date.date()), size=int(r.itas), actual=int(r.crs), predicted=round(pred, 1),
                           pre_change_cec_cutoff=pre_level, form=round(form, 3), kappa_prior_mean=round(kmean, 3), forecast_made_at=h["made_at"],
                           note="half of the CEC surprise transferred to healthcare (assumption)")
json.dump(CFG, open(f"{L}/config.json", "w"), indent=1)
print("CEC LEARNING:", CFG["cec_learning"])
