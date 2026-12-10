"""Healthcare share of the pool just below the previous healthcare cutoff, implied by real rounds (Dec 2, 2026; replaces the
hand calculation behind v5, per the independent review).
A round that cuts BELOW the previous healthcare cutoff invites: everyone eligible who arrived above the previous cutoff since then
(arrivals) + everyone eligible in the band [cutoff, previous cutoff). So  share = (size - arrivals) / pool_in_band.
Arrivals above score x per day = a * exp(-(x - 475)/35) (the simulation's own profile); a is MEASURED from rounds whose cutoff did
not fall (all their invitees above the old cutoff are arrivals): Oct 15 2025 -> 40/day, Dec 11 2025 -> 38, Jun 25 2026 -> 32,
Sep 4 2026 -> 49 (bt3 notes). Each window uses the range of rates measured nearest to it.
Applicable rounds: band entirely below 476 (the simulation applies the share below 475; above 475 it uses arrivals).
Jul 22, 2025 is reported but not applicable: its band 475-504 lies above 475 (share there <= 0.096 even with zero arrivals)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/claude/bt3"); import poolshare as PS
F = pd.read_csv("/home/claude/nov22/tight/hc_features.csv", parse_dates=["date"]).reset_index(drop=True)
T = PS.T.set_index("round")
WIN = {"2025-07-22": (38, 44), "2025-08-19": (38, 44), "2025-11-14": (38, 44), "2026-02-20": (32, 38)}
rows = []
for i in range(1, len(F)):
    r, p = F.iloc[i], F.iloc[i - 1]; key = str(r.date.date())
    if key not in WIN: continue
    rr = T.loc[int(r["round"])]; g = PS.pool_at(rr.date, "own", rr["asof"])[0]
    band = PS.G(g, r.crs) - PS.G(g, p.crs); f = np.exp(-(p.crs - 475) / 35) * r.gap
    lo_a, hi_a = WIN[key]
    rows.append(dict(date=key, size=int(r.itas), cut=int(r.crs), prev=int(p.crs), gap=int(r.gap), pool_in_band=int(band),
                     arrival_rate_range=f"{lo_a}-{hi_a}/day", share_low=round((r.itas - hi_a * f) / band, 3), share_high=round((r.itas - lo_a * f) / band, 3),
                     share_at_49=round((r.itas - 49 * f) / band, 3), applicable=bool(p.crs <= 476)))
S = pd.DataFrame(rows); print(S.to_string(index=False))
A = S[S.applicable]; lo, hi = A.share_low.min(), A.share_high.max()
print(f"\napplicable rounds span {lo:.3f}-{hi:.3f}; v6 uses U({np.floor(lo * 100) / 100:.2f}, {np.ceil(hi * 100) / 100:.2f})")
S.to_csv("/home/claude/bt3/hc_implied_share2.csv", index=False)
