"""Save (pre-register) the site's headline forecasts in forecast_history.jsonl so score.py scores them after each round:
Healthcare 'combined' (primary: it is what the site shows) and 'pool simulation'; CEC and French 'pool simulation' (primary for those
types since Dec 9 2026: the site's headline). Usage: python3 prereg_models.py"""
import json, glob, datetime, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import size_gap_eq as SG
import combos as CB
W = os.environ.get('EE_WORK', '/home/claude/work'); L = f'{W}/ee_model/live'; SB = f'{W}/sandbox/data'
now = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M')
site = json.load(open(os.environ.get('SITE_DIR', f'{W}/site') + '/data/forecasts.json'))
H = json.load(open(f'{L}/hc_latest.json'))
out = []
# every type with a forecast: the site's headline (primary, with its range), plus the pool simulation and the statistical model beside it,
# so every model is scored side by side after the round
for tp, x in site['types'].items():
    n = x.get('next') or {}; rows = n.get('rows') or []
    if not rows: continue
    MG = {m['family']: m.get('margin') for m in (n.get('models') or [])}
    head = 'combined (site headline)' if tp == 'Healthcare' else f"{n.get('source')} (site headline)"
    out.append(dict(made_at=now, source=head, type=tp, primary=True, level=0.8, expected_date=n.get('date'),
                    by_size={str(r['size']): dict(forecast=r['cutoff'], low=r['low'], high=r['high']) for r in rows}, size_probs=H.get('size_probs') if tp == 'Healthcare' else None,
                    margin=(n.get('models') or [{}])[0].get('margin')))
    sb = {str(r['size']): r['sandbox'] for r in rows if r.get('sandbox') is not None}
    if sb and n.get('source') != 'sandbox': out.append(dict(made_at=now, source='pool simulation', type=tp, expected_date=n.get('date'), by_size=sb, margin=MG.get('Pool simulation')))
    if sb and n.get('source') == 'sandbox': out[-1]['source'] = 'pool simulation (site headline)'
    st = {str(r['size']): r['statistical'] for r in rows if r.get('statistical') is not None and r.get('statistical') != r['cutoff']}
    if st and tp not in ('CEC', 'French'): out.append(dict(made_at=now, source='size-moved last cutoff' if n.get('source') in ('last_size_adj', 'sandbox') and tp != 'PNP' else 'statistical', type=tp, expected_date=n.get('date'), by_size=st,
                                                     margin=MG.get('Size-moved last cutoff') or MG.get('Statistical model')))
    m3 = {str(r['size']): r['mean_last3'] for r in rows if r.get('mean_last3') is not None}
    if m3: out.append(dict(made_at=now, source='mean of last 3', type=tp, expected_date=n.get('date'), by_size=m3, margin=MG.get('Mean of last 3')))
    blend = {str(r['size']): r['experimental_blend'] for r in rows if r.get('experimental_blend') is not None}
    if blend:
        out.append(dict(made_at=now, source='experimental equal-weight blend (display only)', type=tp,
                        expected_date=n.get('date'), by_size=blend, baseline_only=bool(n.get('blend_baseline')),
                        display_only=True))
# PNP's size and gap equation (size_gap_eq.py), a forward-scored challenger: frozen before each round at sizes 100-3,000 (score.py takes
# the nearest size), so every PNP round adds pre-draw evidence; display_only keeps it out of the primary record
pn = (site['types'].get('PNP') or {}).get('next') or {}
if pn.get('date'):
    g = pd.read_csv(f'{W}/ee_model/data/ircc_rounds.csv', parse_dates=['date']).sort_values(['date', 'round']).query("type == 'PNP'")
    bs = {str(z): round(v, 1) for z in range(100, 3001, 25) if (v := SG.call(g, z, pn['date'])) is not None}
    if bs: out.append(dict(made_at=now, source='size and gap equation (challenger)', type='PNP', expected_date=pn['date'], by_size=bs, display_only=True))
    # pre-registered combinations (combos.py): at the published simulation's sizes when it has PNP calls, else the equation alone on its grid
    last, guard = g.iloc[-1], CB.guard_active(g.date, pn['date'])
    sim = {int(r['size']): r['sandbox'] for r in pn.get('rows') or [] if r.get('sandbox') is not None}
    def pc(z, gd):
        return CB.pnp(dict(simulation=sim.get(z), size_gap_eq=SG.call(g, z, pn['date']),
                           last_size_adj=float(last.crs + CB.SLOPE * np.log(z / max(1, last.itas)))), gd)
    for src, gd in (('pnp combination (challenger)', False), ('pnp combination with rule-change guard (challenger)', guard)):
        by = {str(z): round(v, 1) for z in (sorted(sim) or range(100, 3001, 25)) if (v := pc(z, gd)) is not None}
        if by: out.append(dict(made_at=now, source=src, type='PNP', expected_date=pn['date'], by_size=by, guard=gd, display_only=True))
hn = (site['types'].get('Healthcare') or {}).get('next') or {}
hb = {str(r['size']): round(v, 1) for r in hn.get('rows') or []
      if (v := CB.hc(dict(simulation=r.get('sandbox'), equation=r.get('main'), ensemble=r.get('statistical')))) is not None}
if hb: out.append(dict(made_at=now, source='healthcare combination (challenger)', type='Healthcare', expected_date=hn.get('date'), by_size=hb, display_only=True))
with open(f'{L}/forecast_history.jsonl', 'a') as f:
    for e in out: f.write(json.dumps(e) + '\n')
print('PREREGISTERED', [(e['type'], e['source']) for e in out])
