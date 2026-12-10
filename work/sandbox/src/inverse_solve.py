"""Dec 9 ~01:00: inverse solve. Unknowns: change in the number of CEC candidates of each occupation group (healthcare yes/no x Nov 3 tier
0/20/40/70) in each 10-point band of 401-450 and 451-500 on Oct 19. Fixed: every IRCC total (10-point band totals; each group's total per
50-point range, from IRCC's Oct 19 table), and no cell below zero. Fit: IRCC's Nov 22 count (351-600), through the response matrix from
inverse_resp.py (where people of each group and band on Oct 19 were on Nov 22). Ridge toward the current model (no change) with weight lam.
Usage: inverse_solve.py <lam> [<lam> ...] -> data/inv_delta_lam<lam>.json"""
import sys, json, numpy as np
D = '/home/claude/work/sandbox/data/'; NB = 15; GONE = NB
PFX = sys.argv[1] if sys.argv[1].startswith('inv') else 'inv_resp'; LAMS = sys.argv[2:] if PFX != 'inv_resp' else sys.argv[1:]
Z = [np.load(D + f'{PFX}_s{s}.npz') for s in (7, 11)]
B = list(range(3, 13)); G = list(range(int(max(z['g'].max() for z in Z)) + 1)); RNG = {b: (0 if b <= 7 else 1) for b in B}
R = np.zeros((len(G), len(B), NB + 1)); X0 = np.zeros((len(G), len(B)))
for z in Z:
    sel = z['cec'] & z['nm']
    for i, g in enumerate(G):
        for j, b in enumerate(B):
            m = sel & (z['g'] == g) & (z['b0'] == b); X0[i, j] += m.sum() / len(Z)
            if m.sum(): R[i, j] += np.bincount(z['now'][m], minlength=NB + 1)
for i in range(len(G)):
    for j in range(len(B)):
        n = R[i, j].sum()
        if n > 0: R[i, j] /= n
        else:   # empty cell: borrow the same group's neighbour shifted by the band difference (rare)
            R[i, j, B[j]] = 1.0
miss = np.mean([z['actual'] - z['pred'] for z in Z], 0)   # IRCC minus model, Nov 22
use = list(range(2, 15)); A = R[:, :, use].reshape(len(G) * len(B), -1).T    # effect of +1 person in (g, b) on Nov 22 bands
nv = len(G) * len(B); idx = lambda i, j: i * len(B) + j
Aeq = []
for j in range(len(B)):
    row = np.zeros(nv); row[[idx(i, j) for i in range(len(G))]] = 1; Aeq.append(row)
for i in range(len(G)):
    for rg in (0, 1):
        row = np.zeros(nv); row[[idx(i, j) for j in range(len(B)) if RNG[B[j]] == rg]] = 1; Aeq.append(row)
Aeq = np.array(Aeq); x0 = X0.reshape(-1); w = 1.0 / (x0 + 50.0)
y = miss[use]
def solve(lam):
    """Exact equality-constrained ridge (KKT system); cells that would go below zero are pinned at zero and the system re-solved."""
    pin = np.zeros(nv, bool)
    for _ in range(50):
        C = np.vstack([Aeq] + ([np.eye(nv)[pin]] if pin.any() else [])); rhs = np.concatenate([np.zeros(len(Aeq)), -x0[pin]])
        K = np.block([[2 * (A.T @ A + lam * np.diag(w)), C.T], [C, np.zeros((len(C), len(C)))]])
        sol = np.linalg.lstsq(K, np.concatenate([2 * A.T @ y, rhs]), rcond=None)[0]; d = sol[:nv]
        bad = (d < -x0 - 0.5) & ~pin
        if not bad.any(): break
        pin |= bad
    class R_: pass
    res = R_(); res.success = not bad.any(); return d, res
L = ['401', '411', '421', '431', '441', '451', '461', '471', '481', '491']; GN = ['hc0', 'hc20', 'hc40', 'hc70', 'nh0', 'nh20', 'nh40', 'nh70'] if len(G) == 8 else [f'{c}{t}' for c in (('PH', 'HC', 'ST', 'TR', 'ED', 'TP', 'OT') if len(G) == 28 else ('HC', 'ST', 'TR', 'ED', 'TP', 'OT')) for t in (0, 20, 40, 70)]
print('baseline Nov 22 rmse (351-600):', round(float(np.sqrt(np.mean(y ** 2)))), ' miss', y.round().astype(int).tolist())
for lam in map(float, LAMS):
    d, res = solve(lam); fit = y - A @ d; dm = d.reshape(len(G), len(B))
    print(f'\nlam {lam:g}: ok={res.success} rmse after {np.sqrt(np.mean(fit ** 2)):.0f}  people relabelled {np.abs(d).sum() / 2:.0f}  max|eq| {np.abs(Aeq @ d).max():.2f}')
    print('   residual 351..600', fit.round().astype(int).tolist())
    print('   change by group x band (Oct 19, CEC):', ' '.join(f'{x:>6}' for x in L))
    for i in range(len(G)): print(f'   {GN[i]:>5} (now {X0[i].sum():6.0f})', ' '.join(f'{v:6.0f}' for v in dm[i]))
    json.dump(dict(lam=lam, bands=B, groups=GN, delta=dm.round().astype(int).tolist(), x0=X0.round().astype(int).tolist(),
                   rmse_before=float(np.sqrt(np.mean(y ** 2))), rmse_after=float(np.sqrt(np.mean(fit ** 2)))), open(D + (f'inv_delta_lam{lam:g}.json' if PFX == 'inv_resp' else f'{PFX}_delta_lam{lam:g}.json'), 'w'), indent=1)
