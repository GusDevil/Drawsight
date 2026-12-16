"""Forecast runs for each configured seed, pile assumption, and CEC scenario."""
import sys, json, subprocess, itertools
from concurrent.futures import ThreadPoolExecutor
from final_bt import FINAL
prefix, extra = sys.argv[1], json.loads(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 2
D = '/home/claude/work/sandbox/data/'
def go(job):
    s, pile, cec = job; prm = dict(FINAL, **extra, pile_share=pile)
    with open(D + f'{prefix}_s{s}_p{pile}_{cec}.json', 'w') as f, open(D + f'{prefix}_s{s}_p{pile}_{cec}.err', 'w') as e:
        try:
            result = subprocess.run(['python3', '/home/claude/work/sandbox/src/forecast.py', json.dumps(prm), str(s), cec] + ([FRM] if FRM else []), stdout=f, stderr=subprocess.PIPE, text=True, check=True)
        except subprocess.CalledProcessError as error:
            detail = error.stderr or ''
            e.write(detail)
            raise RuntimeError(f'Forecast worker seed={s} pile={pile} scenario={cec} failed: {detail[-1000:]}') from error
        e.write(result.stderr or '')
PILES = tuple(json.loads(sys.argv[4])) if len(sys.argv) > 4 else (0.13, 0.17, 0)
SEEDS = tuple(json.loads(sys.argv[5])) if len(sys.argv) > 5 else (7, 11)
FRM = sys.argv[6] if len(sys.argv) > 6 else None
jobs = list(itertools.product(SEEDS, PILES, ('cec', 'nocec')))
with ThreadPoolExecutor(n) as ex: list(ex.map(go, jobs))
