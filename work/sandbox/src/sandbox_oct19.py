"""Dec 8: the sandbox pool on Oct 19 2026 in the layout of IRCC's customized table (RTS000000043447, requester's copy):
50-point CRS ranges x program proxy (CEC = in Canada with >= 1 year Canadian work; FSW/FST = everyone else; nominees separate) x
occupation group (healthcare list by primary occupation, listed Nov 3 occupations and tiers).
Usage: sandbox_oct19.py <seed> '<prm json>' <tag> [date]"""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/work/sandbox/src'); import run as RN, engine as E, tables as TB
from final_bt import FINAL
seed, extra, tag = int(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]; date = sys.argv[4] if len(sys.argv) > 4 else '2026-10-19'
prm = {**RN.PRM, **FINAL, **extra}; T = E.day(date)
P, _, _ = RN.run(prm, seed=seed, verbose=False, stop_before=T + 1)
P.advance(P._t_last, T)
ix = P.ids(); s, cdn = P.score(T, ix, parts=True); nm = ~P.nominated[ix]
cec = P.incan[ix] & (cdn >= 1) & nm; fsw = ~cec & nm
codes = np.array(P.codes)[P.noc[ix]]; hcn = np.isin(codes, list(TB.HC_2026)); tier = P.tier[P.noc[ix]]
el = P.eligible(T, 'Healthcare', ix, cdn) & nm
edges = [0, 51, 101, 151, 201, 251, 301, 351, 401, 451, 501, 551, 601]; LAB = ['0-50', '51-100', '101-150', '151-200', '201-250', '251-300', '301-350', '351-400', '401-450', '451-500', '501-550', '551-600']
r = np.digitize(s, edges) - 1
def tab(m): return {LAB[i]: int((m & (r == i)).sum()) for i in range(len(LAB))}
R = dict(tag=tag, seed=seed, date=date)
for p, pm in (('CEC', cec), ('FSW', fsw)):
    R[p] = dict(all=tab(pm), hc=tab(pm & hcn), hc_eligible=tab(pm & el), listed=tab(pm & (tier > 0)), t20=tab(pm & (tier == 20)), t40=tab(pm & (tier == 40)),
                t70=tab(pm & (tier == 70)), t_half=tab(pm & (tier > 0) & ~np.isin(tier, [20, 40, 70])), hc_listed=tab(pm & hcn & (tier > 0)), ref=tab(pm & (codes == '4212')))
R['nominees'] = int((~nm).sum())
# healthcare occupation detail at 401-550 (NOC 2011 codes)
m = nm & hcn & (s >= 401) & (s <= 550)
R['hc_by_code'] = {c: dict(CEC=int((m & cec & (codes == c)).sum()), FSW=int((m & fsw & (codes == c)).sum())) for c in sorted(set(codes[m]))}
json.dump(R, open(f'/home/claude/work/sandbox/data/oct19_{tag}_s{seed}.json', 'w'), indent=1)
print('ok', tag, seed, 'CEC', sum(R['CEC']['all'].values()), 'FSW', sum(R['FSW']['all'].values()), 'hc', sum(R['CEC']['hc'].values()) + sum(R['FSW']['hc'].values()))
