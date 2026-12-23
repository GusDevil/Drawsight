"""Add new IRCC rounds to the model's data.
Input: a text file of lines in IRCC's field order, pipe-separated (newest first is fine):
drawNumber|drawDate|drawName|drawSize|drawCRS|drawDistributionAsOn|dd1|...|dd18
(get them with WebFetch on https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json - the newest
~50 rounds are in the first 90,000 characters). Usage: python3 ingest.py new_rounds.txt
Updates ee_model/data/ircc_rounds.csv and hist/ee_rounds_all.csv; prints the rounds that are new.
A round whose bands are all zero or missing is kept without a pool table (IRCC did this for #223-#227). A table whose sums do not add
up prints WARNING (the machine then rolls the batch back), unless review found IRCC's own feed wrong: ee_model/data/ircc_typos.json."""
import json, os, sys, pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__))); from typemap import round_type
B = os.environ.get("EE_BASE", "/home/claude")
T = pd.read_csv(f"{B}/ee_model/data/ircc_rounds.csv", parse_dates=["date", "asof"])
R = pd.read_csv(f"{B}/hist/ee_rounds_all.csv", parse_dates=["date"], dtype={"round": str})
TYPOS = f"{B}/ee_model/data/ircc_typos.json"; TYPOS = json.load(open(TYPOS)) if os.path.exists(TYPOS) else {}
known = set(R["round"].str.strip()) | set(T["round"].astype(int).astype(str))   # IRCC's full draw numbers ("91a", "91b")
num = lambda v: float(str(v).replace(",", "").strip() or "nan")
new = []
for line in open(sys.argv[1], encoding="utf-8"):
    p = [x.strip() for x in line.strip().split("|")]
    if len(p) < 24 or not p[0].rstrip("ab").isdigit() or p[0] in known: continue
    known.add(p[0]); rnd = int(p[0].rstrip("ab"))
    rec = dict(round=rnd, draw=p[0], date=pd.Timestamp(p[1]), name=p[2], itas=num(p[3]), crs=num(p[4]), asof=pd.to_datetime(p[5], errors="coerce"),
               **{f"dd{i}": num(p[5 + i]) for i in range(1, 19)})
    d = rec
    rec["chk_451"] = d["dd3"] - sum(d[f"dd{i}"] for i in range(4, 9)); rec["chk_401"] = d["dd9"] - sum(d[f"dd{i}"] for i in range(10, 15))
    rec["chk_tot"] = d["dd18"] - sum(d[k] for k in ("dd1", "dd2", "dd3", "dd9", "dd15", "dd16", "dd17")); rec["type"] = round_type(p[2])
    if not rec["dd18"] > 0:   # no pool table: the round counts, its zeros must never become the latest snapshot
        rec.update(asof=pd.NaT, chk_451=0.0, chk_401=0.0, chk_tot=0.0, **{f"dd{i}": 0.0 for i in range(1, 19)})
        print(f"NOTE: round {p[0]} has no pool table (bands zero or missing); added without a snapshot")
    else:
        bad = {k: rec[k] for k in ("chk_451", "chk_401", "chk_tot") if not abs(rec[k]) <= 1}   # a missing band (nan) fails too
        if bad and all(TYPOS.get(p[0], {}).get(k) == v for k, v in bad.items()):
            print(f"NOTE: round {p[0]}: IRCC's own band sums are off by {bad}; kept as IRCC published them (reviewed, ircc_typos.json)")
        elif bad:
            print("WARNING: distribution sums do not add up for round", p[0], "- re-fetch it before using it; if IRCC's own feed is wrong,"
                  " review it and list it in ee_model/data/ircc_typos.json")
    new.append(rec)
if not new: print("NO NEW ROUNDS"); sys.exit(0)
N = pd.DataFrame(new).sort_values("date")
T = pd.concat([T, N.drop(columns="draw")]).sort_values(["date", "round"]); T.to_csv(f"{B}/ee_model/data/ircc_rounds.csv", index=False)
add = N.assign(rnum=N["round"], round=N["draw"])[["round", "date", "type", "name", "itas", "crs", "rnum"]]
R = pd.concat([R, add]).drop_duplicates("round").sort_values(["date", "rnum"]); R.to_csv(f"{B}/hist/ee_rounds_all.csv", index=False)
for r in N.itertuples(): print(f"NEW ROUND #{r.round} {r.date.date()} {r.type} ({r.name}) size {int(r.itas)} cutoff {int(r.crs)} | pool as of {r.asof.date() if pd.notna(r.asof) else '?'}")
