"""v8c (Dec 23 2026): v8b with IRCC's Oct 19 2026 healthcare counts recomputed on the official 2026 healthcare list
(category_lists_official.json HC_2026, 37 codes incl. physicians). v8 had used 38 codes: the list plus 33109 (other assisting
occupations in support of health services), which IRCC's list does not have (790 people on Oct 19).
Runs in the model store, not from this repository alone: it imports nov22/hc_post.py (structural posterior post_theta.npy /
post_w.npy), hc_dist/hc_bands3.py and data_ircc/final7.py (run from data_ircc/). Rebuilt Dec 23: v8b reproduced the live file
exactly before this change. Output -> ee_model/live/hc_rule_effect.json."""
"""v8b (Dec 8, 11:30): v8 plus a check against the same table above 500: each simulated world's healthcare count at 501-550 on
Oct 19 (eligible arrivals since Sep 4 after the Sep/Oct CEC rounds) is compared with IRCC's 442 x g (g = U(0.8, 1.0): eligible part,
lower above 475 because ineligible people are never cleared there), sd 80 (rounding, suppressed cells, timing, model shape; sd 60 -> +10/+11, sd 100 -> +11/+12 at 3,500). Worlds are resampled by
that likelihood (the v8 worlds put ~590 there, so heavy tails above 500 were too common).
v8 (Dec 8, 2026): inputs anchored to IRCC's customized pool table (pool by program x primary occupation x 50-point CRS range,
Oct 19 2026, request RTS000000043447):
 (1) healthcare share of the stock below 475 is no longer one U(0.09, 0.17) number: <=400 0.175*f, 401-450 0.164*f (IRCC: 17.5% / 16.4%
     primary occupation), and 451-475 set per path so that healthcare at 451-500 on Oct 19 equals IRCC's 10,255 x f, after the path's own
     arrivals at 476-500 since Sep 4 (Sep 4 cleared everyone eligible above 475) and the ineligible part that piles up above 475 for its
     whole stay (120-240 days). f = U(0.85, 1.0): share of primary-occupation healthcare
     that meets the category's 12-month rule (primary occupation = the occupation of the qualifying experience, so f is high).
 (2) CEC-eligible share of healthcare above the CEC cutoff: U(0.85, 0.95) (IRCC: 92% of healthcare at 501-550 is CEC; v7b U(0.45, 0.62)).
 (3) near-cutoff gainer share U(0.085, 0.115) (IRCC: in-Canada listed healthcare = 10.6% of healthcare at 451-500, 8.0% at 401-450 =
     0.75x, 3.0% at 351-400 = 0.28x); profile multipliers 0.75 / 0.28 (were 0.7 / 0.45). Tiers: IRCC 2024/25/26 plus the table's own split.
Everything else as v7b (header below)."""
"""v7b (Dec 2, 2026, 19:30): v7 FINAL plus (1) candidates who enter BELOW 475 after Oct 28 (they were missing: the sim only tracked
arrivals above 475, so after Nov 3 the newcomers lifted past the cutoff by +20/+40/+70 were never counted; this ran toward a lower cutoff).
Density at 466-475 = 2.57/point/day (measured 1.67 in the Nov 14 2025 - Feb 20 2026 window, IRCC pool counts, x 1/0.65 for the Jun-Sep
level) x arrival level x U(0.7, 1.3); 400-465 = that x U(0.15, 0.55): healthcare stock there is ~115-245 per point (Oct 25 whole-pool
bands x share 0.096-0.168) and people stay ~180-270 days, so 0.4-1.4 per point per day (first run used 0.8-1.5x: far too high). (2) Effects at every likely round date to Feb 18, 2027, with CEC
rounds every two weeks in both worlds (change world: cutoffs T1, T2, T3 from cec_cuts, then held at T3). no_cec = no CEC round at all.
v7 FINAL (Dec 2, 2026, after independent review 2). Changes vs the pre-review v7 (kept as export_rule_effect_v7_prereview.py):
(a) Sep 4 invitee bands corrected with the control-band method (review_v7/rederive2.py: bands below the cutoff that a 475 round cannot
    touch still showed 'removals', i.e. window noise shared across bands; leave-one-out error of the 471-500 total 315 -> 213):
    476-480/481-490/491-500 = 989/986/563 drawn jointly (sd 140/122/97, correlated), above-500 = 3,500 minus the bands (~962).
(b) Two-stock CEC mechanics: a CEC round removes only the CEC-eligible part above its cutoff (old code multiplied the whole stock by
    (1-csh) at every round, stripping non-eligible people repeatedly; error since v1, worth ~0.6-1.4 points).
Result at 3,500 ITAs: +8 (p10-p90 5-12) CEC-first, +9 no CEC (v6: +13/+15; pre-review v7: +7/+8).
v7 (Dec 2, 2026, evening): arrival SHAPE above 475 replaced by the one IRCC's own pool snapshots measure.
recon/hc_invitee_bands.py: the whole-pool band counts before/after each healthcare round show who the round took. The three 475 rounds
(Jul 22 2025, Jun 25 2026, Sep 4 2026) agree: ~33% of invitees at 475-480, ~33% at 481-490, ~19% at 491-500, ~14% above 500.
v6's shape (scale 35 from 440) put 13/21/16/49%: too few people just above the cutoff, too many above 500.
New shape (recon/fit_shape.py): per point per day 3.25 (476-480), 1.57 (481-490), 0.89 (491-500), then 0.66*exp(-(x-501)/15),
fitted so the Sep 4 stock under the same CEC skimming matches IRCC's measured bands. Each path samples the measured band counts with their noise, the above-500 mass (617 +/- 180) and tail scale 10-35. Level uncertain: x U(0.7, 1.3) per path
(Feb-Jun ran ~0.6x the Jun-Sep rate; nothing yet measures Sep-Dec). Everything else as v6.
v6 (Dec 2, 2026, after the independent review): (1) healthcare share below 475 U(0.09, 0.17) = all applicable rounds
(bt3/hc_implied_share2.py: 0.096-0.168 at measured arrival rates; v5 used 0.12-0.18 from two rounds); (2) experience gainers kept as a
separate stock that CEC rounds clear fully (they are CEC-eligible; v5 skimmed them at csh); (3) reading B weighted once (v5: 0.27%
effective instead of 5%).
v5 (Dec 1, 20:40): healthcare share of the pool just below the cutoff now U(0.12, 0.18) (was U(0.09, 0.13)).
Evidence (bt3/hc_bt.py, bt3/hc_implied_share.csv): the two short-gap rounds that reached below the previous cutoff (Aug 19 and
Nov 14, 2025) imply 0.16 and 0.14 at the arrival rate measured from neighbouring rounds (38-40/day), 0.12-0.19 across the full
measured range (32-49/day). The old range was anchored to a 21,500 total taken from a modelled table, not IRCC data.
This raises the rule effect by ~1.7 points (toward a higher cutoff).
v4 (Dec 1). PAIRED design: each simulated post-change world is compared with a no-change world that uses the same
healthcare pool share, CEC-eligible share and French removal (v3 compared every path with ONE whole-point baseline median, which can
jump a full point when an input range moves).
IRCC-data anchoring: near-cutoff gainer share, in-Canada share and +20/+40/+70 split now drawn from IRCC's own
EE-candidates-by-occupation data year by year (2024, 2025, Jan-Aug 2026; in-Canada physicians excluded as before):
 near 12.6/14.7/9.9% -> U(0.099, 0.147) (was U(0.08, 0.16)); in-Canada share above the CEC cutoff kept at U(0.45, 0.62): IRCC's 45.0/55.9/45.9% is the mix of ALL healthcare invitees, not of
 those above ~520, where in-Canada candidates (Canadian-experience points) are likely over-represented; narrowing it to 0.56 was tested
 (moves the effect ~1 point toward a lower cutoff) and rejected as unsupported by the data;
 tiers sampled from each year's split (was fixed 2025+26 pooled 17/76/7).
Previous header follows.
v2 (Dec 1 audit): rule-change effect on the healthcare cutoff, measured against the CORRECT no-change world.
Fix: the no-change world now keeps IRCC's usual CEC cadence through the pause (CEC at ~521 on Oct 29, Nov 12, Nov 26, Dec 8),
because the data level model was fit on rounds with that usual cadence. v1 compared against a world with only a Dec 8 CEC round,
which left high scorers in the baseline and understated the effect (toward a lower cutoff).
Also: CEC-eligible share of healthcare above the CEC cutoff widened to U(0.45, 0.62) (IRCC invitee data: 53-56% in Canada)."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/nov22")
import hc_post as P
D = pd.Timestamp
H = P.H; TH, W = P.TH, P.W; rng = np.random.default_rng(1201)
ABL = set(os.environ.get("ABL", "").split(","))   # ablation: old7b_share, old7b_csh, old7b_near
def _gp(near=0.12):   # v8: IRCC Oct 19 table: 0.28x below 400, 0.75x at 400-449
    g = np.zeros(H["X"].shape); g[:400] = near * 0.28; g[400:450] = near * 0.75; g[450:] = near; return g
if "old7b_near" not in ABL: H["gain_profile"] = _gp
_X = H["X"]; _D = np.zeros(_X.shape)
# v7 measurement uncertainty: band counts of the Sep 4 round (IRCC snapshots) with their window noise (sd 129/100/73), and the
# above-500 mass (residual 557, +~60 for physicians invited the day before, sd 180), with tail scale L unknown (10-35).
_CEC = [(D(2026,7,7),517),(D(2026,7,21),516),(D(2026,8,5),516),(D(2026,8,18),523),(D(2026,9,1),521)]
def _resp(L, csh):   # Sep 4 stock above 500 from a unit tail, same skimming mechanics as the sim
    d = np.zeros(_X.shape); d[501:] = np.exp(-(_X[501:] - 501) / L); s = np.zeros(_X.shape); se = np.zeros(_X.shape); t = D(2026,6,25)
    for day, cut in _CEC + [(D(2026,9,4), None)]:
        s += d * (day - t).days; se += csh * d * (day - t).days; t = day
        if cut: s[cut:] -= se[cut:]; se[cut:] = 0
    return s[501:].sum()
def _set_shape(prm):
    b1, b2, b3, tl, L = prm["b1"], prm["b2"], prm["b3"], prm["tail"], prm["L"]
    _D[:] = 0; _D[476:481] = b1 / 71 / 5; _D[481:491] = b2 / 71 / 10; _D[491:501] = b3 / 71 / 10
    _D[501:] = tl / _resp(L, prm["csh"]) * np.exp(-(_X[501:] - 501) / L)
H["_lvl"] = 1.0
_DB = np.zeros(_X.shape)
H["arrivals"] = lambda days: (_D + _DB) * days * H["_lvl"]
SZ = (500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000)
YT = [{20: .106, 40: .823, 70: .071}, {20: .162, 40: .769, 70: .069}, {20: .177, 40: .747, 70: .076}, {20: .144, 40: .802, 70: .054}]   # IRCC 2024, 2025, 2026 Jan-Aug; Oct 19 pool table (excl. physicians)
VAR = json.loads(os.environ.get("VAR", '{"mode": "constrained", "mean": [989, 986, 563], "cov": [[19685.815743776067, 7886.047321116852, -7950.432228680115], [7886.047321116852, 14887.786707316525, -1639.256046228956], [-7950.432228680115, -1639.256046228956, 9356.962285892765]], "N": 3500, "n475": 0}'))
def draw():
    d = dict(near=rng.uniform(0.087, 0.118), tiers=YT[rng.integers(4)], share=None, f=rng.uniform(0.85, 1.0), csh=rng.uniform(0.85, 0.95), fr=rng.uniform(0.08, 0.13), lvl=rng.uniform(*VAR.get("lvl", (0.7, 1.3))))
    if "old7b_near" in ABL: d["near"] = rng.uniform(0.099, 0.147); d["tiers"] = YT[rng.integers(3)]
    if "old7b_csh" in ABL: d["csh"] = rng.uniform(0.45, 0.62)
    if "old7b_share" in ABL: d["share_old"] = rng.uniform(0.09, 0.17)
    if VAR.get("mode") == "constrained":   # correlated band noise; tail = N - 475s - bands (keeps the sum at the round size)
        m = np.array(VAR["mean"]); cov = np.array(VAR["cov"]); b = rng.multivariate_normal(m, cov)
        b = np.maximum(b, [600, 600, 300]); tail = max(250, VAR["N"] - VAR["n475"] - b.sum() + VAR.get("phys_add", 0))
        d.update(b1=b[0], b2=b[1], b3=b[2], tail=tail)
    else:
        mb = VAR.get("b", (1154, 1096, 633)); sb = VAR.get("sb", (129, 100, 73)); mt = VAR.get("tail", (617, 180))
        d.update(b1=max(600, rng.normal(mb[0], sb[0])), b2=max(600, rng.normal(mb[1], sb[1])), b3=max(300, rng.normal(mb[2], sb[2])), tail=max(250, rng.normal(*mt)))
    d["L"] = float(rng.choice(VAR.get("L", [10, 15, 25, 35])))
    d["db"] = 2.57 * rng.uniform(0.7, 1.3); d["dbs"] = rng.uniform(0.15, 0.55)
    return d
def share_profile(f):
    """v8: healthcare share by score below 476 from IRCC's Oct 19 table (see header). Needs the path's arrival shape set."""
    pool = H["pool"]; a = H["arrivals"]((D(2026, 10, 19) - D(2026, 9, 4)).days); A = a[476:501].sum()
    # ineligible primary-occupation healthcare is never cleared by healthcare rounds, so above 475 it piles up for its whole stay
    # (T = 120-240 days; profiles last 12 months) while the eligible part dates only from Sep 4 (45 days)
    T = rng.uniform(120, 240); I = (1 - f) / f * A * T / 45.0
    N_hi = pool[451:476].sum() - 0.5 * pool[475]; hi = float(np.clip(f * (10015 - A - I) / N_hi, 0.10, 0.30))
    sh = np.zeros(pool.shape); sh[:401] = 0.1726 * f; sh[401:451] = 0.1594 * f; sh[451:476] = hi
    return sh, hi
def state2(share, csh):
    h = share * H["pool"]; h[475] *= 0.5; h[476:] = 0; s = h.copy(); se = np.zeros_like(s); t = D(2026, 9, 4)
    for d, cut in [(D(2026,9,15),519),(D(2026,9,29),518),(D(2026,10,15),519),(D(2026,10,28),None)]:
        a = H["arrivals"]((d - t).days); a[:476] = 0; s += a; se += csh * a; t = d
        if cut: s[cut:] -= se[cut:]; se[cut:] = 0
    return s, se
def path(th, reading, change, cec_dates, prm=None):
    prm = prm or draw()
    H['_lvl'] = prm['lvl']; _set_shape(prm); _DB[:] = 0; _DB[466:476] = prm['db']; _DB[400:466] = prm['db'] * prm['dbs']
    oa, A_hi, L = th[4], th[5], th[7]
    near = prm['near'] if change else 0.0
    tiers = prm['tiers']
    job = 0.065 * 0.49 * (max(oa, 0.002) / 0.045) ** rng.uniform(0, 1) if change else 0.0
    csh, fr = prm['csh'], prm['fr']; share, prm['share_hi'] = (prm['share_old'], None) if 'share_old' in prm else share_profile(prm['f'])
    if 'lik' not in prm:   # v8b: likelihood of IRCC's Oct 19 count at 501-550 under this world's arrivals and CEC skimming
        h0 = np.zeros(H["pool"].shape); t0 = D(2026, 9, 4); se0_ = np.zeros_like(h0)
        for d0, cut0 in [(D(2026,9,15),519),(D(2026,9,29),518),(D(2026,10,15),519),(D(2026,10,19),None)]:
            a0 = H["arrivals"]((d0 - t0).days); a0[:476] = 0; h0 += a0; se0_ += csh * a0; t0 = d0
            if cut0: h0[cut0:] -= se0_[cut0:]; se0_[cut0:] = 0
        g = rng.uniform(0.8, 1.0); prm['n501'] = float(h0[501:551].sum()); prm['lik'] = float(np.exp(-0.5 * ((prm['n501'] - 402 * g) / float(os.environ.get("SD", "80"))) ** 2))
    rate = 1 + (A_hi / 4800 - 1) * rng.uniform(0.1, 0.5) if (reading == "B" and change) else 1.0
    def arr(days):
        a = H["arrivals"](days) * rate; a[:400] = 0; return a
    def bump(v):
        g = H["gain_profile"](near); out = v * (1 - g - job); og = np.zeros_like(v)
        for bb, p in tiers.items(): og[bb:] += (v * g)[:-bb] * p          # experience gainers: CEC-eligible by construction
        for bb, p in H["JTIERS"].items(): out[bb:] += (v * job)[:-bb] * p  # job-offer gainers: not necessarily CEC-eligible
        return out, og
    s0, se0 = state2(share, csh)
    Tcs = P.cec_cuts(th, (rng.choice([2000, 2500, 3000, 3500, 4000], p=[.15, .25, .3, .15, .15]), 3000, 3000)) if change else (521, 521, 521)
    ev = [(D(2026, 11, 3), "rescore"), (D(2026, 11, 22), "nov22"), (D(2026, 11, 25), "french")] + [(d, "cec") for d in cec_dates] + [(D(2026, 12, 10), "dec10")] + [(d, "d" + str(d.date())) for d in DATES]
    ncec = 0
    s = s0.copy(); se = se0.copy(); sg = np.zeros_like(s0); t = D(2026, 10, 28); out = {}; gp = H["gain_profile"](near)
    for d, e in sorted(ev, key=lambda z: z[0]):
        if d > D(2026, 11, 3): v_ = arr((d - t).days); a_, ag_ = bump(v_); s = s + a_; sg = sg + ag_; se = se + csh * v_ * (1 - gp - job)
        else: v_ = arr((d - t).days); s = s + v_; se = se + csh * v_
        t = d
        if e == "rescore": se = se * (1 - gp - job); s, ag_ = bump(s); sg = sg + ag_
        elif e == "nov22":
            if reading == "A" and change:   # excess above-500 'arrivals' were existing candidates lifted from below 490 (flow audit supports this)
                phi = max(A_hi - 4800, 0) / 233000 * rng.uniform(0.1, 0.6); n = phi * s.sum()
                below = s.copy(); below[490:] = 0; s = s - below * n / below.sum()
                w = np.zeros(s.shape); xs = np.arange(501, 601); ww = np.exp(-(xs - 501) / L); w[501:601] = ww / ww.sum(); s = s + n * w
        elif e == "french":
            tot = s + sg; rem = np.clip((tot - s0)[401:], 0, None) * fr
            fg = np.divide(sg[401:], tot[401:], out=np.zeros_like(rem), where=tot[401:] > 0)
            sg[401:] -= rem * fg; kf = np.divide(rem * (1 - fg), s[401:], out=np.zeros_like(rem), where=s[401:] > 0); se[401:] *= (1 - kf); s[401:] -= rem * (1 - fg)
        elif e == "cec":
            Tc = int(Tcs[min(ncec, 2)]); ncec += 1
            s[Tc:] -= se[Tc:]; se[Tc:] = 0.0; sg[Tc:] = 0.0
        else:
            for z in SZ: out[f"{e}_{z}"] = P.cut_for(s + sg, z)
    if reading == "A" and change: pass   # reading A handled below (needs the Nov 22 state), see note
    return out
# reading A (excess above-500 arrivals were profile updates from below 490) shifts healthcare people above 500 at Nov 22; apply it
def path_A(th, cec_dates):
    oa, A_hi, L = th[4], th[5], th[7]
    o = path(th, "C", True, cec_dates)   # same path; reading A adds an extra lift computed on the Nov 22 state
    return o, A_hi, L
RW = {"C": .95, "B": .05}   # Dec 1 audit: reading A (extra lifts) double counts with the data-based healthcare gain share; dropped for healthcare
DATES = [D(2026, 12, 10), D(2026, 12, 24), D(2027, 1, 7), D(2027, 1, 21), D(2027, 2, 4), D(2027, 2, 18)]
LATER_CEC = (D(2026, 12, 22), D(2027, 1, 5), D(2027, 1, 19), D(2027, 2, 2), D(2027, 2, 16))
NOCH = (D(2026, 10, 29), D(2026, 11, 12), D(2026, 11, 26), D(2026, 12, 8)) + LATER_CEC
CFD = (D(2026, 12, 8),) + LATER_CEC
nc = pd.DataFrame([path(TH[0], "none", False, NOCH) for _ in range(500)])
nc_old = pd.DataFrame([path(TH[0], "none", False, (D(2026, 12, 8),)) for _ in range(500)])
rows_cf, rows_nc = [], []
for rd, wt in RW.items():
    for i in rng.choice(len(W), int(2500 * wt / max(RW.values())), p=W):
        prm = draw(); base = path(TH[i], "none", False, NOCH, prm)
        a = path(TH[i], rd, True, CFD, prm); b = path(TH[i], rd, True, (), prm)
        for z in SZ:
            a[f"eff_{z}"] = a[f"dec10_{z}"] - base[f"dec10_{z}"]; b[f"eff_{z}"] = b[f"dec10_{z}"] - base[f"dec10_{z}"]
            for dd in DATES:
                k = "d" + str(dd.date()); a[f"eff{k}_{z}"] = a[f"{k}_{z}"] - base[f"{k}_{z}"]; b[f"eff{k}_{z}"] = b[f"{k}_{z}"] - base[f"{k}_{z}"]
        a["reading"] = b["reading"] = rd; a["lik"] = b["lik"] = prm["lik"]; a["n501"] = b["n501"] = prm["n501"]; a.update({"p_" + k: prm[k] for k in ("lvl", "L", "tail", "share_hi", "near", "csh", "f", "b1", "b2", "b3") if k in prm}); rows_cf.append(a); rows_nc.append(b)
cf, nn = pd.DataFrame(rows_cf), pd.DataFrame(rows_nc)
P_ = list(range(1, 100)); out = {"made": "2026-12-02 (v7 FINAL after review 2: control-band-corrected bands drawn jointly, tail = N - bands, two-stock CEC; v7: arrival shape above 475 from IRCC-measured invitee bands, level x U(0.7,1.3), band counts and tail sampled from their measurement noise; v6: review fixes - share 0.09-0.17 from all applicable rounds, gainers cleared fully by CEC rounds, reading weights once; v4 gainer share and tiers; PAIRED effects)", "date_simulated": "2026-12-10", "percentiles": P_, "readings": RW,
      "note": "effect vs no-change world with IRCC's usual CEC cadence (Oct 29, Nov 12, Nov 26, Dec 8 at ~521)", "cec_first": {}, "no_cec": {}}
print("size | baseline shift (usual cadence vs Dec-8-only) | cec_first median v2 | no_cec median v2")
for z in SZ:
    base = nc[f"dec10_{z}"].median(); base_old = nc_old[f"dec10_{z}"].median()
    for name, d in (("cec_first", cf), ("no_cec", nn)):
        w = d["lik"].values / d["lik"].sum(); r2 = np.random.default_rng(z)   # v8b: worlds weighted by the Oct 19 501-550 check
        e = r2.choice(d[f"eff_{z}"].values, 20000, p=w)
        out[name][str(z)] = [round(float(x), 2) for x in np.percentile(e, P_)]
    print(z, round(base - base_old, 1), out["cec_first"][str(z)][49], out["no_cec"][str(z)][49])
out["by_date"] = {}
for dd in DATES:
    k = "d" + str(dd.date()); out["by_date"][str(dd.date())] = {"cec_first": {}, "no_cec": {}}
    for z in SZ:
        for name, d in (("cec_first", cf), ("no_cec", nn)):
            e = np.random.default_rng(z).choice(d[f"eff{k}_{z}"].values, 20000, p=d["lik"].values / d["lik"].sum())
            out["by_date"][str(dd.date())][name][str(z)] = [round(float(x), 2) for x in np.percentile(e, P_)]
    print(str(dd.date()), {z: (out["by_date"][str(dd.date())]["cec_first"][str(z)][49], out["by_date"][str(dd.date())]["no_cec"][str(z)][49]) for z in (2500, 3500, 4000)})
out["made"] = "2026-12-02 19:30 (v7b: v7 FINAL + candidates entering below 475 after Oct 28 lifted by Nov 3 points; effects by round date to Feb 18 2027 with CEC every two weeks) | " + out["made"]
out["made"] = "2026-12-08 (v8: IRCC Oct 19 2026 pool table: healthcare share by score, CEC share 0.85-0.95, gainer share 0.085-0.115 and profile) | " + out["made"]
lk = cf["lik"].values; ess = lk.sum() ** 2 / (lk ** 2).sum(); out["v8b_check"] = dict(n501_median_unweighted=float(np.median(cf["n501"])), n501_weighted_mean=float((cf["n501"] * lk).sum() / lk.sum()), effective_worlds=float(ess), worlds=len(cf))
print("v8b check", out["v8b_check"])
for k in ("p_lvl", "p_L", "p_tail", "p_share_hi", "p_near", "p_csh", "p_f", "p_b1", "p_b2", "p_b3"):
    if k in cf: print(k, "unweighted mean", round(float(cf[k].mean()), 3), "weighted mean", round(float((cf[k] * lk).sum() / lk.sum()), 3))
for z in (3500,):
    print("effect 3500 unweighted median", float(np.median(cf["eff_" + str(z)])), "corr with n501", round(float(np.corrcoef(cf["eff_" + str(z)], cf["n501"])[0, 1]), 2))
out["made"] = out["made"].replace("2026-12-08 (v8:", "2026-12-08 11:30 (v8b: worlds weighted by IRCC's Oct 19 healthcare count at 501-550; v8:")
out["made"] = "2026-12-23 (v8c: IRCC Oct 19 counts on the official 2026 healthcare list, 33109 out: 301-400 17.26%, 401-450 15.94%, 451-500 10,015, 501-550 402, near-cutoff gainer share x1.024) | " + out["made"]
json.dump(out, open("/home/claude/nov22/tight/hc_rule_effect_v8c" + ("_abl_" + "_".join(sorted(a for a in ABL if a)) if any(ABL - {""}) else "") + ".json", "w"))
