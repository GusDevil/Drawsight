import json, difflib
exec(open('/home/claude/adm/cand_occ.py').read().split("P = {k:")[0])
exec(open('/home/claude/hw/hw_list.py').read())
cec = canada_noc('/home/claude/cand_in/EN_ODP-EE_Candidates-OccCEC.xlsx')
fsw = canada_noc('/home/claude/cand_in/EN_ODP-EE_Candidates-OccFSW.xlsx')
# manual tiers for the top-110 CEC occupations (NOC 2011 -> 2021 concordance); 0 = not on the high-wage list
MAN = {'6311':0,'2171':40,'1241':0,'2174':40,'1123':0,'4212':0,'6211':0,'3413':0,'2172':40,'2173':40,'2282':0,'3219':0,'1221':0,'6322':0,
 '1311':0,'4214':0,'6235':0,'1111':20,'0621':20,'3012':40,'1112':20,'6221':0,'1114':20,'1122':40,'0711':40,'0631':0,'1523':0,'1215':0,
 '2175':('half',20),'6316':0,'2211':0,'4011':70,'7231':0,'1223':0,'2132':40,'3237':0,'5241':0,'1225':0,'2131':40,'6231':0,'3111':70,'7237':0,
 '4163':40,'2133':40,'0124':40,'1121':20,'1243':0,'7311':0,'2141':40,'2234':0,'4031':40,'2233':0,'2241':20,'4032':40,'2253':0,'3112':70,
 '2231':0,'1242':0,'0213':70,'4012':0,'2281':0,'0601':70,'6313':0,'4021':40,'2232':0,'7271':0,'0013':70,'2283':0,'7511':0,'3212':0,'3113':40,
 '6332':0,'6314':0,'2121':20,'4112':70,'3414':0,'0114':40,'0125':40,'3142':40,'7294':0,'4152':20,'3131':40,'2221':0,'2251':0,'1212':0,
 '4161':20,'3233':0,'1222':0,'7246':0,'4033':40,'3223':0,'2263':20,'4215':0,'1211':0,'9213':0,'0111':70,'4413':0,'3144':0,'2147':40,
 '2134':40,'0016':40,'6321':0,'6315':0,'1432':0,'1224':0,'1113':40,'0731':40,'0122':70,'4164':20,'1226':0,
 # healthcare NOCs not in the top 110 (from the category list mapping)
 '3011':40,'3124':70,'3114':70,'3141':40,'3143':40,'3222':40,'4151':40,'3132':20,'3211':20,'3214':20,'3215':20,'3216':20,'3234':20}
def tier(code, title):
    if code in MAN: return MAN[code]
    best = max(HW.items(), key=lambda kv: difflib.SequenceMatcher(None, title.lower(), kv[1][1].lower()).ratio())
    r = difflib.SequenceMatcher(None, title.lower(), best[1][1].lower()).ratio()
    return best[1][0] if r >= 0.93 else 0
HC = {'3012','3011','3112','3111','3113','3131','3142','3143','4151','3141','3222','3124','3114','4152','3211','3215','3216','3234','3214','3132',
      '3413','4212','3233','4153','3236','3414','3212','3219','3237','3125','3121','3213','3217','3122'}
TRADES = {'0711','0712','7237','7271','7251','7241','7242','7311','7313','7312','7232','7231','7233','7252','7281','7282','7284','7291','7292','7294','7295','7373','8222','2234','6322'}
EDU = {'4031','4032','4214','4215','4413'}
def summarize(src, ys, exclude=set()):
    tot = 0.0; by = {0: 0.0, 20: 0.0, 40: 0.0, 70: 0.0}
    for k, v in src.items():
        if not (k[:1].isdigit() and len(k) == 4) or k in exclude: continue
        n = sum(v[i] for i in ys); t = tier(k, v[-1][7:]); tot += n
        if isinstance(t, tuple): by[0] += n / 2; by[t[1]] += n / 2
        else: by[t] += n
    lst = by[20] + by[40] + by[70]
    return dict(n=round(tot), listed=round(lst / tot, 3), tiers_20_40_70=[round(by[x] / lst, 2) for x in (20, 40, 70)])
res = {}
for lab, ys in (('2024', [9]), ('2025', [10]), ('2026', [11]), ('2025+26', [10, 11])):
    res[lab] = dict(all_CEC=summarize(cec, ys), CEC_excl_category_NOCs=summarize(cec, ys, HC | TRADES | EDU), FSW_all=summarize(fsw, ys))
print(json.dumps(res, indent=1)); json.dump(res, open('/home/claude/hw/cec_listed.json', 'w'), indent=1)
