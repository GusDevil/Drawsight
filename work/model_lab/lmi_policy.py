"""Research-only November 2026 scoring challenger for the legacy pool."""

from contextlib import contextmanager

import numpy as np


def work_points(cdn, spouse):
    single = np.array([0, 40, 53, 64, 72, 80])
    partnered = np.array([0, 35, 46, 56, 63, 70])
    years = np.clip(cdn, 0, 5)
    return np.where(spouse, partnered[years], single[years])


def lmi_increment(cdn, spouse, occupation_points, offer_points):
    """Increment over the pre-reform work-length points."""
    work = work_points(cdn, spouse)
    return np.maximum(work + occupation_points, offer_points) - work


@contextmanager
def corrected_lmi(engine):
    """Temporarily reinterpret offer as a full offer value, not a fixed increment."""
    pool_class = engine.Pool
    old_score = pool_class.score
    old_assign = pool_class._assign_offers
    old_settle = pool_class._settle

    def score(pool, day, ix=None, parts=False):
        ix = pool.ids() if ix is None else ix
        scores, cdn = old_score(pool, day, ix, parts=True)
        if day >= engine.NOV3:
            occupation = pool.lm_pts(ix, cdn)
            increment = lmi_increment(cdn, pool.sp[ix], occupation, pool.offer[ix])
            scores = scores - pool.offer[ix] - occupation + increment
        return (scores, cdn) if parts else scores

    def assign_offers(pool, ix):
        ix = np.asarray(ix)
        rng, params = pool.rng, pool.p
        domestic = ix[pool.incan[ix] & (rng.random(len(ix)) < params["offer_cec"])]
        if len(domestic):
            pool.offer[domestic] = rng.choice(list(engine.AT), len(domestic), p=list(engine.AT.values()))
        abroad = ix[~pool.incan[ix]]
        if params.get("offer_mode_ab", "random") == "listed":
            abroad = abroad[pool.tier[pool.noc[abroad]] > 0]
            chosen = abroad[rng.random(len(abroad)) < params["offer_abroad_listed"]]
            tiers = pool.tier[pool.noc[chosen]]
            pool.offer[chosen] = np.select([tiers >= 70, tiers >= 40], [100, 70], 50)
        else:
            chosen = abroad[rng.random(len(abroad)) < params["offer_abroad"]]
            if len(chosen):
                pool.offer[chosen] = rng.choice(list(engine.AT), len(chosen), p=list(engine.AT.values()))

    def settle(pool, day, ix, target, tol=3, iters=4):
        if day < engine.NOV3 or not len(ix):
            return
        ix, target = np.asarray(ix), np.asarray(target, int)
        for _ in range(iters):
            scores, cdn = pool.score(day, ix, parts=True)
            scores = scores - pool.nomination_gain(ix)
            bad = np.abs(scores - target) > tol
            if not bad.any():
                return
            bonus = lmi_increment(cdn, pool.sp[ix], pool.lm_pts(ix, cdn), pool.offer[ix])
            for incan in (True, False):
                for french in (False, True):
                    mask = bad & (pool.incan[ix] == incan) & (pool.french[ix] == french)
                    if not mask.any():
                        continue
                    cls = ("in" if incan else "ab") + ("_fr" if french else "")
                    templates = pool.lib.sample_score(cls, np.clip(target[mask] - bonus[mask], 0, 2000), pool.rng)
                    pool._tmpl(ix[mask], cls, templates, day)

    pool_class.score, pool_class._assign_offers, pool_class._settle = score, assign_offers, settle
    pool_class.lmi_challenger = True
    try:
        yield
    finally:
        pool_class.score, pool_class._assign_offers, pool_class._settle = old_score, old_assign, old_settle
        del pool_class.lmi_challenger
