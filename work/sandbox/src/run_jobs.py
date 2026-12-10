"""Run validate_mirror jobs from a JSON list [[tag, seed, extra_prm], ...] with N in parallel."""
import sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor
jobs = json.load(open(sys.argv[1])); n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
def go(j):
    t, s, p = j
    with open(f'/home/claude/work/sandbox/data/val_{t}_s{s}.log', 'w') as f:
        subprocess.run(['python3', '/home/claude/work/sandbox/src/validate_mirror.py', t, str(s), json.dumps(p)], stdout=f, stderr=subprocess.STDOUT)
with ThreadPoolExecutor(n) as ex: list(ex.map(go, jobs))
