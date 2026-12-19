"""Exact CRS grid (IRCC, as in force Dec 2026; job-offer points removed Mar 25 2025; Nov 3 2026 occupation points separate)."""
import numpy as np
AGE_S = np.array([0]*18 + [99,105] + [110]*10 + [105,99,94,88,83,77,72,66,61,55,50,39,28,17,6] + [0]*60)
AGE_M = np.array([0]*18 + [90,95] + [100]*10 + [95,90,85,80,75,70,65,60,55,50,45,35,25,15,5] + [0]*60)
EDU = ["sec", "1yr", "2yr", "bach", "two", "mast", "phd"]
EDU_S = np.array([30, 90, 98, 120, 128, 135, 150]); EDU_M = np.array([28, 84, 91, 112, 119, 126, 140])
LANG_S = {4: 6, 5: 6, 6: 9, 7: 17, 8: 23, 9: 31, 10: 34}; LANG_M = {4: 6, 5: 6, 6: 8, 7: 16, 8: 22, 9: 29, 10: 32}
CDN_S = np.array([0, 40, 53, 64, 72, 80]); CDN_M = np.array([0, 35, 46, 56, 63, 70])
SP_EDU = np.array([2, 6, 7, 8, 9, 10, 10]); SP_CDN = np.array([0, 5, 7, 8, 9, 10])
def _lang(clb, table):            # clb: (n,4) ints 0..12
    c = np.clip(clb, 0, 10)
    if np.issubdtype(c.dtype, np.integer):
        points = np.zeros(11)
        for k, v in table.items():
            if 4 <= k <= 10: points[k] = v
        return points[c].sum(1)
    out = np.zeros(c.shape)
    for k, v in table.items(): out[c == k] = v
    out[c < 4] = 0; return out.sum(1)
def _sp_lang(clb):
    c = np.clip(clb, 0, 10)
    if np.issubdtype(c.dtype, np.integer):
        return np.array([0, 0, 0, 0, 0, 1, 1, 3, 3, 5, 5])[c].sum(1)
    return np.where(c >= 9, 5, np.where(c >= 7, 3, np.where(c >= 5, 1, 0))).sum(1)
def crs(age, edu, clb, cdn, frn, spouse, sp_edu=None, sp_clb=None, sp_cdn=None, cdn_edu=0, sib=0, french=0):
    """Vectorised. edu/sp_edu: index into EDU; clb, sp_clb: (n,4); cdn, sp_cdn: years (capped 5); frn: foreign years; returns dict of parts."""
    n = len(age); sp = spouse.astype(bool)
    age_p = np.where(sp, AGE_M[np.clip(age, 0, 99)], AGE_S[np.clip(age, 0, 99)])
    edu_p = np.where(sp, EDU_M[edu], EDU_S[edu])
    lang_p = np.where(sp, _lang(clb, LANG_M), _lang(clb, LANG_S))
    c5 = np.clip(cdn, 0, 5); cdn_p = np.where(sp, CDN_M[c5], CDN_S[c5])
    core = age_p + edu_p + lang_p + cdn_p
    spouse_p = np.zeros(n)
    if sp.any():
        spouse_p = np.where(sp, SP_EDU[sp_edu] + _sp_lang(sp_clb) + SP_CDN[np.clip(sp_cdn, 0, 5)], 0)
    mn = clb.min(1); hi = mn >= 9; mid = (mn >= 7) & ~hi
    multi = edu >= 4; post1 = edu >= 1
    el = np.where(multi, np.where(hi, 50, np.where(mid, 25, 0)), np.where(post1, np.where(hi, 25, np.where(mid, 13, 0)), 0))
    ec = np.where(multi, np.where(cdn >= 2, 50, np.where(cdn == 1, 25, 0)), np.where(post1, np.where(cdn >= 2, 25, np.where(cdn == 1, 13, 0)), 0))
    f3 = frn >= 3; f1 = (frn >= 1) & ~f3
    fl = np.where(f3, np.where(hi, 50, np.where(mid, 25, 0)), np.where(f1, np.where(hi, 25, np.where(mid, 13, 0)), 0))
    fc = np.where(f3, np.where(cdn >= 2, 50, np.where(cdn == 1, 25, 0)), np.where(f1, np.where(cdn >= 2, 25, np.where(cdn == 1, 13, 0)), 0))
    trans = np.minimum(100, np.minimum(50, el + ec) + np.minimum(50, fl + fc))
    add = np.zeros(n) + cdn_edu + 15 * np.asarray(sib) + french
    return dict(age=age_p, edu=edu_p, lang=lang_p, cdn=cdn_p, spouse=spouse_p, trans=trans, add=add, total=core + spouse_p + trans + add)
if __name__ == "__main__":
    one = lambda **k: {a: float(b[0]) for a, b in crs(**k).items()}
    # check 1: Ian-like profile, single 27, bachelor's, IELTS L8.5 R8 W7 S7.5 = CLB 10/10/9/10, 1 yr Canadian, 3+ yrs foreign -> 491
    r = one(age=np.array([27]), edu=np.array([3]), clb=np.array([[10, 10, 9, 10]]), cdn=np.array([1]), frn=np.array([3]), spouse=np.array([0]))
    print("Ian-like check (expect 491):", r)
    # check 2: IRCC worked figure: single 29, master's, CLB 9 all, 3 yrs foreign, no Canadian -> 110+135+124 = 369 core + 50 (edu-lang) + 50 (foreign-lang) = 469
    r = one(age=np.array([29]), edu=np.array([5]), clb=np.array([[9, 9, 9, 9]]), cdn=np.array([0]), frn=np.array([3]), spouse=np.array([0]))
    print("check 2 (expect 469):", r["total"])
    # check 3: married 30, bachelor's, CLB 8 all, 1 yr Cdn, spouse bachelor's CLB 7 all, no Cdn: 95+112+88+35=330; spouse 8+12+0=20; trans 13+13+0 = 26 -> 376
    r = one(age=np.array([30]), edu=np.array([3]), clb=np.array([[8, 8, 8, 8]]), cdn=np.array([1]), frn=np.array([0]), spouse=np.array([1]),
            sp_edu=np.array([3]), sp_clb=np.array([[7, 7, 7, 7]]), sp_cdn=np.array([0]))
    print("check 3 (expect 376):", r["total"])
