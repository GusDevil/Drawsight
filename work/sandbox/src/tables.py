"""Occupation tables in NOC 2011 (IRCC open data codes), mapped from the official NOC 2021 category lists.
Sources: 2023-24 lists, IRCC 2023-24 Report to Parliament; 2024 and 2025 lists, IRCC 2024-25 Report to Parliament on category-based selection (Annex A/B);
2026 lists (Feb 18, 2026), immigration.ca summary of IRCC's announcement; Nov 3 2026 occupation points: hw/hw_list.py (186 NOC 2021);
NOC 2011 tiers for the top-110 CEC occupations: hw/cec_listed.py manual concordance."""
import pandas as pd, numpy as np, re, difflib
# ---- categories in NOC 2011 (concordance by occupation content; one 2011 code can feed several 2021 codes)
HC_2025 = {'3012','3011','3112','3111','3113','3131','3142','3143','4151','3141','3222','3124','3114','4152','3211','3215','3216','3234','3214','3132',
           '3413','4212','3233','4153','3236','3212','3219','3237','3125','3121','3213','3217','3122'}
# Dec 22 2026 fix: 3414 out. It continues as 33109 (Statistics Canada), which IRCC's 2025 list (Annex B) and 2026 page do not have.
HC_2026 = set(HC_2025)   # Dec 3 2026 fix: the Feb 18 2026 healthcare list keeps all 37 occupations, including 32104 animal health
                         # technologists (2011: 3213) and 32123 cardiology technologists (3217), which an earlier summary had dropped
                         # (checked: encubate.ca list for the Feb 20 2026 round, sugimotovisa.com and admireimmigration.com 2026 lists)
# Dec 22 2026 fix: 4 codes were one-to-one mismatches. IRCC's 2025 list (Report to Parliament, Annex B) and its current trade list
# (canada.ca category-based selection page, modified 2026-11-18) have 72302 gas fitters, 72311 cabinetmakers, 72422 electrical
# mechanics, 72999 other technical trades = 2011 codes 7253, 7272, 7333, 7384 (Statistics Canada NOC 2016-2021 correspondence);
# 7232 tool and die, 7252 steamfitters, 7284 plasterers, 7292 glaziers (72101, 72301, 73102, 73111) are on neither list.
TRADES_2025 = {'0711','0712','7237','7271','7251','7241','7242','7311','7313','7312','7253','7231','7233','7272','7281','7282','7333','7291','7384','7294','7295','7373','8222','2234','6322'}
TRADES_2026 = (TRADES_2025 - {'6322'}) | {'6331'}        # 2026: cooks out, butchers (retail & wholesale) in
EDU = {'4031','4032','4214','4215','4413'}
STEM_2025 = {'0212','2131','2133','2144','2141','2132','2231','2241','2232','6231'}   # cybersecurity 21220 has no clean 2011 code (part of 2171/2147): left out
STEM_2026 = STEM_2025
TRANSPORT_2026 = {'2271','7321','7315','2244'}
AGRI_2025 = {'6331'}                                   # butchers (category retired Feb 2026)
# ---- 2023-24 lists: IRCC's "Version 1" lists (one list per category for every round Jun 28 2023 - Nov 20 2024, per the round
# names in IRCC's rounds data). NOC 2021 codes from IRCC's 2023-24 Report to Parliament on category-based selection (healthcare
# table: 35 rows; the 2024-25 report's Annex A shows 32, without 41301, 41320, 42203). Mapped to 2011 codes with Statistics
# Canada's NOC 2016 V1.3 - NOC 2021 V1.0 correspondence, by the code each 2011 code 'continues as' (checked by tests/category_lists_test.py
# against data/category_lists_official.json).
HC_2023 = {'3011','3012','3111','3112','3113','3114','3121','3122','3124','3125','3132','3141','3142','3143','3144','3211','3212','3214',
           '3215','3216','3232','3233','3234','3236','3237','3413','3414','4033','4151','4153','4215'}
STEM_2023 = {'0211','0212','0213','2131','2133','2141','2142','2147','2151','2152','2153','2154','2161','2171','2172','2173','2174','2175','4161'}
TRADES_2023 = {'7205','7237','7241','7251','7271','7311','7313','7316','7318','7441'}
TRANSPORT_2023 = {'0731','2271','2272','2273','2274','2275','7314','7315','7511','9521'}
AGRI_2023 = {'6331','8252','8255'}
PHYS = {'3111','3112'}                                 # 31100/31101 specialists, 31102 GPs (needs 12 months Canadian work)
SENIOR = {'0013','0014','0015','0016'}                 # 00012-00015 (needs 12 months Canadian work)
RESEARCH = {'4011'}   # 41200 only: IRCC notice of Nov 18 2026 removed 41201 assistants (12 months Canadian work). shortcut: undated, the
                      # Feb 18-Nov 17 list also had 41201 but no researchers round fell in it; date it if the replay starts tracking that change
CATS = ['Healthcare', 'STEM', 'Trades', 'Education', 'Transport', 'Agriculture', 'Physicians', 'SeniorManagers', 'Researchers']
def cat_sets(day_ts):
    """category -> (NOC set, requires Canadian experience, months required) in force on that date"""
    t = pd.Timestamp(day_ts)
    if t < pd.Timestamp('2025-02-27'):
        return {'Healthcare': (HC_2023, False, 6), 'STEM': (STEM_2023, False, 6), 'Trades': (TRADES_2023, False, 6), 'Education': (set(), False, 6),
                'Agriculture': (AGRI_2023, False, 6), 'Transport': (TRANSPORT_2023, False, 6), 'Physicians': (set(), True, 12), 'SeniorManagers': (set(), True, 12), 'Researchers': (set(), True, 12)}
    if t < pd.Timestamp('2026-02-18'):
        return {'Healthcare': (HC_2025, False, 6), 'STEM': (STEM_2025, False, 6), 'Trades': (TRADES_2025, False, 6), 'Education': (EDU, False, 6),
                'Agriculture': (AGRI_2025, False, 6), 'Transport': (set(), False, 6), 'Physicians': (set(), True, 12), 'SeniorManagers': (set(), True, 12), 'Researchers': (set(), True, 12)}
    return {'Healthcare': (HC_2026, False, 12), 'STEM': (STEM_2026, False, 12), 'Trades': (TRADES_2026, False, 12), 'Education': (EDU, False, 12),
            'Agriculture': (set(), False, 12), 'Transport': (TRANSPORT_2026, False, 12), 'Physicians': (PHYS, True, 12), 'SeniorManagers': (SENIOR, True, 12), 'Researchers': (RESEARCH, True, 12)}
# ---- Nov 3 2026 occupation points (labour market integration factor) by NOC 2011
import sys; sys.path.insert(0, '/home/claude/work/hw')
_src = open('/home/claude/work/hw/cec_listed.py').read()
MAN = eval(re.search(r"MAN = (\{.*?\})\n", _src, re.S).group(1))
exec(open('/home/claude/work/hw/hw_list.py').read())        # defines HW: NOC2021 -> (pts, title)
# Dec 3 2026: three NOC 2011 codes the title match missed (checked against the HW list): 2148 other professional engineers ->
# 21399 (+40); 0651 managers in customer and personal services -> 60040 (+20); 5121 authors and writers -> 51111 authors and
# writers except technical (+20, only part of the 2011 code: expected value half)
MAN.update({'2148': 40, '0651': 20, '5121': ('half', 20)})
def lmif_tier(code, title):
    if code in MAN:
        t = MAN[code]; return (t[1] // 2) if isinstance(t, tuple) else t      # 'half' cases: expected value
    best = max(HW.items(), key=lambda kv: difflib.SequenceMatcher(None, title.lower(), kv[1][1].lower()).ratio())
    r = difflib.SequenceMatcher(None, title.lower(), best[1][1].lower()).ratio()
    return best[1][0] if r >= 0.93 else 0
# ---- Fixed aggregate occupation mix by stream (invitees, 2025 + 2026).
# This fixed mix is not a historical point-in-time vintage and must not be used to
# describe the replay as strictly time-safe before the source data was available.
def noc_mix():
    occ = {}
    for prog, f in (('CEC', 'ODP-EE_candidates-Occ_CEC.pkl'), ('FSW', 'ODP-EE_candidates-Occ_FSW.pkl'), ('FST', 'ODP-EE_candidates-Occ_FST.pkl')):
        d = pd.read_pickle('/home/claude/work/sandbox/data/' + f)
        d = d[d.EN_YEAR.astype(str).isin(['2025', '2026']) & d.EN_OCCUPATION.astype(str).str.match(r'^\d{4} ')]
        d = d.assign(code=d.EN_OCCUPATION.str[:4], title=d.EN_OCCUPATION.str[7:], T=pd.to_numeric(d['T'], errors='coerce').fillna(0))
        g = d.groupby(['code', 'title']).T.sum().reset_index(); g = g[g['T'] > 0]
        occ[prog] = g
    return occ
if __name__ == '__main__':
    occ = noc_mix()
    for p, g in occ.items():
        if g.empty:
            print(p, 'no 2025-2026 occupation rows; omitted from fixed mix')
            continue
        g['tier'] = [lmif_tier(c, t) for c, t in zip(g.code, g.title)]
        tot = g['T'].sum(); print(p, int(tot), 'codes', len(g), 'listed share %.3f' % (g.loc[g.tier > 0, 'T'].sum() / tot))
        for cat, (S, _, _) in cat_sets('2026-06-01').items():
            if S: print('   ', cat, '%.3f' % (g.loc[g.code.isin(S), 'T'].sum() / tot))
    populated = [g.assign(prog=p) for p, g in occ.items() if not g.empty]
    if not populated:
        raise ValueError('No 2025-2026 occupation rows available for the fixed mix')
    pd.concat(populated).to_csv('/home/claude/work/sandbox/data/noc_mix_2025_26.csv', index=False)
