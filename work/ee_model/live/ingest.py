"""Add new IRCC rounds to the model's data.
Input: a text file of lines in IRCC's field order, pipe-separated (newest first is fine):
drawNumber|drawDate|drawName|drawSize|drawCRS|drawDistributionAsOn|dd1|...|dd18
(get them with WebFetch on https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json - the newest
~50 rounds are in the first 90,000 characters). Usage: python3 ingest.py new_rounds.txt
Updates ee_model/data/ircc_rounds.csv and hist/ee_rounds_all.csv; prints the rounds that are new."""
import sys, pandas as pd, numpy as np
sys.path.insert(0, "/home/claude/ee_model/live"); from typemap import round_type
B = "/home/claude"
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"])
R = pd.read_csv(f"{B}/hist/ee_rounds_all.csv", parse_dates=["date"])
num = lambda v: float(str(v).replace(",", "").strip() or "nan")
new = []
for line in open(sys.argv[1], encoding="utf-8"):
    p = [x.strip() for x in line.strip().split("|")]
    if len(p) < 24 or not p[0].strip("ab").isdigit(): continue
    rnd = int(p[0].strip("ab"))
    if rnd in set(T["round"]): continue
    rec = dict(round=rnd, date=pd.Timestamp(p[1]), name=p[2], itas=num(p[3]), crs=num(p[4]), asof=pd.to_datetime(p[5], errors="coerce"),
               **{f"dd{i}": num(p[5 + i]) for i in range(1, 19)})
    d = rec
    rec["chk_451"] = d["dd3"] - sum(d[f"dd{i}"] for i in range(4, 9)); rec["chk_401"] = d["dd9"] - sum(d[f"dd{i}"] for i in range(10, 15))
    rec["chk_tot"] = d["dd18"] - sum(d[k] for k in ("dd1", "dd2", "dd3", "dd9", "dd15", "dd16", "dd17")); rec["type"] = round_type(p[2])
    if max(abs(rec["chk_451"]), abs(rec["chk_401"]), abs(rec["chk_tot"])) > 1:
        print("WARNING: distribution sums do not add up for round", rnd, "- re-fetch it before using it")
    new.append(rec)
if not new: print("NO NEW ROUNDS"); sys.exit(0)
N = pd.DataFrame(new).sort_values("date")
T = pd.concat([T, N]).sort_values(["date", "round"]); T.to_csv(f"{B}/ee_model/data/ircc_rounds.csv", index=False)
add = N.assign(rnum=N["round"])[["round", "date", "type", "name", "itas", "crs", "rnum"]]
R = pd.concat([R, add]).drop_duplicates("round").sort_values(["date", "rnum"]); R.to_csv(f"{B}/hist/ee_rounds_all.csv", index=False)
for r in N.itertuples(): print(f"NEW ROUND #{r.round} {r.date.date()} {r.type} ({r.name}) size {int(r.itas)} cutoff {int(r.crs)} | pool as of {r.asof.date() if pd.notna(r.asof) else '?'}")
