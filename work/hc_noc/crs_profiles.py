"""Typical CRS scores for common healthcare profiles (single applicant), from IRCC's published CRS grid. Not data on the pool."""
AGE = {20:110,21:110,22:110,23:110,24:110,25:110,26:110,27:110,28:110,29:110,30:105,31:99,32:94,33:88,34:83,35:77,36:72,37:66,38:61,39:55,40:50,41:39,42:28,43:17,44:6}
EDU = {"diploma2":98, "bachelor":120, "two":128, "master":135, "phd":150}
LANG = {7:17, 8:23, 9:31, 10:34}
CDN = {0:0, 1:40, 2:53, 3:64}
def transfer(edu, clb, cdn, foreign):
    multi = edu in ("two", "master", "phd")
    def lvl(hi, lo, high, low): return high if hi else (low if lo else 0)
    el = (50 if clb >= 9 else 25) if multi else (25 if clb >= 9 else 13 if clb >= 7 else 0)
    ec = (50 if cdn >= 2 else 25 if cdn == 1 else 0) if multi else (25 if cdn >= 2 else 13 if cdn == 1 else 0)
    edu_sub = min(50, el + ec)
    fl = (50 if clb >= 9 else 25) if foreign >= 3 else ((25 if clb >= 9 else 13) if foreign >= 1 else 0)
    fc = (50 if cdn >= 2 else 25 if cdn == 1 else 0) if foreign >= 3 else ((25 if cdn >= 2 else 13 if cdn == 1 else 0) if foreign >= 1 else 0)
    return min(100, edu_sub + min(50, fl + fc))
def crs(age, edu, clb, cdn=0, foreign=0, cdn_edu=0, lmif=0):
    core = AGE.get(age, 0) + EDU[edu] + 4 * LANG[clb] + CDN[cdn]
    return core + transfer(edu, clb, cdn, foreign) + cdn_edu + lmif
P = [
 ("33102 Nurse aide/PSW, in Canada (typical)", dict(age=29, edu="diploma2", clb=8, cdn=1, cdn_edu=15)),
 ("33102 PSW who trained abroad as a nurse, in Canada (strong)", dict(age=31, edu="two", clb=9, cdn=1, foreign=3, cdn_edu=15)),
 ("42201 Community service worker, in Canada (typical)", dict(age=28, edu="two", clb=8, cdn=1, foreign=1, cdn_edu=15)),
 ("42201 Community service worker, in Canada (strong)", dict(age=28, edu="two", clb=9, cdn=2, foreign=1, cdn_edu=15)),
 ("32101 LPN, in Canada", dict(age=31, edu="two", clb=8, cdn=1, foreign=3, cdn_edu=15)),
 ("31301 Registered nurse, in Canada, 1 yr as RN", dict(age=31, edu="two", clb=8, cdn=1, foreign=3, cdn_edu=15)),
 ("31301 Same nurse after Nov 3 (+40)", dict(age=31, edu="two", clb=8, cdn=1, foreign=3, cdn_edu=15, lmif=40)),
 ("31301 Registered nurse abroad (typical)", dict(age=30, edu="bachelor", clb=9, foreign=3)),
 ("31102 GP abroad (typical)", dict(age=33, edu="master", clb=9, foreign=3)),
 ("31102 GP abroad (strong: age 29, CLB 10)", dict(age=29, edu="master", clb=10, foreign=3)),
 ("31110 Dentist abroad", dict(age=31, edu="master", clb=9, foreign=3)),
 ("31120 Pharmacist abroad", dict(age=30, edu="bachelor", clb=9, foreign=3)),
 ("41300 Social worker, in Canada (Canadian MSW, 1 yr)", dict(age=30, edu="master", clb=9, cdn=1, foreign=1, cdn_edu=15)),
 ("41300 Same after Nov 3 (+20)", dict(age=30, edu="master", clb=9, cdn=1, foreign=1, cdn_edu=15, lmif=20)),
]
for name, kw in P: print(f"{crs(**kw):4d}  {name}")
