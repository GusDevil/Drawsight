"""How likely is each invitation size for the next round of a type?

IRCC picks the size, so a forecast is shown for every plausible size and this model gives each size a chance. It uses only the
type's own past rounds: recent rounds count more (half-life HALF_LIFE rounds) and a past size also makes nearby sizes plausible
(a Gaussian on log size). A small floor keeps every listed size possible. The chances sum to 1 over the sizes listed.
"""
import math

# Dec 22 2026: chosen by walk-forward log score on Jul 2025-Feb 2026 rounds (grid of half-life, bandwidth, floor) and checked on the
# 60 rounds of Mar-Dec 2026 it never saw: log score -2.46 -> -2.30, most likely size within 25% of IRCC's 50% -> 53% of the time
# (was 3.0, 0.25, 0.03). IRCC tends to repeat a type's last size; nearby sizes stay plausible.
HALF_LIFE = 1.0
BANDWIDTH = 0.4
FLOOR = 0.08
MAX_ROUNDS = 12


def size_probs(history, grid):
    """history: past round sizes, oldest first. grid: sizes to score. Returns {size: probability} or None without history."""
    past = [s for s in history if isinstance(s, (int, float)) and s > 0][-MAX_ROUNDS:]
    grid = sorted({int(z) for z in grid if z and z > 0})
    if not past or not grid:
        return None
    raw = {}
    for z in grid:
        raw[z] = sum(0.5 ** ((len(past) - 1 - i) / HALF_LIFE) * math.exp(-0.5 * (math.log(z / s) / BANDWIDTH) ** 2)
                     for i, s in enumerate(past))
    total = sum(raw.values())
    if total <= 0:
        return {z: 1 / len(grid) for z in grid}
    return {z: (1 - FLOOR) * raw[z] / total + FLOOR / len(grid) for z in grid}


def most_likely(history, grid):
    p = size_probs(history, grid)
    return max(p, key=p.get) if p else None
