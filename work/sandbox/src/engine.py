"""Whole-pool Express Entry sandbox: one block per candidate.
State changes: entries (learned per-band inflow), birthdays and Canadian-experience anniversaries (from dates), language retests,
profile expiry (re-created or gone), withdrawals, PNP nominations (+600), invitations in every real IRCC round, rule changes
(2026 category lists + 12-month rule, Nov 3 2026 occupation points and job-offer points).
Learning from IRCC, step by step:
  * at every published snapshot the per-band counts are reconciled (entries added / exits removed); the corrections teach the inflow;
  * at every round the sandbox first PREDICTS the cutoff from its own state (scored), then is told the real cutoff: it relabels
    the fewest blocks needed (class or occupation swaps at the same score) and updates the class/occupation curves that new
    blocks are drawn from."""
import json, numpy as np, pandas as pd, sys
sys.path.insert(0, '/home/claude/work/recon'); sys.path.insert(0, '/home/claude/work/sandbox/src')
from crs import crs, CDN_S, CDN_M
import tables as TB
D0 = pd.Timestamp('2024-01-01'); day = lambda t: int((pd.Timestamp(t) - D0).days)
BANDS = [('dd17', 0, 300), ('dd16', 301, 350), ('dd15', 351, 400), ('dd14', 401, 410), ('dd13', 411, 420), ('dd12', 421, 430), ('dd11', 431, 440),
         ('dd10', 441, 450), ('dd8', 451, 460), ('dd7', 461, 470), ('dd6', 471, 480), ('dd5', 481, 490), ('dd4', 491, 500), ('dd2', 501, 600), ('dd1', 601, 2000)]
NB = len(BANDS); BLO = np.array([b[1] for b in BANDS]); BHI = np.array([b[2] for b in BANDS])
CLASSES = ['in', 'ab', 'in_fr', 'ab_fr']; NOV3 = day('2026-11-03'); FEB18 = day('2026-02-18'); FEB27_25 = day('2025-02-27')
# CRS rules by date (IRCC Ministerial Instructions; Canada Gazette): Nov 19 2016 job offer 600 -> 50/200 and Canadian study points;
# Jun 6 2017 French 15/30 and siblings 15; Oct 20 2020 French 25/50 (the library's points); Mar 25 2025 job-offer points removed
D161119, D170606, D201020, MAR25 = day('2016-11-19'), day('2017-06-06'), day('2020-10-20'), day('2025-03-25')
FEED0 = day('2022-01-19')   # IRCC's rounds feed carries a pool table with (almost) every round from here
list_year = lambda t: '2026' if t >= FEB18 else ('2025' if t >= FEB27_25 else '2023')   # occupation lists in force
OT = {10: .35, 20: .30, 30: .25, 50: .10}; AT = {50: .35, 70: .55, 100: .10}
X = np.arange(2001)
def band_of(s): return np.clip(np.searchsorted(BHI, s), 0, NB - 1)

def weights_year(years, y):
    """the latest weights year at or before y; the first year's for earlier arrivals (shortcut: carried backward and forward)"""
    return max([k for k in years if k <= y], default=min(years))
def cat_weighted(base, codes, code_i, acw, lists):
    """arrival_cat_w: a weight on each category list's codes (the 2023-24 lists), so new profiles match IRCC's arrival mix (Year-End
    Report 2023 Table 35 and 2024 Table 16a: eligible profiles submitted that year that qualify for each CBS category) instead of the
    invitee mix."""
    for c, v in (acw or {}).items():
        f = np.ones(len(codes)); f[[code_i[x] for x in lists[c][0] if x in code_i]] = float(v)
        base = {cls: w * f / (w * f).sum() for cls, w in base.items()}
    return base
class Library:
    def __init__(self, path='/home/claude/work/sandbox/data/library.npz', w=None):
        z = np.load(path); self.L = {}
        for c in CLASSES:
            self.L[c] = {k.split('__')[1]: z[k] for k in z.files if k.startswith(c + '__')}
        self.idx = {c: np.searchsorted(self.L[c]['crs'], np.arange(2002)) for c in CLASSES}   # start index per score
        # optional template weights (Dec 3 mirror calibration, src/calib_lib.py): sampling within a score stays exact,
        # only the mix of ages / education inside each score changes
        self.cw = None
        if w:
            zw = np.load(w); self.cw = {c: np.concatenate([[0.0], np.cumsum(zw[c].astype(float))]) for c in CLASSES}
    def _pick(self, c, a, b, n, rng):
        if self.cw is None: return rng.integers(a, b, n)
        cw = self.cw[c]; lo, hi = cw[a], cw[b]
        if hi <= lo: return rng.integers(a, b, n)
        return np.clip(np.searchsorted(cw, rng.uniform(lo, hi, n), side='right') - 1, a, b - 1)
    def sample_band(self, c, lo, hi, n, rng):
        a, b = self.idx[c][lo], self.idx[c][min(hi + 1, 2001)]
        if b <= a: a, b = self.idx[c][max(lo - 20, 0)], self.idx[c][min(hi + 21, 2001)]
        return self._pick(c, a, b, n, rng)
    def sample_score(self, c, x, rng):
        """one template per requested score x (array); nearest available score if none"""
        out = np.empty(len(x), int)
        for i, xi in enumerate(x):
            a, b = self.idx[c][xi], self.idx[c][min(xi + 1, 2001)]
            k = 0
            while b <= a and k < 30:
                k += 1; a, b = self.idx[c][max(xi - k, 0)], self.idx[c][min(xi + k + 1, 2001)]
            out[i] = (rng.integers(a, b) if self.cw is None else self._pick(c, a, b, 1, rng)[0]) if b > a else min(self.idx[c][min(xi, 2000)], len(self.L[c]['crs']) - 1)
        return out

class Pool:
    FIELDS = dict(alive=bool, created=np.int32, expires=np.int32, birth=np.int32, cdn_start=np.int32, cdn_static=np.int8, incan=bool, french=bool,
                  edu=np.int8, cedu=np.int8, frn=np.int8, sp=bool, sp_edu=np.int8, sp_cdn=np.int8, sib=bool, frb=np.int8, fr2=np.int8,
                  noc=np.int16, nominated=bool, offer=np.int16, entered=np.int32, adj=np.int16, nolm=bool)
    def __init__(self, lib, prm, rng, cap=3_000_000):
        self.lib, self.p, self.rng, self.n = lib, prm, rng, 0
        for f, t in self.FIELDS.items(): setattr(self, f, np.zeros(cap, t))
        self.clb = np.zeros((cap, 4), np.int8); self.sp_clb = np.zeros((cap, 4), np.int8)
        # occupation mix by stream: IRCC invitees 2025-26 (default) or, with mix_file, another table in the same columns (e.g. the pool's own mix)
        mix = pd.read_csv(prm.get('mix_file') or '/home/claude/work/sandbox/data/noc_mix_2025_26.csv', dtype={'code': str})
        self.codes = sorted(set(mix.code)); self.code_i = {c: i for i, c in enumerate(self.codes)}
        self.base_band = None
        if 'band_lo' in mix.columns:   # pool mix by 50-point range; a range with under 500 people uses the stream's whole mix
            self.base_band = {}
            for prog, cls in (('CEC', 'in'), ('FSW', 'ab')):
                self.base_band[cls] = {}
                for b, g in mix[mix.prog == prog].groupby('band_lo'):
                    if g['T'].sum() >= 500:
                        w = np.zeros(len(self.codes)); np.add.at(w, [self.code_i[c] for c in g.code], g['T'].values); self.base_band[cls][int(b)] = w / w.sum()
            mix = mix.groupby(['prog', 'code', 'title'], as_index=False)['T'].sum()
        title = dict(zip(mix.code, mix.title))
        self.tier = np.array([TB.lmif_tier(c, title[c]) for c in self.codes])
        self.base = {}
        for prog, cls in (('CEC', 'in'), ('FSW', 'ab')):
            g = mix[mix.prog == prog]; w = np.zeros(len(self.codes)); w[[self.code_i[c] for c in g.code]] = g['T'].values; self.base[cls] = w / w.sum()
        # within healthcare, use who healthcare ROUNDS invited (IRCC, 2025 + Jan-Aug 2026, by stream): they sit at the relevant scores,
        # unlike CEC invitees (high scorers, nurse-heavy). Total healthcare share per stream is kept; only the mix inside it changes.
        H21_11 = {'33102': '3413', '42201': '4212', '32124+32129': '3219', '31301': '3012', '31102': '3112', '31120': '3131', '32120': '3211',
                  '31110': '3113', '31100+31101': '3111', '33101': '3212', '32109': '3237', '31302+31303': '3124', '31202': '3142', '32101': '3233',
                  '41300': '4152', '31103': '3114', '33103+33109': '3414', '31121': '3132', '31200': '4151', '32121': '3215', '32104': '3213',
                  '31111': '3121', '31300': '3011', '31112': '3141', '32201': '3236', '32111': '3222', '32103': '3214', '31203': '3143',
                  '32102': '3234', '32123': '3217', '31209': '3125', '32122': '3216', '31201': '3122'}
        hcf = pd.read_csv('/home/claude/work/hc_noc/Healthcare_invitees_by_NOC_IRCC_data_2024_2026.csv', dtype={'NOC 2021': str})
        hcf = hcf[hcf['NOC 2021'] != 'ALL']
        for cls, col in (() if prm.get('mix_file') else (('in', 'In Canada (CEC) 2025+26'), ('ab', 'Abroad (FSW/FST) 2025+26'))):   # a pool mix needs no invitee fix
            w = self.base[cls].copy(); hcm = np.array([c in TB.HC_2025 for c in self.codes]); tot = w[hcm].sum()
            neww = np.zeros(len(self.codes))
            for _, row in hcf.iterrows():
                c11 = H21_11.get(row['NOC 2021'])
                if c11 in self.code_i: neww[self.code_i[c11]] += float(row[col]) if pd.notna(row[col]) else 0.0
            if neww.sum() > 0:
                w[hcm] = 0.0; w[hcm] += neww[hcm] / neww[hcm].sum() * tot; self.base[cls] = w / w.sum()
        # arrival_cat_w: path of data/arrival_cat_weights.json ({year: {category: weight}}); the newcomer mix of each year is the latest
        # weights year at or before the arrival's (the first year's for earlier arrivals)
        acw = prm.get('arrival_cat_w'); acw = json.load(open(acw))['weights'] if isinstance(acw, str) else acw
        self._acw = {y: cat_weighted(self.base, self.codes, self.code_i, w, TB.cat_sets('2024-01-01')) for y, w in (acw or {}).items()}
        self._nbs = None
        try:
            import json as _j
            R = _j.load(open('/home/claude/work/recon/post_nov3_nophys.json'))['noc']
            self._nbs = np.zeros(len(self.codes), bool); self._nbs_mu = np.zeros(len(self.codes)); self._nbs_sd = np.ones(len(self.codes))
            for k21, v in R.items():
                c11 = H21_11.get(k21)
                if c11 in self.code_i:
                    i = self.code_i[c11]; self._nbs[i] = True; self._nbs_mu[i] = v['pre_mean'][1]; self._nbs_sd[i] = max((v['pre_p90'][1] - v['pre_p10'][1]) / 2.563, 10)
        except Exception:
            self._nbs = None
        # category signature per code (membership in the 2023-24, 2025 or 2026 lists)
        self.catmask = {}
        for when in ('2023-06-01', '2025-06-01', '2026-06-01'):
            for cat, (S, _, _) in TB.cat_sets(when).items():
                m = np.array([c in S for c in self.codes]); self.catmask[(cat, when[:4])] = m
        self.cats = TB.CATS
        self.fst = np.array([c[:2] in ('72', '73', '82', '92') or c[:3] in ('632', '633') for c in self.codes])   # FST: NOC 2011 skilled trades groups
        # learned curves over CRS 0..2000
        xs = X.astype(float)
        self.s_in = 1 / (1 + np.exp(-(xs - 440) / 45)) * 0.85 + 0.05          # prior: in-Canada share rises with score
        # calibration of the stream mix (Dec 3 2026) against IRCC invitees by program and score band (open data): logit shifts
        lo_w = np.clip((440 - xs) / 40, 0, 1); mid_w = np.clip(np.minimum((xs - 400) / 20, (515 - xs) / 25), 0, 1)
        lg = np.log(self.s_in / (1 - self.s_in)) + prm.get('sin_lo', 0.0) * lo_w + prm.get('sin_mid', 0.0) * mid_w
        self.s_in = np.clip(1 / (1 + np.exp(-lg)), 0.02, 0.98)
        self.s_fr = np.full(len(X), 0.07)
        if prm.get('sin_file') == 'start' and prm.get('occ_recon'): self._sin_from_file(prm['occ_recon'])
        self.s_in0 = self.s_in.copy()
        self.tilt = {c: np.ones(len(X)) for c in self.cats}
        import json as _json
        self._hcb = [(day(r['round_date']), int(r['itas']), int(r['cut']), r) for r in _json.load(open('/home/claude/work/recon/hc_invitee_bands.json'))['rows']]
        self._pending = []; self.band_log = []
        self.inflow = np.zeros(NB)                                         # entries per day per band (learned)
        self.nom_beta = prm.get('nom_beta0', 0.0)
        self.log = []
    # ---------------- basics
    def ids(self): return np.flatnonzero(self.alive[:self.n])
    def lm_pts(self, ix, cdn): return np.where(self.incan[ix] & (cdn >= 1) & ~self.nolm[ix], self.tier[self.noc[ix]], 0)
    def lmi_bonus(self, ix, cdn):
        """points the Nov 3 2026 labour market integration factor adds over the old grid, which already counts Canadian work length.
        lmi_rule 'official' (IRCC CRS criteria): factor = max(work length + high-wage experience, high-wage job offer), "points for either
        Canadian work experience ... or a high-wage job offer, but not both"; high-wage experience counts for Canadian work wherever the
        candidate is now; offer holds the offer's points (100/70/50, 0 outside high-wage occupations). Otherwise (old): offer and
        in-Canada occupation points added on top."""
        if self.p.get('lmi_rule') != 'official': return self.offer[ix] + self.lm_pts(ix, cdn)
        tier = np.where((cdn >= 1) & ~self.nolm[ix], self.tier[self.noc[ix]], 0)
        c5 = np.clip(cdn, 0, 5); work = np.where(self.sp[ix], CDN_M[c5], CDN_S[c5])   # the work-length points the old grid counts
        return np.maximum(tier, self.offer[ix] - work)
    def potential_nomination_gain(self, ix):
        if not self.p.get('cap_nomination_additional', False):
            return np.full(len(ix), 600, dtype=int)
        additional = self.cedu[ix].astype(int) + 15 * self.sib[ix].astype(int) + self.frb[ix].astype(int)
        return 600 - np.clip(additional, 0, 600)
    def nomination_gain(self, ix):
        return self.nominated[ix] * self.potential_nomination_gain(ix)
    def rule_pts(self, t, ix):
        """points the rules in force on day t (before Mar 25 2025) give on top of the library's (current-rule) score: arranged employment
        50/200 in the offer field, French 0 before Jun 6 2017 and 15/30 until Oct 19 2020, no siblings before Jun 6 2017, no Canadian
        study before Nov 19 2016. Before Nov 19 2016 a job offer was worth 600 and is carried as a nomination."""
        d = self.offer[ix].astype(int)
        if t < D201020:
            f = self.frb[ix].astype(int); d -= f if t < D170606 else f * 2 // 5
            if t < D170606: d -= 15 * self.sib[ix].astype(int)
            if t < D161119: d -= self.cedu[ix].astype(int)
        return d
    def score(self, t, ix=None, parts=False):
        ix = self.ids() if ix is None else ix
        age = ((t - self.birth[ix]) / 365.25).astype(int); cdn = self.cdn_years(t, ix)
        P = crs(age, self.edu[ix], self.clb[ix], cdn, self.frn[ix], self.sp[ix], self.sp_edu[ix], self.sp_clb[ix], self.sp_cdn[ix],
                self.cedu[ix].astype(int), self.sib[ix], self.frb[ix].astype(int))
        s = P['total'].astype(int) + self.fr2[ix]
        if t >= NOV3:
            s = s + self.lmi_bonus(ix, cdn)
        elif t < MAR25:   # a nominee's 600 already fills the 600-point cap on additional points, so a job offer adds nothing (MI s.8(2)(d))
            s = s + self.rule_pts(t, ix) - np.where(self.nominated[ix], self.offer[ix], 0)
        s = s + self.nomination_gain(ix) + self.adj[ix]
        return (s, cdn) if parts else s
    def cdn_years(self, t, ix): return np.where(self.incan[ix], np.clip(((t - self.cdn_start[ix]) / 365.25).astype(int), 0, 5), self.cdn_static[ix])
    def class_probs(self, x):
        """stream x French mix for new blocks at score x. French ability is more common abroad: fr_ratio = (French share abroad) /
        (French share in Canada), keeping the overall French share s_fr."""
        si, sf = self.s_in[x], self.s_fr[x]; rho = self.p.get('fr_ratio', 1.0)
        sfi = np.clip(sf / (si + (1 - si) * rho), 0, 0.95); sfa = np.clip(rho * sfi, 0, 0.95)
        return np.stack([si * (1 - sfi), (1 - si) * (1 - sfa), si * sfi, (1 - si) * sfa], 1)
    def _sigs(self, yr):
        if not hasattr(self, '_sigcache'): self._sigcache = {}
        if yr not in self._sigcache:
            M = np.stack([self.catmask[(c, yr)] for c in self.cats], 1)          # codes x categories
            sig, inv = np.unique(M, axis=0, return_inverse=True)
            self._sigcache[yr] = (sig, inv.ravel())
        return self._sigcache[yr]
    def _new_from_pool(self, q, t, x):
        """Dec 9: newcomers after the Oct 19 reconcile get an occupation group (healthcare list x Nov 3 tier) drawn from the pool's
        own mix in the same 10-point band and program (CEC or not), i.e. IRCC's Oct 19 table carried forward; occupation inside the group
        from IRCC's invitee mix. Pool mix cached for 7 days."""
        hcm = self.catmask[('Healthcare', '2026')]; tb = np.select([self.tier >= 55, self.tier >= 30, self.tier > 0], [70, 40, 20], 0)
        gcode = (~hcm).astype(int) * 4 + np.searchsorted([0, 20, 40, 70], tb)
        if getattr(self, '_pm_t', -999) < t - 7:
            ix = self.ids(); sc, cd = self.score(t, ix, parts=True); sc = sc - self.nomination_gain(ix); ce = (self.incan[ix] & (cd >= 1)).astype(int)
            M = np.zeros((2, NB, 8)); np.add.at(M, (ce[~self.nominated[ix]], band_of(sc)[~self.nominated[ix]], gcode[self.noc[ix][~self.nominated[ix]]]), 1)
            self._pm, self._pm_t = M + 0.5, t
        _, cq = self.score(t, q, parts=True); ce = (self.incan[q] & (cq >= 1)).astype(int); bq = band_of(x)   # band the newcomer was drawn for
        for c in (0, 1):
            for bb in np.unique(bq[ce == c]):
                m = q[(ce == c) & (bq == bb)]; pr = self._pm[c, bb] / self._pm[c, bb].sum(); gg = self.rng.choice(8, len(m), p=pr)
                for gi in np.unique(gg):
                    qq = m[gg == gi]; w = self.base['in' if c else 'ab'] * (gcode == gi)
                    if w.sum() <= 0: w = (gcode == gi).astype(float)
                    self.noc[qq] = self.rng.choice(len(self.codes), len(qq), p=w / w.sum())
    def _grp_fix(self, q, t, x, listed_only):
        """Dec 9 (working back from IRCC's Oct 19 table). Before the Oct 19 reset, the pool the model had built (mostly from its own
        new-profile occupation draw) is compared with IRCC's table per 50-point range x program x occupation group (healthcare yes/no x
        Nov 3 tier). F = IRCC share / model share (src/make_grp_fix.py). New profiles are moved between groups so their expected mix is
        the model's draw times F: a profile in a group with F < 1 moves with probability 1 - F, to groups with F > 1 in proportion to
        (F - 1) x model share. Occupation inside the new group from IRCC's invitee mix. Scores are not touched."""
        if not hasattr(self, '_gf'):
            J = json.load(open(self.p['new_grp_fix'])); self._gf = (np.array(J['edges']), np.array(J['F']), np.array(J['S']))
            hcm = self.catmask[('Healthcare', '2026')]; tb = np.select([self.tier >= 55, self.tier >= 30, self.tier > 0], [70, 40, 20], 0)
            self._gcode = (~hcm).astype(int) * 4 + np.searchsorted([0, 20, 40, 70], tb)
        edges, F, S = self._gf
        if not len(q): return
        _, cq = self.score(t, q, parts=True); ce = (self.incan[q] & (cq >= 1)).astype(int)
        k = np.clip(np.searchsorted(edges, x, side='right') - 1, 0, len(edges) - 2); g = self._gcode[self.noc[q]]
        allow = np.array([gi % 4 > 0 for gi in range(8)]) if listed_only else np.ones(8, bool)
        u = self.rng.random(len(q))
        for kk in np.unique(k):
            for c in (0, 1):
                m = np.flatnonzero((k == kk) & (ce == c))
                if not len(m): continue
                pi = S[kk, c] * allow; f = F[kk, c] * allow
                if pi.sum() <= 0: continue
                pi = pi / pi.sum(); z = (pi * f).sum()
                if z <= 0: continue
                f = f / z; recv = np.clip(f - 1, 0, None) * pi
                if recv.sum() <= 0: continue
                recv = recv / recv.sum(); mv = m[u[m] < np.clip(1 - f[g[m]], 0, 1)]
                if not len(mv): continue
                ng = self.rng.choice(8, len(mv), p=recv)
                for gi in np.unique(ng):
                    qq = q[mv[ng == gi]]
                    for inc in (True, False):
                        q2 = qq[self.incan[qq] == inc]
                        if not len(q2): continue
                        w = self.base['in' if inc else 'ab'] * (self._gcode == gi)
                        if w.sum() <= 0: w = (self._gcode == gi).astype(float)
                        self.noc[q2] = self.rng.choice(len(self.codes), len(q2), p=w / w.sum())
    def _mix_groups(self, cls_in, x):
        """(in Canada?, rows, occupation weights): one group per stream, or per stream x 50-point range with a banded mix_file"""
        for incan in (True, False):
            m = np.flatnonzero(cls_in == incan); cls = 'in' if incan else 'ab'
            if not len(m): continue
            if self.base_band is None: yield incan, m, self.base[cls]; continue
            b = (np.maximum(x[m], 1) - 1) // 50 * 50
            for bv in np.unique(b): yield incan, m[b == bv], self.base_band[cls].get(int(bv), self.base[cls])
    def pick_noc(self, cls_in, x, t, fr=None):
        """occupation for new/relabelled blocks: IRCC invitee mix by stream x learned category tilts at their score (two stages:
        category signature, then occupation within it)"""
        yr = list_year(t); sig, inv = self._sigs(yr); out = np.empty(len(x), np.int16)
        cmul = getattr(self, 'cat_mult', {})   # learned arrival rates: per category, or per category and stream (occ_learn)
        for incan, m, w0 in self._mix_groups(cls_in, x):
            sw = np.bincount(inv, weights=w0, minlength=len(sig))              # base weight of each signature
            fac = np.ones((len(m), len(sig)))
            for j, c in enumerate(self.cats):
                has = sig[:, j]
                if has.any(): fac[:, has] *= self.tilt[c][x[m]][:, None] * cmul.get((c, 'in' if incan else 'ab'), cmul.get(c, 1.0))
                if c == 'Healthcare' and has.any() and fr is not None and self.p.get('hc_fr_mult', 1.0) != 1.0:
                    # IRCC occupation data (Jan-Jun 2026): healthcare is far less common among French-round invitees than in the
                    # FSW invitee mix the sandbox starts from; French blocks are given a lower healthcare weight
                    fac[:, has] *= np.where(np.asarray(fr)[m], self.p['hc_fr_mult'], 1.0)[:, None]
                if c == 'Healthcare' and has.any() and self.p.get('hc_stream_ratio', 1.0) != 1.0:
                    # healthcare is relatively more common among candidates abroad than the invitee mixes alone imply
                    # (IRCC healthcare invitees 2025-26: 53% in Canada); ratio = abroad factor / in-Canada factor
                    r = self.p['hc_stream_ratio']; fac[:, has] *= (r ** 0.5 if not incan else r ** -0.5)
            W = fac * sw; W /= W.sum(1, keepdims=True)
            g = (self.rng.random(len(m))[:, None] > W.cumsum(1)).sum(1)
            g = np.minimum(g, len(sig) - 1)
            for k in np.unique(g):
                mm = m[g == k]; codes = np.flatnonzero(inv == k); ww = w0[codes]
                ww = ww / ww.sum() if ww.sum() > 0 else np.full(len(codes), 1 / len(codes))
                gl = self.p.get('gamma_listed', 0.0)
                if incan and gl and self.base_band is None and (self.tier[codes] > 0).any() and not (self.tier[codes] > 0).all():
                    # in-Canada occupation mix comes from CEC invitees (scores 500+); lower-scoring in-Canada candidates are less
                    # often in high-wage (listed) occupations: listed weight x exp(gamma * min(0, (x - 510) / 50)), within the same
                    # category group (category eligibility unchanged)
                    xx = x[mm].astype(float)[:, None]; isl = (self.tier[codes] > 0)[None, :]
                    W2 = ww[None, :] * np.where(isl, np.exp(gl * np.minimum(0, (xx - 510) / 50)), 1.0); W2 /= W2.sum(1, keepdims=True)
                    gg = (self.rng.random(len(mm))[:, None] > W2.cumsum(1)).sum(1); out[mm] = codes[np.minimum(gg, len(codes) - 1)]
                    continue
                if incan and self.p.get('noc_by_score') and self.base_band is None and self._nbs is not None and self._nbs[codes].any():
                    # sensitivity: within healthcare, occupations differ in typical score (reconstruction recon/post_nov3_nophys.json);
                    # keep the invitee mix at 485 and tilt it by each occupation's relative density elsewhere
                    xx = x[mm].astype(float)[:, None]; mu = self._nbs_mu[codes][None, :]; sd = self._nbs_sd[codes][None, :]
                    dens = np.exp(-0.5 * ((xx - mu) / sd) ** 2 + 0.5 * ((485 - mu) / sd) ** 2)
                    dens = np.where(self._nbs[codes][None, :], dens, 1.0); W2 = ww[None, :] * dens; W2 /= W2.sum(1, keepdims=True)
                    gg = (self.rng.random(len(mm))[:, None] > W2.cumsum(1)).sum(1); out[mm] = codes[np.minimum(gg, len(codes) - 1)]
                    continue
                out[mm] = codes[self.rng.choice(len(codes), len(mm), p=ww)]
        return out
    def _noc_before_points(self, ix, cls, x, t, tries=40):
        """Nov 3 2026 newcomers placed at score x (the points included): one whose occupation earns b points scored x - b before them,
        so P(occupation | x) is proportional to f(x - b) * mix(occupation | x - b), with f the arrival rate per point by band learned
        from IRCC's tables before Nov 3 (this stream's share) and mix the pre-reform occupation draw. Rejection sampling: propose a
        level b by f, draw at x - b, keep the draw if its occupation earns exactly b. b = occupation points for a candidate with 1+
        year of Canadian work (wherever they are now under lmi_rule 'official', in Canada otherwise); job offers are assigned later.
        shortcut: offers (2-6% of listed candidates) and p_lm are left out of b; upgrade if either is fitted above a few percent"""
        inc, fr, ci = cls.startswith('in'), cls.endswith('fr'), CLASSES.index(cls)
        gets = (self.cdn_years(t, ix) >= 1) & (inc or self.p.get('lmi_rule') == 'official')
        lv = np.unique(self.tier); todo = np.flatnonzero(gets)
        if not len(todo) or len(lv) < 2: return
        xs = np.clip(x[todo][:, None] - lv[None, :], 0, 2000); bi = band_of(xs)
        f = self.inflow_pre[bi] / (BHI - BLO + 1)[bi] * self.class_probs(xs.ravel())[:, ci].reshape(xs.shape)
        f = np.where(f.sum(1, keepdims=True) > 0, f, 1.0); f = f / f.sum(1, keepdims=True)
        for _ in range(tries):
            if not len(todo): return
            j = (self.rng.random(len(todo))[:, None] > f.cumsum(1)).sum(1); j = np.minimum(j, len(lv) - 1)
            o = self.pick_noc(np.full(len(todo), inc), np.clip(x[todo] - lv[j], 0, 2000), t, np.full(len(todo), fr))
            ok = self.tier[o] == lv[j]; self.noc[ix[todo[ok]]] = o[ok]; todo, f = todo[~ok], f[~ok]
        # shortcut: after `tries` rounds the rest keep the draw at x (rare: every level's occupations are scarce at its score)
    def _tmpl(self, ix, cls, tm, t):
        """write library template attributes into blocks ix (occupation, offer, dates of profile kept)"""
        L = self.lib.L[cls]; r = self.rng; k = len(ix); incan = cls.startswith('in')
        self.birth[ix] = t - (L['age'][tm] * 365.25 + r.uniform(0, 365, k)).astype(int)
        self.incan[ix] = incan; self.french[ix] = cls.endswith('fr')
        self.cdn_start[ix] = t - (L['cdn'][tm] * 365.25 + r.uniform(0, 365, k)).astype(int) if incan else 0
        self.cdn_static[ix] = 0 if incan else L['cdn'][tm]
        for f in ('edu', 'cedu', 'frn', 'sp', 'sp_edu', 'sp_cdn', 'sib', 'frb', 'fr2'): getattr(self, f)[ix] = L[f][tm]
        self.clb[ix] = L['clb'][tm]; self.sp_clb[ix] = L['sp_clb'][tm]
        self.adj[ix] = 0   # every caller aims the new template at a score that already includes the old offset (audit: it was counted twice)
    def _settle(self, t, ix, target, tol=3, iters=4):
        """After Nov 3 the score adds job-offer and occupation (LMIF) points on top of the library template. A block that is
        meant to sit at score `target` (a new entrant placed in a band, or a relabelled block that must keep its score) is
        given a template `bonus` points lower, so that template + bonus = target. Occupation and offer are kept."""
        if MAR25 <= t < NOV3 or not len(ix): return      # before Mar 25 2025 the rules by date move scores too
        ix = np.asarray(ix); target = np.asarray(target, int)
        for _ in range(iters):
            s, cdn = self.score(t, ix, parts=True); s = s - self.nomination_gain(ix)
            bad = np.abs(s - target) > tol
            if not bad.any(): return
            b = self.lmi_bonus(ix, cdn) if t >= NOV3 else self.rule_pts(t, ix)
            for inc in (True, False):
                for fr in (False, True):
                    m = bad & (self.incan[ix] == inc) & (self.french[ix] == fr)
                    if not m.any(): continue
                    cls = ('in' if inc else 'ab') + ('_fr' if fr else '')
                    tm = self.lib.sample_score(cls, np.clip(target[m] - b[m], 0, 2000), self.rng)
                    self._tmpl(ix[m], cls, tm, t)
    def add(self, cls, tmpl, t, created, settle=True, listed=False):
        if getattr(self, "_acw", None):   # pools restored from older checkpoints have no _acw
            self.base = self._acw[weights_year(self._acw, str((D0 + pd.Timedelta(days=int(t))).year))]
        k = len(tmpl); a = self.n; b = a + k; self.n = b; ix = np.arange(a, b)
        L = self.lib.L[cls]
        self.alive[a:b] = True; self.created[a:b] = created; self.expires[a:b] = created + 365; self.entered[a:b] = t
        self._tmpl(ix, cls, tmpl, t)
        if listed and cls.startswith('in'):
            # hypothesis H1 (Dec 3 audit): post-reform entrants are in-Canada workers in high-wage (listed) occupations,
            # occupation mix = IRCC CEC invitee mix restricted to listed codes
            lc = np.flatnonzero(self.tier > 0); w = self.base['in'][lc]; self.noc[a:b] = lc[self.rng.choice(len(lc), k, p=w / w.sum())]
            self.cdn_start[a:b] = np.minimum(self.cdn_start[a:b], t - 366)
        else:
            self.noc[a:b] = self.pick_noc(np.full(k, cls.startswith('in')), np.clip(L['crs'][tmpl], 0, 2000), t, np.full(k, cls.endswith('fr')))
            if settle and t >= NOV3 and self.p.get('arrival_base') and hasattr(self, 'inflow_pre'):   # placed at a score that includes the points
                self._noc_before_points(ix, cls, np.clip(L['crs'][tmpl], 0, 2000), t)   # (regular arrivals, settle=False, are placed before them)
            if self.p.get('new_occ_pool') and getattr(self, '_occ_done', False):
                self._new_from_pool(np.arange(a, b), t, np.clip(L['crs'][tmpl], 0, 2000))
        pf = self.p.get('phys_new_factor')
        if pf is not None and pf < 1 and (self.p.get('phys_new_factor_start') or getattr(self, '_occ_done', False)):
            # Dec 9: IRCC's physicians rounds invite every eligible physician (lowest scores 169-223), and their sizes (271 after 125 days,
            # 229 after 71) imply 2.2-3.2 newly eligible physicians a day; the model created far more. New physicians are kept with
            # probability pf; the rest get another healthcare occupation (same program; IRCC invitee mix), so healthcare totals stay.
            if not hasattr(self, '_physm'):
                self._physm = self.catmask[('Physicians', '2026')]; self._hcnp = self.catmask[('Healthcare', '2026')] & ~self._physm
            qn = np.arange(a, b); qn = qn[self._physm[self.noc[qn]] & (self.rng.random(len(qn)) > pf)]
            for inc in (True, False):
                q2 = qn[self.incan[qn] == inc]
                if len(q2):
                    pr = self.p.get('phys_relabel', 'hc')   # 'hc': any other healthcare occupation; 'hc_tier': healthcare with the same Nov 3
                    # tier (70: vets, nurse practitioners, physician assistants); 'nonhc_tier': non-healthcare occupations with tier 70
                    t70 = self.tier >= 55
                    msk = self._hcnp if pr == 'hc' else ((self._hcnp & t70) if pr == 'hc_tier' else (~self.catmask[('Healthcare', '2026')] & t70))
                    w = self.base['in' if inc else 'ab'] * msk
                    if w.sum() <= 0: w = msk.astype(float)
                    self.noc[q2] = self.rng.choice(len(self.codes), len(q2), p=w / w.sum())
        if self.p.get('new_grp_fix') and (self.p.get('new_grp_fix_start') or getattr(self, '_occ_done', False)):
            self._grp_fix(np.arange(a, b), t, np.clip(L['crs'][tmpl], 0, 2000), bool(listed and cls.startswith('in')))
        self.nominated[a:b] = False; self.offer[a:b] = 0; self.nolm[a:b] = False
        if t >= NOV3:
            plm = self.p.get('p_lm', 1.0)
            if plm < 1.0 and not listed and cls.startswith('in'): self.nolm[a:b] = self.rng.random(k) > plm   # Dec 8: listed primary occupation without qualifying Canadian work in it
            if self.p.get('p_lm_ab', 1.0) < 1.0 and not cls.startswith('in'): self.nolm[a:b] = self.rng.random(k) > self.p['p_lm_ab']
            self._assign_offers(ix)
            if settle: self._settle(t, ix, L['crs'][tmpl])
        elif t < MAR25:
            if t >= D161119: self._assign_ae(t, ix)
            if settle: self._settle(t, ix, L['crs'][tmpl])
        return ix
    # share of eligible profiles submitted with arranged-employment points (IRCC: Early Observations Nov 19 2016 - May 31 2017 5,145 of
    # 82,620; Year-End Reports 2019-2023, each year in 2-3 reports: 2017 9,173 of 162,409, 2018 9,694 of 195,670, 2019 12,841 of
    # 239,115, 2020 18,091 of 266,658, 2021 20,927 of 326,257, 2022 20,495 of 318,828, 2023 30,751 of 343,875).
    # shortcut: no count for 2024-Mar 2025 (2023's share used); upgrade when a 2024/2025 Year-End Report gives one
    AE_SHARE = {2016: .062, 2017: .056, 2018: .050, 2019: .054, 2020: .068, 2021: .064, 2022: .064, 2023: .089, 2024: .089, 2025: .089}
    def _assign_ae(self, t, ix):
        """arranged employment (Nov 19 2016 - Mar 24 2025) for new profiles: 200 points for 6.8% of them (2017 invitations 560 of
        8,195, the only year IRCC split 50/200), else 50"""
        k = len(ix); on = self.rng.random(k) < self.AE_SHARE[(D0 + pd.Timedelta(days=int(t))).year]
        self.offer[ix] = np.where(on, np.where(self.rng.random(k) < 0.068, 200, 50), 0)
    def rule_change(self, t):
        """Nov 19 2016: candidates whose 600 points were a job offer keep 50/200 (2015 invitations with 600 points: 18,570, of them
        4,105 nominees, so 78% job offers). Mar 25 2025: job-offer points removed from every candidate in the pool."""
        ix = self.ids()
        if t == D161119:
            nm = ix[self.nominated[ix]]; jo = nm[self.rng.random(len(nm)) < 14465 / 18570]
            self.nominated[jo] = False; self.offer[jo] = np.where(self.rng.random(len(jo)) < 0.068, 200, 50)
        elif t == MAR25:
            self.offer[ix] = 0
    def enter_band(self, bi, n, t, t_from, settle=True, listed=False):
        lo, hi = BANDS[bi][1], min(BANDS[bi][2], 1200)
        if n <= 0: return np.zeros(0, int)
        mid = np.clip((lo + hi) // 2 if bi < NB - 2 else lo + 15, 0, 2000)
        cp = self.class_probs(np.array([mid]))[0]
        if listed: cp = np.array([1.0, 0, 0, 0])
        cls = self.rng.choice(4, n, p=cp / cp.sum()); got = []
        for ci, c in enumerate(CLASSES):
            k = int((cls == ci).sum())
            if k: got.append(self.add(c, self.lib.sample_band(c, lo, hi, k, self.rng), t, self.rng.integers(t_from, t + 1, k), settle, listed))
        return np.concatenate(got) if got else np.zeros(0, int)
    def add_person(self, t, created, age, edu, clb, cdn_start, frn, noc, incan=True, sp=False, cedu=0, sib=False):
        a = self.n; self.n += 1
        self.alive[a] = True; self.created[a] = created; self.expires[a] = created + 365; self.entered[a] = t
        self.birth[a] = t - int(age * 365.25 + 180); self.incan[a] = incan; self.french[a] = False
        self.cdn_start[a] = cdn_start; self.cdn_static[a] = 0; self.edu[a] = edu; self.cedu[a] = cedu; self.frn[a] = frn
        self.sp[a] = sp; self.sp_edu[a] = 0; self.sp_cdn[a] = 0; self.sib[a] = sib; self.frb[a] = 0; self.fr2[a] = 0
        self.clb[a] = clb; self.sp_clb[a] = 0; self.noc[a] = self.code_i[noc]; self.nominated[a] = False; self.offer[a] = 0
        return a
    def swap_class(self, ix, new_cls, t):
        """replace attributes of blocks ix with templates of class new_cls at the same current score (profile date, occupation kept)"""
        if not len(ix): return
        s = np.clip(self.score(t, ix) - self.nomination_gain(ix), 0, 2000)
        tm = self.lib.sample_score(new_cls, s, self.rng); self._tmpl(ix, new_cls, tm, t)
        self._settle(t, ix, s)
    # ---------------- dynamics between events
    def _fr_convert(self, t1, dt):
        fc, r = self.p.get('fr_convert'), self.rng   # candidates already in the pool add a French result (NCLC 7+: +50 with English CLB 5+, CRS criteria)
        if fc:                     # [per day, lowest score, highest score, points gained]; the block moves up, pool total kept
            # Dec 22 2026 forward-test challenger: the simulation's French calls ran low after short gaps (bias -5.9 since Jul 2025). Fitted on
            # Jul-Dec 2025 French rounds only: [100, 350, 430, 50]; 2026 test French 8.38 -> 5.21 but PNP 30.2 -> 34.5 (setups A+B, 2 seeds)
            rate, lo, hi, gain = fc; ix = self.ids(); sc = self.score(t1, ix) - self.nomination_gain(ix)
            c = ix[~self.french[ix] & ~self.nominated[ix] & (sc >= lo) & (sc <= hi)]
            k = min(r.poisson(rate * dt), len(c))
            if k:
                # weights: candidates in Canada vs abroad (fr_convert_in), healthcare vs other occupations (hc_fr_mult, as for French
                # newcomers); both 1: no preference, the draw as before
                q, h = self.p.get('fr_convert_in', 1.0), self.p.get('hc_fr_mult', 1.0)
                if q == 1.0 and h == 1.0: pk = r.choice(c, k, replace=False)
                else:
                    w = np.where(self.incan[c], q, 1.0) * np.where(self.catmask[('Healthcare', list_year(t1))][self.noc[c]], h, 1.0)
                    k = min(k, int((w > 0).sum())); pk = r.choice(c, k, replace=False, p=w / w.sum()) if k else c[:0]
                tgt = self.score(t1, pk) - self.nomination_gain(pk) + gain
                if self.p.get('fr_lang2'):   # NCLC 7+ in French also earns second-language points (3 per ability at NCLC 7-8, 6 at 9+: 12-24,
                    # 22 with a spouse; CRS criteria), drawn as the library's French templates carry them; any old ones go (audit: +50 left ~16 out)
                    g = r.choice([12, 18, 24], len(pk), p=[.4, .35, .25]); tgt = tgt - self.fr2[pk] + np.where(self.sp[pk], np.minimum(g, 22), g)
                tgt = np.clip(tgt, 0, 2000)
                for inc in (True, False):
                    m = self.incan[pk] == inc
                    if m.any():
                        cls = 'in_fr' if inc else 'ab_fr'
                        self._tmpl(pk[m], cls, self.lib.sample_score(cls, tgt[m], r), t1); self._settle(t1, pk[m], tgt[m])
    def advance(self, t0, t1):
        dt = t1 - t0
        if dt <= 0: return
        p, r = self.p, self.rng
        off = (p.get('official_inflow') or {}).get(str((D0 + pd.Timedelta(days=int(t0))).year)) if t0 < FEED0 else None
        # before the feed: IRCC's yearly count of eligible profiles, [count, share by band, nominations] (run.official_inflow)
        # entries at the learned per-band rates, spread over the interval
        post = p.get('corr_post') and t0 >= NOV3 and hasattr(self, 'inflow_pre')
        for bi in range(NB - 1 if off is None else 0):
            lam = self.inflow[bi] * dt * (p.get('surge', 1.0) if t0 >= NOV3 and t1 <= p.get('surge_until', -1) else 1.0)
            if post:   # corr_post: arrivals learned from IRCC's tables after Nov 3 are counted there with the points included, so the part of
                # the rate above the pre-reform one is placed at a score that includes them (settle); the rest enters before the points
                lb = min(lam, self.inflow_pre[bi] * dt); lam, lx = lb, lam - lb
                if lx > 0: self.enter_band(bi, r.poisson(lx), t1, t0, settle=True)
            if lam > 0: self.enter_band(bi, r.poisson(lam), t1, t0, settle=False)
            sl = p.get('surge_listed')
            if sl and t0 >= NOV3 and BANDS[bi][1] >= sl[1] and BANDS[bi][2] <= sl[2]:
                nb = sum(1 for b in BANDS[:NB - 1] if b[1] >= sl[1] and b[2] <= sl[2])
                lam2 = sl[0] / nb * dt * 0.5 ** ((t0 - NOV3) / sl[3]) * (1.0 if t0 >= p.get('surge_from', 0) else 0.0)
                ss = p.get('surge_step')   # Dec 9: wave multiplied by ss[1] from day ss[0] (IRCC updated its job-offer page Nov 18)
                if ss and t0 >= ss[0]: lam2 *= ss[1]
                if lam2 > 0: self.enter_band(bi, r.poisson(lam2), t1, t0, settle=True, listed=p.get('surge_kind', 'listed') == 'listed')
        pe = p.get('policy_entrants')   # Dec 22: from Nov 3 2026 LMIA-exempt job offers count for FSW/FST (temporary public policy)
        if pe and t1 > NOV3:            # [per day, lowest score, highest score, French share, in-Canada share]
            rate, lo, hi, f, i = pe; bis = [b for b in range(NB - 1) if BANDS[b][1] >= lo and BANDS[b][2] <= hi]
            cp = np.array([(1 - f) * i, (1 - f) * (1 - i), f * i, f * (1 - i)])
            for bi in bis:
                k = r.poisson(rate / len(bis) * (t1 - max(t0, NOV3)))
                cnt = r.multinomial(k, cp) if k else np.zeros(4, int)
                for ci, c in enumerate(CLASSES):
                    if cnt[ci]: self.add(c, self.lib.sample_band(c, BANDS[bi][1], min(BANDS[bi][2], 1200), int(cnt[ci]), r), t1,
                                         r.integers(max(t0, NOV3), t1 + 1, int(cnt[ci])), True, False)
        self._fr_convert(t1, dt)
        ix = self.ids()
        # profile expiry: re-created (new profile date) or gone
        ex = ix[self.expires[ix] <= t1]
        if len(ex):
            again = r.random(len(ex)) < p['recreate']
            self.created[ex[again]] = self.expires[ex[again]]; self.expires[ex[again]] += 365
            self.alive[ex[~again]] = False
        if off is not None and len(off) > 3 and off[3] is not None: self.s_fr[:] = off[3]   # IRCC's French share that year (no French rounds yet)
        if off is not None:   # IRCC counts a re-created profile as a new submission, so new arrivals are the rest
            n_again = int(again.sum()) if len(ex) else 0
            total, w, nom = off[:3]; w = np.asarray(w, float)
            k = max(0, int(r.poisson(total / 365 * dt)) - n_again)
            for bi, kb in enumerate(r.multinomial(k, w / w.sum()) if k and w.sum() > 0 else []):
                if kb: self.enter_band(bi, int(kb), t1, t0, settle=False)
        ix = self.ids()
        # withdrawals / other exits (frozen blocks, if a caller sets any, are kept as they are)
        fz = getattr(self, 'frozen', set()); ixf = ix[~np.isin(ix, list(fz))] if fz else ix
        gone = ixf[r.random(len(ixf)) < 1 - np.exp(-(p['exit_rate'] + (p.get('exit_pre', 0.0) if off is not None else 0.0)) * dt / 365)]
        self.alive[gone] = False
        # language retests: one ability up by one level
        ix = self.ids(); ix = ix[~np.isin(ix, list(fz))] if fz else ix; up = ix[r.random(len(ix)) < 1 - np.exp(-p['retest_rate'] * dt / 365)]
        if len(up):
            j = self.clb[up].argmin(1); self.clb[up, j] = np.minimum(self.clb[up, j] + 1, 12)
        # PNP nominations between snapshots (rate learned at snapshots; before the feed, IRCC's yearly count when given)
        lam = (off[2] / 365 if off is not None else p['nom_rate']) * dt
        if lam > 0: self.nominate(r.poisson(lam), t1)
    def nominate(self, k, t, to_high_band_only=False):
        ix = self.ids(); ix = ix[~self.nominated[ix]]; fz = getattr(self, 'frozen', set())
        if fz: ix = ix[~np.isin(ix, list(fz))]
        if to_high_band_only and len(ix):
            scores = self.score(t, ix)
            ix = ix[(scores <= BHI[-2]) & (scores + self.potential_nomination_gain(ix) > BHI[-2])]
        if k <= 0 or not len(ix): return
        s = self.score(t, ix); w = np.exp(self.nom_beta * (s - 450) / 100.0) * np.where(self.incan[ix], self.p['nom_in_boost'], 1.0)
        pick = self.rng.choice(ix, min(k, len(ix)), replace=False, p=w / w.sum())
        self.nominated[pick] = True
    # ---------------- IRCC snapshot: predict, then reconcile
    def bands(self, t):
        s = self.score(t); return np.bincount(band_of(s), minlength=NB)
    def _rl(self, t, bi):
        rl = self.p.get('recon_listed')
        return bool(rl) and t >= NOV3 and BANDS[bi][1] >= rl[0] and BANDS[bi][2] <= rl[1]
    def snapshot(self, t, actual, t_prev):
        self._apply_pending(t)
        pred = self.bands(t).astype(float)
        if self.p.get('eta_frband', 0) > 0 and getattr(self, '_frF', None) is not None and self._frF.sum() > 0:
            # Dec 8 mirror loop: across 36 past intervals the sandbox's French rounds took too few people from 401-420 and too many
            # from 431-490 (miss per 1,000 French invitations). Where IRCC's count is lower than predicted after French rounds,
            # more French speakers sat there: raise the French share there, lower it where IRCC is higher.
            r = np.asarray(actual, float) - pred; xs = X.astype(float); lf = np.zeros(len(X)); eta = self.p['eta_frband']
            for bi, (nm, lo, hi) in enumerate(BANDS):
                if lo < 401 or hi > 500: continue
                g = float(np.clip(-r[bi] / max(self._frF[bi], 200.0), -1, 1)) * eta
                k = np.clip(np.minimum(xs - lo + 3, hi + 3 - xs) / 3.0, 0, 1); lf += g * k
            lg = np.log(self.s_fr / (1 - self.s_fr)) + lf; self.s_fr = np.clip(1 / (1 + np.exp(-lg)), 0.005, 0.9)
            if not hasattr(self, 'frband_log'): self.frband_log = []
            self.frband_log.append((t, self._frF.copy(), r.copy())); self._frF = np.zeros(NB)
        # A 601+ score does not by itself establish nomination status.
        d = int(actual[-1] - pred[-1])
        if d > 0: self.nominate(d, t, to_high_band_only=True)
        elif d < 0:
            ix = self.ids(); high = ix[self.score(t, ix) > BHI[-2]]
            if getattr(self, 'frozen', None): high = high[~np.isin(high, list(self.frozen))]
            high = self._surplus_high(t, high, -d)
            self.alive[self.rng.choice(high, min(-d, len(high)), replace=False)] = False
        dtl = max(t - t_prev, 7) if t_prev is not None else None   # per-day rates from tables 1-2 days apart multiplied their noise (audit)
        if t_prev is not None and t > t_prev and not (t >= NOV3 and self.p.get('pnp_floor_learn')):   # then learned at PNP rounds
            self.p['nom_rate'] = 0.6 * self.p['nom_rate'] + 0.4 * max(0.0, (self.p['nom_rate'] * dtl + d) / dtl)
        if self.p.get('official_inflow') and t_prev is not None and t <= FEED0 and t > t_prev:
            # before the feed, arrivals are IRCC's counts, so a pool above IRCC's table means too few left: learn the extra exit rate
            pt, at = float(pred.sum()), float(np.sum(actual))
            self.p['exit_pre'] = max(0.0, self.p.get('exit_pre', 0.0) + np.log(pt / max(at, 1.0)) * 365 / dtl)
        s = self.score(t); b = band_of(s); ix = self.ids(); corr = np.zeros(NB)
        for bi in range(NB - 1):
            dd = int(actual[bi] - (b == bi).sum()); corr[bi] = dd
            if dd > 0: self.enter_band(bi, dd, t, t_prev if t_prev is not None else t - 365, listed=self._rl(t, bi))
            elif dd < 0:
                m = ix[b == bi]; self.alive[self.rng.choice(m, min(-dd, len(m)), replace=False)] = False
        for _ in range(4):   # mirror IRCC's band counts exactly
            s2 = self.score(t); b2 = band_of(s2); ix2 = self.ids(); diff = np.array([int(actual[bi] - (b2 == bi).sum()) for bi in range(NB - 1)])
            if not np.any(diff): break
            for bi in np.flatnonzero(diff > 0):
                lo, hi = BANDS[bi][1], min(BANDS[bi][2], 1200); nw = self.enter_band(bi, int(diff[bi]), t, t_prev if t_prev is not None else t - 365, listed=self._rl(t, bi))
                if nw is None or not len(nw): continue
                sv = self.score(t, nw); out = nw[(sv < lo) | (sv > hi)]
                if len(out): self.adj[out] += (np.clip(self.score(t, out), lo, hi) - self.score(t, out)).astype(np.int16)
            s2 = self.score(t); b2 = band_of(s2); ix2 = self.ids()
            for bi in range(NB - 1):
                dd = int(actual[bi] - (b2 == bi).sum())
                if dd < 0: m = ix2[b2 == bi]; self.alive[self.rng.choice(m, min(-dd, len(m)), replace=False)] = False
        if t_prev is not None and t > t_prev and (t < NOV3 or self.p.get('learn_post', True)):
            a = self.p.get('learn_inflow_post', self.p['learn_inflow']) if t >= NOV3 else self.p['learn_inflow']
            self.inflow[:NB - 1] = np.maximum(0, (1 - a) * self.inflow[:NB - 1] + a * (self.inflow[:NB - 1] * dtl + corr[:NB - 1]) / dtl)
        return pred, corr
    # ---------------- rounds
    def eligible(self, t, kind, ix, cdn):
        if kind == 'CEC': return self.incan[ix] & (cdn >= 1)
        if kind == 'PNP': return self.nominated[ix]
        if kind == 'French': return self.french[ix]
        if kind == 'General': return np.ones(len(ix), bool)        # all-program rounds (to 2024; replays from Jan 2022)
        if kind == 'FSW': return ~self.incan[ix]                    # shortcut: FSW as candidates abroad (one 2023 round), upgrade if more appear
        if kind == 'FST': return self.fst[self.noc[ix]] & (self.offer[ix] > 0)   # FST needs a job offer or a certificate of qualification;
        # shortcut: certificates are not modelled, so only the job-offer half counts (FST rounds 2015-20); add them if FST rounds return
        if kind in self.cats:
            S, need_cdn, months = TB.cat_sets(D0 + pd.Timedelta(days=t))[kind]
            m = self.catmask[(kind, list_year(t))][self.noc[ix]]
            q = float(self.p.get('cat_foreign_q', 0.0))
            if q > 0 and not need_cdn:   # Dec 9: IRCC rule (2025: 6 months, 2026: 12 months, in Canada OR abroad, past 3 years). In-Canada
                # candidates short of the months in Canada can qualify on foreign experience; a fixed share q of them (stable per person) does.
                fo = ((ix.astype(np.uint64) * np.uint64(2654435761)) % np.uint64(4294967296)).astype(float) / 4294967296.0 < q
                exp_ok = np.where(self.incan[ix], ((t - self.cdn_start[ix]) >= months * 30.4) | fo, ~np.bool_(need_cdn))
            else:
                exp_ok = np.where(self.incan[ix], (t - self.cdn_start[ix]) >= months * 30.4, ~np.bool_(need_cdn))
            return m & exp_ok
        return np.zeros(len(ix), bool)
    def predict(self, t, kind, size):
        """cutoff the sandbox expects for a round of this size, from its current state only (no side effects)"""
        ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, kind, ix, cdn)
        e = np.flatnonzero(el); oo = e[np.lexsort((self.created[ix][e], -s[e]))]
        if kind == 'PNP' and self.p.get('pnp_all') and len(oo):   # IRCC's nominee rounds invite (almost) every nominee: 2026 sizes were
            return int(s[oo[-1]])                                  # 99-101% of the 601+ count the day before, so the cutoff is the lowest nominee
        return int(s[oo[size - 1]]) if len(oo) >= size else (int(s[oo[-1]]) if len(oo) else 0)
    def round(self, t, kind, size, actual=None):
        ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, kind, ix, cdn)
        order = lambda m: np.lexsort((self.created[ix][m], -s[m]))
        e = np.flatnonzero(el); oo = e[order(el)]
        pred = int(s[oo[size - 1]]) if len(oo) >= size else (int(s[oo[-1]]) if len(oo) else 0)
        rec = dict(day=t, kind=kind, size=size, pred=pred, actual=actual, n_elig=int(el.sum()))
        # a category with no occupation list known on this date (replays before 2025, e.g. 2023 transport) cannot be relabelled
        known = kind not in self.cats or bool(TB.cat_sets(D0 + pd.Timedelta(days=t))[kind][0])
        if actual is not None and kind != 'PNP' and known:
            rec.update(self.assimilate(t, kind, size, actual, ix, s, cdn, el))
            el = self.eligible(t, kind, ix, cdn) if kind not in ('CEC', 'French') else self.eligible(t, kind, ix, self.score(t, ix, parts=True)[1])
            s = self.score(t, ix); e = np.flatnonzero(el); oo = e[order(el)]
        if kind == 'PNP' and actual is not None:
            self.nom_beta += self.p['learn_nom'] * np.clip((actual - pred) / 100.0, -1, 1)
        if actual is not None and self.p.get('exact', True) and known and (kind in ('PNP', 'CEC', 'French') or kind in self.cats):
            # _make can switch eligibility only for these types; General/FSW/FST rounds (2015 replays) would get offsets on ineligible
            # blocks (audit: 659 of them in one FSW round) without reaching the size
            rec['exact_fix'] = self._exact(t, kind, size, int(actual))
            if kind == 'PNP': self._learn_pnp_floor(t, rec['exact_fix'])
            ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, kind, ix, cdn)
            e = np.flatnonzero(el); oo = e[order(el)]
        inv = ix[oo[:size]]; self.alive[inv] = False; self._inv = inv
        if kind == 'French' and self.p.get('eta_frband', 0) > 0:
            if not hasattr(self, '_frF'): self._frF = np.zeros(NB)
            self._frF += np.bincount(band_of(s[oo[:size]]), minlength=NB)[:NB]
        if kind == 'Healthcare' and actual is not None and self.p.get('eta_band', 0) > 0: self._band_lesson(t, size, actual, inv)
        rec['sim_cut_after'] = int(s[oo[min(size, len(oo)) - 1]]) if len(oo) else 0
        self.log.append(rec); return rec
    def _surplus_high(self, t, high, n):
        """pnp_floor_learn: after the reform PNP rounds fix the nominee count, so a 601+ surplus is non-nominees with the new points;
        remove those first when there are enough of them."""
        if t >= NOV3 and self.p.get('pnp_floor_learn') and (~self.nominated[high]).sum() >= n: return high[~self.nominated[high]]
        return high

    def _learn_pnp_floor(self, t, fix):
        """pnp_floor_learn (Dec 23, forward test): IRCC can invite only nominees who are in the pool, so after the reform the nominees the
        exact mirror had to add at a PNP round are nomination inflow the 601+ band no longer shows (it also holds non-nominees with the
        new points). Learn the daily nomination rate from that shortfall since the previous PNP round."""
        a, t0 = self.p.get('pnp_floor_learn'), getattr(self, '_pnp_t', None); self._pnp_t = t
        if not a or t < NOV3 or t0 is None: return
        short = fix['on'] + fix['created'] - fix['off']
        self.p['nom_rate'] = max(0.0, self.p['nom_rate'] + a * short / max(t - t0, 7))
        self.pnp_floor_log = getattr(self, 'pnp_floor_log', []) + [(t, short, self.p['nom_rate'])]
    def _make(self, t, kind, ix, make):
        if kind == 'PNP': self.nominated[ix] = make
        else: self._relabel(t, kind, ix, make)
    def _exact(self, t, kind, size, c, iters=8):
        """Mirror IRCC to the person: after the round is learned, exactly `size` eligible blocks must rank at or above the
        cutoff c and the size-th must score exactly c (IRCC's published cutoff is the lowest invited score). Relabels can move a
        score by a point or two (template gaps), and small categories may have nobody at c, so: relabel, and as a last resort
        create a block at c; any block left a point or two off is given an exact offset (adj). Returns what was done."""
        done = dict(off=0, on=0, created=0, adjusted=0)
        for _ in range(iters):
            ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, kind, ix, cdn)
            A = int((el & (s > c)).sum()); B = int((el & (s >= c)).sum())
            if A < size <= B: return done
            if A >= size:
                cand = np.flatnonzero(el & (s > c)); k = A - size + 1
                cand = cand[np.lexsort((-self.created[ix][cand], s[cand]))][:k]   # the ones just above c
                s0 = s[cand]; self._make(t, kind, ix[cand], False); done['off'] += len(cand)
                if kind == 'PNP': continue
                s1 = self.score(t, ix[cand]); bad = s1 > c   # relabelled out but still eligible-looking? (score shifts don't matter here)
                continue
            k = size - B
            need_cdn = kind in ('CEC', 'Physicians', 'SeniorManagers', 'Researchers')
            base = s - self.nomination_gain(ix)
            pool = ~el & ~self.nominated[ix] if kind != 'PNP' else ~self.nominated[ix]
            if need_cdn and kind != 'CEC': pool &= self.incan[ix] & (cdn >= 1)
            tgt = c - 600 if kind == 'PNP' else c
            distance = np.abs(base + self.potential_nomination_gain(ix) - c) if kind == 'PNP' else np.abs(base - tgt)
            cand = np.flatnonzero(pool & (distance <= 2))
            if len(cand) > k: cand = self.rng.choice(cand, k, replace=False)
            if len(cand):
                self._make(t, kind, ix[cand], True); done['on'] += len(cand)
                s1 = self.score(t, ix[cand]); d = (c - s1).astype(int)        # land exactly on c
                self.adj[ix[cand]] += d.astype(np.int16); done['adjusted'] += int((d != 0).sum())
                continue
            # nobody near the cutoff can be made eligible: create k blocks at c (small categories, very low PNP cutoffs)
            cls = 'in' if (need_cdn or kind == 'CEC') else 'ab'
            tm = self.lib.sample_score(cls, np.full(k, max(tgt, 0)), self.rng)
            new = self.add(cls, tm, t, np.full(k, t), settle=False)
            self.cdn_start[new] = np.minimum(self.cdn_start[new], t - 400)
            self._make(t, kind, new, True); s1 = self.score(t, new); self.adj[new] += (c - s1).astype(np.int16); done['created'] += k
        return done
    def _band_lesson(self, t, size, cut, inv):
        """IRCC's pool snapshots before/after a healthcare round measure how many invitees came from each score band.
        Where the sandbox's invitees differ, the score shape of healthcare arrivals was wrong: adjust the healthcare tilt in that
        band. The snapshot after the round is published with a later round, so the lesson is queued until then (no leakage)."""
        row = next((r for d, n, c, r in self._hcb if d >= t and d <= t + 30 and n == size and c == cut), None)
        if row is None: return
        sv = self.score(t, inv); eta = self.p['eta_band']; lf = np.zeros(len(X)); xs = X.astype(float); rec = {}
        for b, lo, hi in (('461-470', 461, 470), ('471-480', 471, 480), ('481-490', 481, 490), ('491-500', 491, 500), ('above_501_implied', 501, 600)):
            if hi < cut: continue
            T = max(float(row[b]), 1.0); S = max(float(((sv >= lo) & (sv <= hi)).sum()), 1.0)
            ratio = float(np.clip(T / S, 0.4, 2.5)); rec[b] = (int(T), int(S))
            k = np.clip(np.minimum(xs - lo + 3, hi + 3 - xs) / 3.0, 0, 1) if b != 'above_501_implied' else np.where(xs >= 498, np.clip((xs - 498) / 3, 0, 1) * np.exp(-np.maximum(xs - 540, 0) / 30), 0)
            lf = lf + np.log(ratio) * eta * k
        self._pending.append((day(row['round_date']) + 1, lf)); self.band_log.append((t, cut, rec))
    def _apply_pending(self, t):
        keep = []
        for d, lf in self._pending:
            if t >= d: self.tilt['Healthcare'] = np.clip(np.exp(np.log(self.tilt['Healthcare']) + lf), 0.2, 5.0)
            else: keep.append((d, lf))
        self._pending = keep
    def _last_invited_mask(self, n):
        m = np.zeros(n, bool); m[self._inv] = True; return m
    def _stream_pick(self, kind, ix, cand, k, w, adding, el_ref):
        """Healthcare relabels follow IRCC's measured stream split of healthcare invitees (2025-26: 53% in Canada, hc_in_target)
        instead of the pool's stream mix. adding=True: blocks made healthcare; False: blocks taken out of healthcare."""
        r = self.rng   # Dec 22: other categories can follow IRCC's published stream split too (stream_targets: {kind: in-Canada share})
        tgt = (self.p.get('stream_targets') or {}).get(kind, self.p.get('hc_in_target') if kind == 'Healthcare' else None)
        if tgt is None or k <= 0:
            return cand[r.choice(len(cand), k, replace=False, p=w / w.sum())] if k else cand[:0]
        inc = self.incan[ix][cand]
        if adding: n_in = int(round(tgt * k))
        else:
            E_in = int((self.incan[ix] & el_ref).sum()); E = int(el_ref.sum()); n_in = int(np.clip(E_in - tgt * (E - k), 0, k))
        out = []
        for want, m in ((n_in, inc), (k - n_in, ~inc)):
            cc = cand[m]; ww = w[m]; kk = min(want, len(cc))
            if kk: out.append(cc[r.choice(len(cc), kk, replace=False, p=ww / ww.sum())])
        got = np.concatenate(out) if out else cand[:0]
        if len(got) < k:   # one stream ran short: fill from the rest
            rest = np.setdiff1d(cand, got); wr = w[np.searchsorted(cand, rest)] if len(rest) else w[:0]
            kk = min(k - len(got), len(rest))
            if kk: got = np.concatenate([got, rest[r.choice(len(rest), kk, replace=False, p=wr / wr.sum())]])
        return got
    def assimilate(self, t, kind, size, c, ix, s, cdn, el):
        """make the sandbox reproduce IRCC's real cutoff c with the fewest relabels, and teach the curves"""
        A = int((el & (s > c)).sum()); B = int((el & (s >= c)).sum()); r = self.rng
        grp = 'cec' if kind == 'CEC' else ('fr' if kind == 'French' else 'cat')
        eta = self.p.get('eta_' + grp, self.p['learn_curve'])
        if B < size:
            need = size - B
            cand = np.flatnonzero(~el & (s >= c) & ~self.nominated[ix])
            if kind in ('Physicians', 'SeniorManagers', 'Researchers'): cand = cand[self.incan[ix][cand] & (cdn[cand] >= 1)]
            w = np.exp(-(s[cand] - c) / 25.0); k = min(need, len(cand))
            pick = self._stream_pick(kind, ix, cand, k, w, True, el & (s >= c))
            self._relabel(t, kind, ix[pick], True); ratio = size / max(B, 1)
        elif A >= size:
            cand = np.flatnonzero(el & (s > c)); k = A - size + 1
            w = np.exp(-(s[cand] - c) / 25.0)
            pick = self._stream_pick(kind, ix, cand, k, w, False, el & (s > c))
            self._relabel(t, kind, ix[pick], False); ratio = size / max(A + 1, 1)
        else:
            ratio = 1.0; k = 0
        # carry part of the lesson to the blocks just below the cutoff (they decide the next round)
        W, om = int(self.p.get('win', 30)), self.p.get('om_' + grp, self.p.get('win_strength', 0.5))
        if om > 0 and ratio != 1.0:
            rw = ratio ** om; inw = (s >= c - W) & (s < c) & ~self.nominated[ix]
            mem = np.flatnonzero(el & inw); non = np.flatnonzero(~el & inw)
            if kind in ('Physicians', 'SeniorManagers', 'Researchers'): non = non[self.incan[ix][non] & (cdn[non] >= 1)]
            target = int(round(len(mem) * rw)); d = target - len(mem)
            if d > 0 and len(non): self._relabel(t, kind, ix[self._stream_pick(kind, ix, non, min(d, len(non)), np.ones(len(non)), True, el & inw)], True)
            elif d < 0 and len(mem): self._relabel(t, kind, ix[self._stream_pick(kind, ix, mem, min(-d, len(mem)), np.ones(len(mem)), False, el & inw)], False)
        # local, shrinking update: the lesson is about the blocks near this cutoff, so it fades with distance and decays toward the prior
        xs = X.astype(float); lam = self.p.get('shrink', 0.08)
        kw = float(self.p.get('kw', 40)) if kind not in ('CEC', 'French') else (float(self.p.get('kw_fr', 40)) if kind == 'French' else 40.0)
        K = np.where(xs >= c, np.where(xs <= c + kw, 1.0, np.exp(-(xs - c - kw) / kw)), np.exp(-(c - xs) / max(W / 2, 1)))
        lf = np.log(max(ratio, 1e-3)) * eta * K
        if kind == 'CEC':
            lg = (1 - lam) * np.log(self.s_in / (1 - self.s_in)) + lam * np.log(self.s_in0 / (1 - self.s_in0)) + lf
            self.s_in = np.clip(1 / (1 + np.exp(-lg)), 0.02, 0.98)
        elif kind == 'French':
            lg = (1 - lam) * np.log(self.s_fr / (1 - self.s_fr)) + lam * np.log(0.07 / 0.93) + lf
            self.s_fr = np.clip(1 / (1 + np.exp(-lg)), 0.005, 0.9)
        elif kind in self.cats:
            self.tilt[kind] = np.clip(np.exp((1 - lam) * np.log(self.tilt[kind]) + lf), 0.2, 5.0)
        return dict(relabelled=int(k), ratio=round(float(ratio), 3), A=A, B=B)
    def _relabel(self, t, kind, ix, make):
        if kind == 'CEC':
            for fr in (False, True):
                m = ix[self.french[ix] == fr]
                if len(m): self.swap_class(m, ('in' if make else 'ab') + ('_fr' if fr else ''), t)
        elif kind == 'French':
            for inc in (True, False):
                m = ix[self.incan[ix] == inc]
                if len(m): self.swap_class(m, ('in' if inc else 'ab') + ('_fr' if make else ''), t)
        elif kind in self.cats:
            yr = list_year(t); cm = self.catmask[(kind, yr)]
            for inc in (True, False):
                m = ix[self.incan[ix] == inc]
                if not len(m): continue
                w = self.base['in' if inc else 'ab'] * (cm if make else ~cm)
                if w.sum() == 0: w = cm.astype(float) if make else (~cm).astype(float)
                s0 = np.clip(self.score(t, m) - self.nomination_gain(m), 0, 2000)
                self.noc[m] = self.rng.choice(len(self.codes), len(m), p=w / w.sum())
                self._settle(t, m, s0)
    # ---------------- Dec 8 2026: IRCC customized table, pool by program x primary occupation x 50-point CRS range (Oct 19 2026)
    def _sin_from_file(self, path):
        """in-Canada (CEC) share of new blocks by score = IRCC's Oct 19 2026 stock share of CEC by 50-point range (logit-interpolated
        between range midpoints; flat outside 276-525). Used from the start ('start') or from the Oct 19 reconcile on ('recon')."""
        import json as _j
        T = _j.load(open(path)) if isinstance(path, str) else path
        mids = np.array([(rg['lo'] + min(rg['hi'], 600)) / 2 for rg in T['ranges'] if 250 <= rg['lo'] <= 501])
        sh = np.array([rg['cec_share'] for rg in T['ranges'] if 250 <= rg['lo'] <= 501]); lg = np.log(sh / (1 - sh))
        xs = X.astype(float); v = np.interp(xs, mids, lg)
        self.s_in = np.clip(1 / (1 + np.exp(-v)), 0.02, 0.98)
    def cat_recon(self, t, targets):
        """Make the pool on day t hold IRCC's published number of candidates per occupation category (e.g. the 2024 Year-End Report,
        Table 17a, pool on Dec 1 2024), keeping each category's score shape: blocks are relabelled in or out at random, the ones added
        weighted by the category's own share at their 10-point score. Nominees untouched. targets: {category: count}"""
        if getattr(self, 'p', {}).get('cat_learn'):   # a later official count also says how fast each category's arrivals came in: profiles
            # last 12 months, so the stock 11 months on is mostly new arrivals; the ratio scales that category's arrivals from then on (capped x3)
            seen = self.__dict__.setdefault('cat_seen', set()); cm = self.__dict__.setdefault('cat_mult', {})
            ix = self.ids(); _, cdn = self.score(t, ix, parts=True)
            for k, want in targets.items():
                if k in seen: cm[k] = cm.get(k, 1.0) * float(np.clip(want / max(int(self.eligible(t, k, ix, cdn).sum()), 1), 1 / 3, 3))
                seen.add(k)
        log = {}
        for k, want in targets.items():
            ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, k, ix, cdn); have = int(el.sum()); nm = ~self.nominated[ix]
            if want > have:
                cand = np.flatnonzero(~el & nm)
                b = np.clip(s // 10, 0, 199); den = np.bincount(b[el], minlength=200) / np.maximum(np.bincount(b, minlength=200), 1)
                w = den[b[cand]] + 1e-9; pick = cand[self.rng.choice(len(cand), min(want - have, len(cand)), replace=False, p=w / w.sum())]
                self._relabel(t, k, ix[pick], True)
            elif want < have:
                c = np.flatnonzero(el & nm); self._relabel(t, k, ix[self.rng.choice(c, min(have - want, len(c)), replace=False)], False)
            ix = self.ids(); s, cdn = self.score(t, ix, parts=True); log[k] = (have, int(self.eligible(t, k, ix, cdn).sum()), want)
        return log
    def _occ_learn(self, L, T, t):
        """Dec 23: IRCC's Oct 19 count per category (L: {category: count}, 2026 lists, non-nominees, occupation only) also says how fast
        each category's candidates arrive. Profiles last 12 months, so the pool on Oct 19 is mostly the past year's arrivals; the ratio
        scales that category's arrivals from then on (capped x3, as cat_learn). The model's count is first standardized to IRCC's program
        x 50-point-range totals in T (its category share in each cell x IRCC's cell size), because from Oct 19 on newcomers' program split
        comes from the same table (sin_file 'recon'); a raw count would also carry the model's program-mix error (CEC 47% of the pool
        before the correction vs IRCC's 73%) into the occupation rates."""
        ix = self.ids(); ix = ix[~self.nominated[ix]]; s, cdn = self.score(t, ix, parts=True); s = s - self.nomination_gain(ix)
        edges = np.array(T['edges']); nc = len(edges) - 1
        cell = np.clip(np.searchsorted(edges, s, side='right') - 1, 0, nc - 1) * 2 + (self.incan[ix] & (cdn >= 1))
        tot = np.bincount(cell, minlength=2 * nc).astype(float)
        size = np.array([[rg['FSW']['n'], rg['CEC']['n']] for rg in T['ranges']], float).ravel()   # cell = range * 2 + CEC
        cm = self.__dict__.setdefault('cat_mult', {})
        for k, want in L.items():
            have = np.bincount(cell, weights=self.catmask[(k, '2026')][self.noc[ix]].astype(float), minlength=2 * nc)
            std = have / np.maximum(tot, 1) * size
            if isinstance(want, (list, tuple)):   # [CEC, abroad]: one rate per stream (in Canada / abroad newcomers)
                for j, cls in ((0, 'in'), (1, 'ab')):
                    cm[(k, cls)] = cm.get((k, cls), cm.get(k, 1.0)) * float(np.clip(want[j] / max(float(std[1 - j::2].sum()), 1), 1 / 3, 3))
            else: cm[k] = cm.get(k, 1.0) * float(np.clip(want / max(float(std.sum()), 1), 1 / 3, 3))
    def occ_recon(self, t, T):
        """Make the pool on day t match IRCC's Oct 19 2026 table (RTS000000043447) in shares, keeping every block's score:
        (1) program mix per 50-point range: CEC (in Canada, >= 1 year Canadian work) vs FSW/FST, by swapping templates at the same
        score; (2) inside each range x program, the mix of occupation groups (healthcare list x Nov 3 occupation tier 0/20/40/70),
        by redrawing occupations from IRCC's invitee mix of that stream restricted to the group. Nominees untouched. T: targets json."""
        if self.p.get('occ_learn'): self._occ_learn(self.p['occ_learn'], T, t)
        ix = self.ids(); s, cdn = self.score(t, ix, parts=True); s = s - self.nomination_gain(ix); nm = ~self.nominated[ix]; r = self.rng
        edges = np.array(T['edges']); k_of = np.clip(np.searchsorted(edges, s, side='right') - 1, 0, len(edges) - 2)
        cec = self.incan[ix] & (cdn >= 1); log = dict(swapped_to_cec=0, swapped_to_abroad=0, occ_moved=0)
        for k, rg in enumerate(T['ranges']):
            m = nm & (k_of == k); n = int(m.sum())
            if n == 0: continue
            want = int(round(rg['cec_share'] * n)); have = int((m & cec).sum())
            if want > have:
                c = np.flatnonzero(m & ~self.incan[ix]); kk = min(want - have, len(c))
                if kk:
                    pk = ix[r.choice(c, kk, replace=False)]
                    for fr in (False, True):
                        q = pk[self.french[pk] == fr]
                        if len(q): self.swap_class(q, 'in_fr' if fr else 'in', t)
                    log['swapped_to_cec'] += kk
            elif want < have:
                c = np.flatnonzero(m & cec); kk = have - want
                pk = ix[r.choice(c, kk, replace=False)]
                for fr in (False, True):
                    q = pk[self.french[pk] == fr]
                    if len(q): self.swap_class(q, 'ab_fr' if fr else 'ab', t)
                log['swapped_to_abroad'] += kk
        s, cdn = self.score(t, ix, parts=True); s = s - self.nomination_gain(ix); cec = self.incan[ix] & (cdn >= 1)
        k_of = np.clip(np.searchsorted(edges, s, side='right') - 1, 0, len(edges) - 2)
        hcm = self.catmask[('Healthcare', '2026')]; tb = np.select([self.tier >= 55, self.tier >= 30, self.tier > 0], [70, 40, 20], 0)
        if 'groups' in T:   # Dec 9 (whole pool): groups = 2026 category (HC/STEM/TRADES/EDU/TRANSPORT/OTHER) x tier, keys '<cat>_<tier>'
            cc = np.full(len(self.codes), 'OTHER', dtype=object)
            for cnm, kk in (('TRANSPORT', 'Transport'), ('EDU', 'Education'), ('TRADES', 'Trades'), ('STEM', 'STEM'), ('HC', 'Healthcare')) + ((('PHYS', 'Physicians'),) if any(g.startswith('PHYS_') for g in T['groups']) else ()):
                cc[self.catmask[(kk, '2026')]] = cnm   # later assignments win: priority HC > STEM > TRADES > EDU > TRANSPORT
            G = list(T['groups']); gmask = {g: (cc == g.split('_')[0]) & (tb == int(g.split('_')[1])) for g in G}
        else:
            G = [(h, tv) for h in (True, False) for tv in (0, 20, 40, 70)]
            gmask = {g: (hcm == g[0]) & (tb == g[1]) for g in G}
        g_of_code = np.zeros(len(self.codes), int)
        for gi, g in enumerate(G): g_of_code[gmask[g]] = gi
        for k, rg in enumerate(T['ranges']):
            for p, pm in (('CEC', cec), ('FSW', ~cec)):
                cell = np.flatnonzero(nm & (k_of == k) & pm); n = len(cell)
                if n == 0: continue
                sh = np.array([rg[p][g] if isinstance(g, str) else rg[p][f'{int(g[0])}_{g[1]}'] for g in G], float)
                if sh.sum() <= 0: continue
                tgt = np.floor(sh / sh.sum() * n).astype(int); rem = n - tgt.sum()
                if rem > 0: tgt[np.argsort(-(sh / sh.sum() * n - tgt))[:rem]] += 1
                gb = g_of_code[self.noc[ix[cell]]]; have = np.bincount(gb, minlength=len(G))
                donors = []
                for gi in range(len(G)):
                    if have[gi] > tgt[gi]: donors.append(r.choice(cell[gb == gi], have[gi] - tgt[gi], replace=False))
                if not donors: continue
                donors = np.concatenate(donors); r.shuffle(donors); pos = 0
                for gi in range(len(G)):
                    need = tgt[gi] - have[gi]
                    if need <= 0: continue
                    d = ix[donors[pos:pos + need]]; pos += need
                    for inc in (True, False):
                        q = d[self.incan[d] == inc]
                        if not len(q): continue
                        w = self.base['in' if inc else 'ab'] * gmask[G[gi]]
                        if w.sum() <= 0: w = gmask[G[gi]].astype(float)
                        if w.sum() <= 0: continue
                        self.noc[q] = r.choice(len(self.codes), len(q), p=w / w.sum())
                    log['occ_moved'] += len(d)
        sh = int(self.p.get('hc_shift', 0))
        if sh:   # Dec 8 scenario: move healthcare between 451-475 and 476-500 inside IRCC's 451-500 total (swap occupations of
            # healthcare / non-healthcare pairs with the same program and tier bucket, so every IRCC 50-point target still holds)
            s2, cdn2 = self.score(t, ix, parts=True); s2 = s2 - self.nomination_gain(ix); cec2 = self.incan[ix] & (cdn2 >= 1)
            hcb = hcm[self.noc[ix]]; tbb = tb[self.noc[ix]]; lo_ = nm & (s2 >= 451) & (s2 <= 475); hi_ = nm & (s2 >= 476) & (s2 <= 500)
            src, dst = (lo_, hi_) if sh > 0 else (hi_, lo_); left = abs(sh); moved = 0
            for pm in (cec2, ~cec2):
                for tv in (0, 20, 40, 70):
                    a = np.flatnonzero(src & pm & hcb & (tbb == tv)); b = np.flatnonzero(dst & pm & ~hcb & (tbb == tv))
                    tot_hc = int((src & hcb).sum()); k = int(round(abs(sh) * len(a) / max(tot_hc, 1)))
                    k = min(k, len(a), len(b), left)
                    if k <= 0: continue
                    ia = ix[r.choice(a, k, replace=False)]; ib = ix[r.choice(b, k, replace=False)]
                    na, nb = self.noc[ia].copy(), self.noc[ib].copy(); self.noc[ia], self.noc[ib] = nb, na; left -= k; moved += k
            log['hc_shift_moved'] = moved * (1 if sh > 0 else -1)
        lt_raw = self.p.get('listed_tilt', 0); lts = list(lt_raw) if isinstance(lt_raw, (list, tuple)) else [float(lt_raw)] * 3
        if any(lts):   # Dec 9 scenario: where listed-job (Nov 3 tier) CEC candidates sit inside each 50-point range; IRCC's table fixes only
            # the 50-point totals. Swap occupations between listed blocks in one half of the range and non-listed blocks in the other half
            # (same program, same healthcare status), so every IRCC 50-point target still holds. lt > 0 moves them toward the top.
            s3, cdn3 = self.score(t, ix, parts=True); s3 = s3 - self.nomination_gain(ix); cec3 = self.incan[ix] & (cdn3 >= 1)
            lst = self.tier[self.noc[ix]] > 0; hcb3 = hcm[self.noc[ix]]; moved = 0
            for lo, lt in zip((351, 401, 451), lts):
                if not lt: continue
                low = nm & cec3 & (s3 >= lo) & (s3 <= lo + 24); up = nm & cec3 & (s3 >= lo + 25) & (s3 <= lo + 49)
                src, dst = (low, up) if lt > 0 else (up, low)
                for h in (True, False):
                    a = np.flatnonzero(src & lst & (hcb3 == h)); b = np.flatnonzero(dst & ~lst & (hcb3 == h))
                    k = min(int(round(abs(lt) * len(a))), len(b))
                    if k <= 0: continue
                    ia = ix[r.choice(a, k, replace=False)]; ib = ix[r.choice(b, k, replace=False)]
                    na, nb = self.noc[ia].copy(), self.noc[ib].copy(); self.noc[ia], self.noc[ib] = nb, na; moved += k
            log['listed_tilt_moved'] = moved; log['listed_tilt'] = lts
        mv = self.p.get('listed_moves')
        if mv:   # Dec 9: targeted version of listed_tilt. Each move [src_lo, src_hi, dst_lo, dst_hi, frac] swaps occupations between listed CEC
            # blocks scoring src_lo..src_hi and non-listed CEC blocks scoring dst_lo..dst_hi (same program, same healthcare status) on Oct 19.
            # Scores do not change, so IRCC's 10-point pool counts and its 50-point occupation totals still hold.
            s4, cdn4 = self.score(t, ix, parts=True); s4 = s4 - self.nomination_gain(ix); cec4 = nm & self.incan[ix] & (cdn4 >= 1)
            lst4 = self.tier[self.noc[ix]] > 0; hcb4 = hcm[self.noc[ix]]; mvd = []
            for a_lo, a_hi, b_lo, b_hi, fr in mv:
                src = cec4 & (s4 >= a_lo) & (s4 <= a_hi); dst = cec4 & (s4 >= b_lo) & (s4 <= b_hi); k_tot = 0
                for h in (True, False):
                    a = np.flatnonzero(src & lst4 & (hcb4 == h)); b = np.flatnonzero(dst & ~lst4 & (hcb4 == h))
                    k = min(int(round(fr * len(a))), len(b))
                    if k <= 0: continue
                    ia = ix[r.choice(a, k, replace=False)]; ib = ix[r.choice(b, k, replace=False)]
                    na, nb = self.noc[ia].copy(), self.noc[ib].copy(); self.noc[ia], self.noc[ib] = nb, na; k_tot += k
                mvd.append(k_tot)
            log['listed_moves'] = mv; log['listed_moves_n'] = mvd
        if t >= NOV3: self._settle(t, ix, s)
        if self.p.get('sin_file') == 'recon': self._sin_from_file(T); self.s_in0 = self.s_in.copy()
        od = self.p.get('occ_delta')
        if od:   # Dec 9 inverse solve (inverse_solve.py): change in CEC people per occupation group x 10-point band on Oct 19; every band's
            # changes sum to zero (score kept) and every group's changes sum to zero per 50-point range (IRCC's table kept). Relabel by
            # redrawing occupations of donor-group blocks from the receiving group (IRCC CEC invitee mix inside that group).
            Dd = json.load(open(od)) if isinstance(od, str) else od
            s6, cdn6 = self.score(t, ix, parts=True); s6 = s6 - self.nomination_gain(ix); b6 = band_of(s6); cec6 = nm & self.incan[ix] & (cdn6 >= 1)
            g6 = g_of_code[self.noc[ix]]; nrel = 0
            for j, bb in enumerate(Dd['bands']):
                dlt = np.array([row[j] for row in Dd['delta']]); give = [gi for gi in range(len(G)) if dlt[gi] < 0]; take = [gi for gi in range(len(G)) if dlt[gi] > 0]
                if not give or not take: continue
                pool = []
                for gi in give:
                    c = np.flatnonzero(cec6 & (b6 == bb) & (g6 == gi)); k = min(-int(dlt[gi]), len(c))
                    if k > 0: pool.append(r.choice(c, k, replace=False))
                if not pool: continue
                pool = np.concatenate(pool); r.shuffle(pool); pos = 0
                for gi in take:
                    q = ix[pool[pos:pos + int(dlt[gi])]]; pos += int(dlt[gi])
                    if not len(q): break
                    w = self.base['in'] * gmask[G[gi]]
                    if w.sum() <= 0: w = gmask[G[gi]].astype(float)
                    self.noc[q] = r.choice(len(self.codes), len(q), p=w / w.sum()); nrel += len(q)
            log['occ_delta_relabelled'] = nrel
        if self.p.get('occ_tag'):   # Dec 9 inverse solve: remember who was where on Oct 19 (group, 10-point band, CEC) to trace them forward
            s5, cdn5 = self.score(t, ix, parts=True); s5 = s5 - self.nomination_gain(ix)
            tb5 = np.select([self.tier >= 55, self.tier >= 30, self.tier > 0], [70, 40, 20], 0); hc5 = self.catmask[('Healthcare', '2026')]
            gi5 = g_of_code[self.noc[ix]]   # group index in G (8 healthcare x tier groups, or 24 category x tier groups)
            self.occ_tag = dict(ix=ix.copy(), band=band_of(s5), g=gi5, cec=self.incan[ix] & (cdn5 >= 1), nm=~self.nominated[ix])
        self.occ_log = log; self._occ_done = True
        return log
    # ---------------- Nov 3 2026: job-offer points (occupation points are applied inside score())
    def set_pile_share(self, t, target, lo=441, hi=475):
        """Scenario tool: set the healthcare share of the pool at lo..hi (the pile below the 2026 cutoffs) to `target`, and scale
        healthcare arrivals below 476 by the same factor. No IRCC series measures this share directly in 2026; rounds that cut below
        the previous cutoff in 2025-Feb 2026 imply about 0.10-0.17 (bt3/hc_implied_share2.csv)."""
        ix = self.ids(); s, cdn = self.score(t, ix, parts=True); el = self.eligible(t, 'Healthcare', ix, cdn)
        band = (s >= lo) & (s <= hi) & ~self.nominated[ix]; cur = float(el[band].mean())
        if cur <= target: return cur, cur
        hc = np.flatnonzero(band & el); k = int(round(len(hc) - target * band.sum()))
        pick = self.rng.choice(hc, min(k, len(hc)), replace=False); self._relabel(t, 'Healthcare', ix[pick], False)
        f = target / cur; xs = X.astype(float); w = np.clip((hi + 1 - xs) / 5.0, 0, 1)
        self.tilt['Healthcare'] = np.clip(self.tilt['Healthcare'] * np.exp(np.log(f) * w), 0.2, 5.0)
        el2 = self.eligible(t, 'Healthcare', ix, cdn) & self.alive[ix]
        return cur, float(el2[band].mean())
    def _assign_offers(self, ix):
        """Job-offer points from Nov 3 2026. Mode 'random' (original): any block, tier mix OT/AT. Mode 'listed': a qualifying
        offer must be in a high-wage (listed) occupation, so abroad offers go only to blocks in listed occupations and are
        worth 50/70/100 by the occupation's level (1.3x/1.5x/2x); in-Canada blocks keep the OT increments (the factor takes the
        higher of experience+bonus and the offer, so for them an offer adds little)."""
        r = self.rng; p = self.p; ix = np.asarray(ix)
        if p.get('lmi_rule') == 'official':   # only offers in high-wage occupations earn points: 100 / 70 / 50 by the occupation's level
            li = ix[self.tier[self.noc[ix]] > 0]; m = li[r.random(len(li)) < np.where(self.incan[li], p['offer_cec'], p['offer_abroad'])]
            self.offer[m] = np.select([self.tier[self.noc[m]] >= 70, self.tier[self.noc[m]] >= 40], [100, 70], 50); return
        m = ix[self.incan[ix] & (r.random(len(ix)) < p['offer_cec'])]
        if len(m): self.offer[m] = r.choice(list(OT), len(m), p=list(OT.values()))
        ab = ix[~self.incan[ix]]
        if p.get('offer_mode_ab', 'random') == 'listed':
            tv = self.tier[self.noc[ab]]; ab = ab[tv > 0]; m = ab[r.random(len(ab)) < p['offer_abroad_listed']]
            if len(m): self.offer[m] = np.select([self.tier[self.noc[m]] >= 70, self.tier[self.noc[m]] >= 40], [100, 70], 50)
        else:
            m = ab[r.random(len(ab)) < p['offer_abroad']]
            if len(m): self.offer[m] = r.choice(list(AT), len(m), p=list(AT.values()))
    def nov3(self, t):
        self.inflow_pre = self.inflow.copy()   # arrival rates by band learned from IRCC's tables before the points existed
        ix = self.ids(); self._assign_offers(ix)
        plm = self.p.get('p_lm', 1.0)
        if plm < 1.0:   # Dec 8: share of in-Canada blocks in listed occupations whose 12 months of Canadian work are in that occupation
            m = ix[self.incan[ix] & (self.tier[self.noc[ix]] > 0)]; self.nolm[m] = self.rng.random(len(m)) > plm
        pa = self.p.get('p_lm_ab', 1.0)
        if pa < 1.0:   # candidates abroad: share whose Canadian work (library: 5% of them, hand-set) was in their listed occupation
            m = ix[~self.incan[ix] & (self.tier[self.noc[ix]] > 0)]; self.nolm[m] = self.rng.random(len(m)) > pa
