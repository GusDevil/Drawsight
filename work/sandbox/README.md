# Express Entry pool sandbox (agent-based, built Dec 2 2026)

A bottom-up replay of the whole Express Entry pool. Every candidate is one block with real CRS attributes (age, education,
Canadian education, four language abilities, Canadian and foreign experience, spouse factors, sibling, French, occupation
NOC 2011, in-Canada or abroad, profile date, expiry, nomination, job offer). Score is computed with the exact CRS grid
(recon/crs.py) every time it is needed, so ageing, extra experience and the Nov 3 2026 points act on each block by date.

## What drives it (all from IRCC data unless noted)
- Start: IRCC pool snapshot of Apr 13 2025 (15 bands). Each later snapshot is used only when IRCC published it (with the
  round that carries it). Reconciliation adds/removes blocks band by band and learns per-band inflow (learn_inflow).
- Attribute templates: src/library.py (priors from IRCC invitee open data, data/ODP-EE_*.pkl), exact CRS per template.
- Occupations: IRCC invitee mix by program (CEC for in-Canada, FSW for abroad, 2025+26), healthcare mix inside the category
  from hc_noc/Healthcare_invitees_by_NOC_IRCC_data_2024_2026.csv. Category lists by date in src/tables.py (2025 lists, then
  Feb 18 2026 lists with 12 months experience; physicians, senior managers, researchers need Canadian experience).
- Nov 3 2026: occupation points +20/+40/+70 (186 listed NOCs, hw/hw_list.py, tier by NOC) for in-Canada blocks with >=12 months;
  job offers (offer_cec 0.049, offer_abroad 0.019 of the pool; increments OT/AT in engine.py).
- Rounds: every IRCC round replayed with its real size. Before each round the sandbox PREDICTS the cutoff from its own state,
  then learns the real cutoff (relabels blocks at the same score: stream, French, occupation) and invites the top N
  (CRS, then profile date). Exits: expiry (recreate 0.6), withdrawals 10%/yr, retests 15%/yr, PNP nominations at a learned rate.
- Replay summaries include exact and within-one cutoff counts by category. Because these replays use each actual draw size,
  they are retrospective diagnostics, not pre-draw forecasts; the sandbox settings and inputs also include later-tuned data.
- For past-size scenarios, run `python -m work.model_lab.sandbox_blind_walk_forward --seeds 3 7 11 --output-dir /path/to/new-results`
  from the repository root. It compares previous-size, median-three and mean-three assumptions on the same simulated states.
  The separate known-size diagnostic uses the actual target size. Category and date are supplied, settings and priors use
  later data, release timing and policy assumptions remain unverified, and seeds are not independent historical draws.
  The replay uses the captured round history and excludes Military; it is not a validated production forecast.

The production machine's initial seeds and precision targets are in `work/pipeline/simulation_settings.json`.
It runs the fixed seeds 7, 11, 12, 13 and 14, and checks each published simulation cutoff against a
1-point sampled MCSE target and each healthcare-at-491 probability against a 1-percentage-point target.
If the fixed batch misses a target, the previous standing forecasts remain in place. Category-size comparisons
are checked only when every required A/B pile and seed is available, matching the exporter; unavailable
comparisons are listed in the precision report and are not published. The simulation has a 50-minute
compute budget, not a guarantee of an hour for the entire machine; incomplete runs keep the prior standing forecasts, record their input identity and
resume on a later machine run. Precision reports bind the exact standing simulation output hashes.
A changed input, model, configuration, schedule date or target invalidates partial work.
Zero-in-every-seed probabilities remain explicitly unresolved. Reaching an MCSE target
measures random-seed noise only; it does not establish accuracy, model validity, or represent uncertainty
from missing data and policy assumptions. Repeated MCSE checks are not a guaranteed sequential confidence
procedure. Category replays (setup A, setup B, then challengers) run one per core, then compare the same completed seed
set; a failed replay blocks method tests and publication. On interruption or timeout their worker
process groups are stopped, and a pending validation marker forces the complete replay and comparison
to be retried before publication. They continue to exclude infeasible
realized-size rounds, which can bias their retrospective subset.

## Dec 2 2026 changes (evidence in data/)
1. Post-Nov-3 placement fix: blocks added to fill a band, and relabelled blocks, are given a template that lands on the
   target score after the new points (_settle). Ordinary inflow is the same stream as before Nov 3 and now also gets the points.
2. Healthcare cutoff lessons act within kw=10 points above a cutoff (was 40). IRCC's own before/after snapshots measure how
   many healthcare invitees came from each band (recon/hc_invitee_bands.json). kw=40 put far too many healthcare candidates
   at 501-520 in 2026 (Jun 25: 1,267 vs IRCC 503; Sep 4: 951 vs 557). kw=10: 639 and 601. Fit-window band error favoured
   kw=40 (110 vs 145 per band), test window strongly favoured kw=10 (75 vs 300); chosen on all windows: disclosed, so the
   2026 band test error of kw=10 is not a clean out-of-sample number. Cutoff skill is the same.
3. Band-shape learning from those depletions (eta_band) was tested and rejected (made 2026 bands worse).
4. Scenario tool set_pile_share: healthcare share of the pool at 441-475 before Nov 3 (no IRCC series measures it in 2026).
5. After the independent review (Dec 2, /tmp/review_sb): forecast physicians rounds clear every eligible physician (all 2026
   physicians rounds did; was fixed at 250), learn_post=False
   (one post-reform snapshot cannot separate a one-off surge from lasting inflow), +1 point cutoff correction in the
   forecast (walk-forward healthcare bias -2.2/-2.6; half-shrunk correction without the burn-in round improves MAE
   3.43->2.96 and 3.29->3.11; bias is -0.6/-1.0 for rounds >=3,000 and -5 for <=2,500).

## Dec 3 2026 changes (checks against IRCC data that the sandbox was not fitted to before)
6. 2026 healthcare list fixed: 32104 animal health technologists (3213) and 32123 cardiology technologists (3217) are on it
   (37 occupations, same as 2025); an earlier summary had dropped them.
7. French ability by stream (fr_ratio=8: French 8x as common abroad). IRCC open data, invitees by score x program, Jan-Jun 2026:
   table mismatch 30% -> 12% (401-450: IRCC 2,330 CEC / 17,115 FSW; sandbox was 6,673 / 9,125, now 2,424 / 13,361).
   French cutoff fit MAE 10.0 -> 9.4-9.6. Raises the healthcare cutoff somewhat (fewer in-Canada healthcare leave via French rounds).
8. Job offers: _assign_offers ('random' default; 'listed' mode = offers only in high-wage occupations, 50/70/100) and an optional
   post-Nov-3 inflow surge: tested against the Nov 22 snapshot (src/nov22_fit.py, 45 variants): none closes the gap. Not adopted.
9. Stream-mix tools tested, not adopted (mixed evidence): sin_lo/sin_mid, hc_stream_ratio, hc_in_target, hc_fr_mult, kw_fr. Nov 22 snapshot residual (+1,600 at 501-600, -300..-1,100 per band at 431-500).
10. Sensitivity noc_by_score (occupation mix inside healthcare by typical score): ~30 places; not adopted.

## Dec 3 2026, afternoon
11. gamma_listed=0.3: in-Canada high-wage share thins below 510 (CEC invitee mix is from 500+ scorers; IRCC's largest pool
    occupations include food service supervisors and cooks). Nov 22 one-step miss sum 6,156 -> ~5,000. Tested on the next snapshot.
12. Tier misses fixed: 2148 -> +40, 0651 -> +20, 5121 -> +20 x half.
13. IRCC open data window corrected: the 2026 file runs Jan-Sep 2026 and counts ~65% of ITAs (2025: 74,495 of 113,998), so
    shares, not counts, are compared. CEC share of invitees by score, Jan-Sep 2026 (IRCC / sandbox): 351-400 9% / 18%;
    401-450 12% / 17%; 451-500 48% / 55%; 501-600 96% / 98% (before the Dec 3 fixes: 22% / 42% / 72% / 99%).
14. WITHDRAWN: "healthcare invitees 70% in Canada vs IRCC 53%" compared healthcare-round invitees with all-round healthcare-NOC
    invitees. Like-for-like (all rounds, healthcare primary occupation) the sandbox has 54%.
15. Exact mirror: per-block exactness offset `adj` + Pool._exact (rounds) + exact band loop (snapshots). verify_exact.py:
    45/45 snapshots identical band by band, 114/114 rounds identical in size and cutoff. Predictions are still made before
    each round's / snapshot's data is used, so the skill numbers below are honest.
16. Both models side by side: src/combine.py (main model hc_latest.json + sandbox summary): combined (equal weight), worst
    (sandbox own pile + 2-point correction), best (thinnest pile, no correction).
17. src/gainers.py: who gained on Nov 3 and where they sit (doc tab "Nov 3 gainers").

## Dec 3 2026, evening: error audit (doc tab "Error audit (Dec 3)", generated by src/make_audit_md.py -> data/audit_tab.md)
18. Noise floor: same Oct 28 state, 6 fresh random draws -> ~40 per band (src/nov22_combos.py). Nov 22 miss 554 per band (14x).
19. Normal one-step error of the 431-500 total, 37 snapshots Jun 2025-Oct 2026 (after burn-in): SD 703, mean ~0, max 1,679;
    mean band error 1.2% (excl. 601+). Nov 22: +3,689 = 5.2 SD -> a real post-reform change, not noise.
20. Mechanism search: 17 fingerprints (nov22_fingerprints.py, nov22_surge.py, nov22_relabel.py), all 833 combinations of 1-3,
    NNLS + leave-one-band-out CV (nov22_combos2.py -> data/nov22_combos2.json). Best single: ~3,250 extra usual-mix profiles at
    431-500 (CV 374 vs 554). Best 3: CV 189; 12 best 189-267 with different mechanisms -> not identifiable from one snapshot.
    Offers / tier misses alone push to 501-600 and cannot make the pattern.
21. Engine options (default off, verify_exact still 45/45 + 114/114): recon_listed=[lo,hi] (post-reform reconcile entrants in
    that range are in-Canada, listed occupations), surge_listed=[rate/day at Nov 3, lo, hi, half-life] + surge_kind
    ('listed'|'generic') + surge_from (day). Runs: fc10a (H1a one-off listed), fc10b (H1b listed continuing 240/d, hl 30),
    fc10c (H2 generic continuing 210/d, hl 30); fc_run10.sh / fc_run11.sh; compare_hyp.py -> data/compare_hypotheses.json.
    Result: one-off explanations +0.00..+0.01; continuing generic surge 0.00/-0.04/-0.07/-0.04 (Dec 10/24, Jan 7/21).
22. Pre-registered test: data/PREREG_hypotheses_2026-12-03.json (prereg_hyp.py). IRCC 431-500 total vs H0 88,952 (Dec 6):
    excess < +703 one-off; > +1,405 continuing; between undecided. Score it with the next IRCC pool count.
23. Not fixed (measured): template library ages/education hand-set (invitees: too few master's, too few 40+, age-18 pile-up
    from clipping). Education is static; age drift effect estimated (not run) at a few dozen healthcare competitors.

## Dec 3 2026, night: mirror loop (doc tab "Mirror loop (Dec 3)", generated by src/make_mirror_md.py -> data/mirror_tab.md)
24. Hidden-attribute calibration: src/calib_lib.py fits template weights (data/library_w1.npz + .json) so invitees match IRCC open data
    2025-Sep 2026 by program (CEC: age group x Canadian education; FSW: age group x foreign education). Hard rules: age >= 19; Canadian
    credential <= highest education (removes 9.7% of in-Canada templates). Engine: Library(w=prm['lib_w']) weighted sampling inside
    each score (scores unchanged).
25. Nominations: src/fit_nom.py fits selection weight exp(beta*(s-450)/100) x in-Canada boost to IRCC PNP invitees (base score, age,
    Canadian education): beta -1.0, boost 5.0, learning from PNP cutoffs off (learn_nom 0; it dragged nominees to <=300). Engine:
    nom_beta0 param.
26. src/validate_mirror.py = one replay, all checks (cutoff errors, one-step pool error, Nov 22, invitee attributes, healthcare
    invitees by band vs recon/hc_invitee_bands.json); src/run_jobs.py runs lists; src/compare_val.py -> data/mirror_scoreboard.json
    (composite = mean of each check / published value). Adopted: w1nom_eb3 = lib_w + nominations + eta_band 0.3 (composite 0.77).
27. Forecast with the adopted mirror: data/fc12_* (src/run_fc.py). Sensitivity: healthcare at 481-500 raised to IRCC's band evidence.
28. Side quest: src/oinp_rank.py (Ontario Workforce Priority EOI grid on in-Canada blocks; cut-offs of Dec 1 2026), src/oinp_facts.py
    (IRCC: Ontario PNP invitees' base CRS). Hypothetical: OWPS does not require an EE profile; TEER 4-5 cannot be in EE.
ADOPTED CONFIG = FINAL + {"lib_w": "/home/claude/work/sandbox/data/library_w1.npz", "nom_beta0": -1.0, "nom_in_boost": 5.0,
    "learn_nom": 0.0, "eta_band": 0.3}

## Dec 8 2026: anchored to IRCC's Dec 6 count; French-round correction
29. run.py replays every published round (end=None); forecast.py starts after the last IRCC round (t_last). verify 46/46, 115/115.
30. src/score_prereg_dec6.py -> data/SCORE_prereg_dec6.json (pre-registered v3 and Dec 4 v4 vs IRCC Dec 6; hypothesis test: one-off).
31. src/french_bias.py -> data/french_bias.json: per 1,000 French ITAs the sandbox misses 401-420 by about -45 and 431-490 by +140.
    Engine eta_frband: at each snapshot after French rounds, move the French share by score toward the measured residual (walk-forward).
32. src/recon_hc_share.py, recon_hc_jump.py, trace_hc.py: checks of who the Dec 6 reconcile adds (9% healthcare at 501-600) and the
    physicians-round skip bug (found and fixed). Forecasts fc15 (adopted) and fc16 (+ eta_frband 0.3); combine_v9.py.

33. Dec 8 7 am: src/week_sandbox.py (cutoff by size for CEC/French/Healthcare from the Dec 6-reconciled state, alone and after CEC 3,000;
    eligible counts) -> data/week_<version>_s<seed>.json; src/week_reconcile.py -> data/week_reconcile_dec8.json (incl. the chance at 491
    under 2026 healthcare sizes 3,500/4,000). Live tracker: "Week of Dec 7-11: every approach" table.

34. Dec 8 8 am: src/flows_rescore.py -> data/flows_adopted_s7/11.json (every block tracked Oct 25 -> Dec 7: invited, left, newcomers,
    score changes, Nov 3 rescore by band, gainers by band, healthcare by band; pre-rescore scores taken the day before Nov 3 because
    score() adds the new points from Nov 3 on). src/make_flows_md.py prints the tables.
35. Engine: learn_inflow_post (post-reform flow learning rate, used only with learn_post true). Out-of-sample test (learn to Nov 22,
    predict Dec 6): src/mirror_post_score.py -> data/mirror_post_score.json. Mirror A = adopted + eta_frband 0.3 (1.20% band miss);
    mirror B = A + learn_post true, learn_inflow_post 0.5 (0.98%, total +929 too many). Dec 3 adopted version retired (1.48%).
36. src/week_proj.py -> data/wp_<frb3|frb3lp50>_s*.json: this week's cutoffs and the Dec 20 count (no rounds / CEC 3,000 + French 5,000).
    data/PREREG_dec20_pool_2026-12-08.json. Forecasts fc16 (A) and fc17 (B); combine_v10.py -> combined_view_v10 (= combined_view.json).
STANDING CONFIGS (from Dec 8): A = adopted + {"eta_frband": 0.3}; B = A + {"learn_post": true, "learn_inflow_post": 0.5}. Run both.

## Historical replay diagnostics (Jul 2025 - Nov 26 2026; mixed-vintage, not strictly time-safe)
CEC 27 rounds MAE 1.4 / 1.3; Healthcare 8 rounds MAE 3.4 / 2.9 (bias -2.6 / -2.4); French 19 rounds MAE 8.2 / 8.0;
French Nov 25 401-402 (actual 401); STEM Nov 26 547-548 (actual 547); small categories and PNP not usable.

Each round is predicted before its own outcome is assimilated, but the replay's fixed occupation mix includes
2025-2026 invitee data for predictions beginning in 2025. The standard `final_bt.py` configuration also omits
the fitted `lib_w` age/education weights. These scores are retrospective diagnostics, not a clean out-of-sample
evaluation or evidence for the fitted hidden-attribute calibration.
Snapshot one-step band error 0.7-2.5% before Nov 3; Nov 22 (first after Nov 3): within 3% in 7 of 15 bands, 481-490 -10%.

## Forecast, both models (data/sandbox_forecast_summary_v6.json, data/combined_view.json; runs data/fc9_*.json)
P(invited | healthcare round): Dec 10 main 0.505 / sandbox 0.47 / combined 0.49 (worst 0.21, best 0.59); Dec 24 0.43/0.41/0.42;
Jan 7 0.38/0.33/0.35; Jan 21 0.32/0.21/0.26; next healthcare round whenever 0.35/0.32/0.33 (worst 0.19, best 0.40).
Dec 10 at 3,500: main 487, sandbox 488.

## Pre-registered next IRCC snapshot
data/PREREG_next_snapshot_2026-12-03.json (06:03 UTC) and data/PREREG_next_snapshot_v3_2026-12-03.json (18:42 UTC, final).

## Run
python3 src/final_bt.py 7            # backtest of the final configuration
python3 src/forecast.py '<json prm>' 7 cec|nocec   # play forward (prm = FINAL in src/final_bt.py, optional pile_share)
python3 src/prereg_snapshot.py 7    # sandbox's picture of the pool now + next-snapshot prediction
python3 src/summarize_fc.py 'data/fc7_*_m0_*.json' 'fc7_s(?P<seed>\\d+)_p(?P<pile>[\\d.]+)_m0_(?P<cec>\\w+)\\.json'
data/library.npz is regenerated by python3 src/library.py (not stored).
data/library_w1.npz (adopted mirror weights) is not stored either: after library.py run
  python3 src/calib_lib.py --rebuild data/library_w1.npz data/library_w1.npz   (reads the fitted factors in data/library_w1.json; identical weights)
37. Dec 8 9 am: src/hc_gain_dist.py -> data/hcgain_<A|B>_s<7|11>.json: size of Nov 3 point gains among healthcare-eligible blocks
    (nominees excluded) at the rescore and in the Dec 7 pool; all / 492+ / 471-491. Gainers ~10.5-10.8% at Nov 3, ~11.8-12.2% now;
    of gainers: +40 ~47%, +70 ~21-23%, +20 ~13.5-14%, +50 ~5-7%, +10 ~5%, +30 ~3.5%, +60/80/90/100/120 ~2.5% together.
    492+ now: ~66% hold Nov 3 points. Occupation-point shares are rule-based; job-offer shares (~1/4 of gainers) rest on assumed rates.
38. Dec 8 9:30 am: src/hc_gain_bands.py -> data/hcgband_<A|B>_s<7|11>.json: pre-gain band (score minus offer and occupation points) and
    post band of healthcare blocks with gain exactly +20/+40/+70, at Nov 3 and now. +40: >99% occupation points, all in Canada, median
    pre 460, 59-63% at 441-480 before; 53-55% crossed 491. +70: ~2/3 in Canada (median pre ~467), ~1/3 abroad job offers (median
    pre 393; src/hc_gain70_split.py check, which skips the Oct 25 reconcile, so its totals differ slightly); 62-63% crossed 491.
39. Dec 8 9:45 am: src/hc_dec6.py -> data/hcdec6_<A|B>_s<7|11>.json: healthcare-eligible (non-nominee) blocks by band after the Dec 6
    reconcile: total 37,100-37,900 (~16% of IRCC's 235,802); above 491: 3,964-4,149; at 491: 99-112.
    Healthcare share 17-22% of each band below 491, 8.7-9.2% at 491-500, 6.6-6.9% at 501-600. Healthcare walk-forward (A = B on
    healthcare): MAE 3.0, bias -2.2/-2.5 (8 rounds), -1.2/-1.4 for rounds >= 3,000; main hc_model strict walk-forward recomputed:
    MAE 2.51, bias +0.6 (5 rounds); mean of both MAE ~2.2. Both low on Sep 4 (-7 / -2.9). All backtest rounds pre-Nov 3.

40. Dec 8 10-11 am: IRCC customized pool table (Oct 19 2026, program x NOC x 50-point CRS; data_ircc/rts43447/). src/sandbox_oct19.py
    (sandbox in the table's layout), engine.occ_recon + prm occ_recon=data/occ_targets_oct19.json (run.py applies it on the table's
    date; P._t_last = replay's last day, used by the hc_* scripts), prm sin_file 'recon' | 'start', prm p_lm (engine field nolm),
    P.lm_pts(). src/fit_post.py (fast post-reform refit from a copy of the pre-Nov 3 state), src/hc_share_nov2.py, src/combine_v11.py.
    Validation tags d8occ_*, d8occS_* (rejected), d8occR_* (adopted). Forecasts fc18 (A_R) and fc19 (B_R).
STANDING CONFIGS (from Dec 8 11:00): A_R = data/config_AR.json, B_R = data/config_BR.json. Run both; combine_v11.py.

41. Dec 9 night: audit + fine-tune + combined scenarios (see ee_model/README Dec 9 00:00 entry). run_fc.py: 4th arg pile list, 5th arg seed
    list. engine.occ_recon 'hc_shift'. src/combine_scen.py, combine_final.py, combine_final_surge.py, fit_equation.py.
42. Dec 9 00:15-00:55: within-range placement (owner: IRCC's Oct 19 table is 50-point ranges; whether a +40 gainer sat at 441 or 450 decides
    481-490). engine.occ_recon gains 'listed_tilt' (float or [t351,t401,t451]: swap occupations between listed CEC blocks in one half of a
    50-point range and non-listed in the other) and 'listed_moves' ([[src_lo,src_hi,dst_lo,dst_hi,frac]], same swap between named
    10-point spans). Scores never change, so IRCC's 10-point pool counts and 50-point occupation totals still hold. Fit with fit_post.py
    (tags d9lt*, d9lt3*, d9mv*). Whole-range tilts: Nov 22 better only at 0.3 in 401-450 and Dec 6 worse; all three ranges together worse.
    Best: listed_moves [[401,430,441,450,0.15]]: Nov 22 RMSE 457->389, Dec 6 257->232 (seeds 7, 11); held-out seed 3: Nov 22 509->394,
    Dec 6 221->260 (mixed). 481-490 gap +1,050 -> about +670; 441-450 caps it (more moves empty that band). Healthcare above 491 on Dec 6
    unchanged within seed noise. Forecast fc29 (B_F3, piles 0.17/own, seeds 7, 11) vs fc28: this week 489.6->490.1 at 3,500, P491
    0.436->0.405; later weeks within 0.3. combine_final_v12.py -> data/scenarios_final_dec9_v12.json: this week 488.4 (486.6-492.4),
    P491 0.454 (0.214-0.528); Dec 21 week 490.7 / 0.343; Jan 4 week 492.9 / 0.245; Jan 18 week 495.1 / 0.175.
43. Dec 9 00:40-01:00: inverse solve (owner: work back from the post-gain counts to the 10-point split inside IRCC's 50-point ranges).
    Nov 3 gains are multiples of 10 (20/40/70, offers 50/70/100), so a 10-point band maps to an exact band. src/inverse_resp.py (engine
    'occ_tag': trace every Oct 19 block to IRCC's Nov 22 count; data/inv_resp_s<seed>.npz, not stored) and src/inverse_solve.py (exact
    equality-constrained ridge, KKT; fixed: every 10-point band total and every group's total per 50-point range; no negative cells;
    fit Nov 22 351-600) -> data/inv_delta_lam<lam>.json. Engine 'occ_delta' applies it on Oct 19 (relabel within band). lam 300:
    ~3,000 relabelled; Nov 22 RMSE 457->253 (seeds 7, 11), held-out seed 3 509->231; Dec 6 257->237 / seed 3 221->243 (MAPE 0.99->0.93
    / 0.91->0.91); 481-490 gap +1,050 -> +200; healthcare above 491 3,744 -> 3,770 (noise). lam 3000 weaker (307 / 264).
    Engine 'new_occ_pool' (owner: newcomers after Oct 19 get an occupation group from the pool's own mix at their 10-point band and
    program): REJECTED by data (Nov 22 457->478, seed 3 509->528, Dec 6 257->279) but large: healthcare above 491 3,744 -> 2,576 (-31%),
    toward a lower cutoff. Kept as a what-if only; newcomer occupation mix is the biggest unknown band counts cannot pin down.
STANDING CONFIGS (from Dec 9 01:00): A_F4 = data/config_AF4.json, B_F4 = data/config_BF4.json (A_F / BF_surge20 + occ_delta lam 300).
Forecasts fc31 (A_F4), fc30 (B_F4). Older: A_F, B_F2 (BF_surge20), B_F3 (moves A15) kept.
Combined: src/combine_final_v13.py -> data/scenarios_final_dec9_v13.json (= scenarios_final_current.json): this week 488.2 at 3,500
(486.6-492.4), P491 0.458 (0.214-0.528); Dec 21 week 490.7 / 0.343; Jan 4 week 492.9 / 0.256; Jan 18 week 494.9 / 0.175. By size this
week 4,000 484.4, 3,000 494.5, 2,500 499.0. Within 0.2 of 00:45; cutoff equation not refitted (no change to explain).
44. Dec 9 01:10-01:35 working back from Oct 19 (owner). src/oct19_backcheck.py (replay WITHOUT the Oct 19 reset; healthcare totals Sep 8
    and Oct 19, group mix per 50-point range x program, past round errors) -> data/backcheck_<tag>_s<seed>.json. Model's own process:
    healthcare Sep 8 31,949-32,500 (IRCC 31,400 +/-2,100), Oct 19 33,366-34,016 (IRCC ~33,100), growth +1,417-1,516 (IRCC +1,700);
    healthcare 401-550 20,368 vs 21,005; CEC healthcare share 10-17% high at 401-500, FSW share low (0.21 vs 0.36 at 451-500).
    Engine 'new_grp_fix' (+ 'new_grp_fix_start'): new profiles reweighted by F = IRCC share / model share (src/make_grp_fix.py ->
    data/new_grp_fix_oct19.json). After the reset only (config_BF5): Nov 22 253->244 / seed 3 231->260, Dec 6 237->237 / 243->222,
    healthcare above 491 3,770->3,572. From the start (config_BF5start): Sep 8 healthcare 37,311-37,402 (+5,900, ~3 se off IRCC),
    healthcare-round walk-forward MAE 3.00->3.31 (bias -2.38->-1.81), CEC 1.35->1.41. REJECTED (pool stock ratios are not inflow
    ratios). new_occ_pool also implies healthcare +400-600 from Oct 19 to Dec 6 (base +2,600-2,800; IRCC +1,700 in the 6 weeks before
    with a CEC round): second reason to reject it.
    Engine 'surge_step' [day, factor] (IRCC updated its job-offer page Nov 18): wave x3 from the first step after Nov 18 (in practice
    after Nov 22; Nov 3-22 is one step): Dec 6 RMSE 237->165, 501-600 miss +628->+150, healthcare above 491 3,770->3,746. Fitted on
    Dec 6 only; pre-registered test = IRCC's next pool snapshot. Config data/config_BF4step3.json; forecast fc32 vs fc30 (B_F4):
    this week 489.6->489.2, Dec 21 week 492.7->492.8, Jan 4 week 495.4->496.1 (P491 0.128->0.09), Jan 18 week 497.8->498.4. Scenario only.
45. Dec 9 01:30-01:55 the owner's rule (explore every data-backed explanation of an error, adopt only what improves held-out data, then use
    the closest match). Sandbox healthcare-round bias -2.4 (pre-reform walk-forward, 8 rounds x 2 seeds):
    (a) IRCC experience rule (verified: from Feb 18 2026, 12 months in the occupation, in Canada or abroad, past 3 years; before, 6 months):
        engine 'cat_foreign_q' added; no effect, because the sandbox already counts EVERY healthcare-NOC holder as eligible (no in-Canada
        holder is short of 12 Canadian months; in-Canada <1 year people sit in the abroad class, which has no experience test). The
        sandbox's eligibility is as generous as possible, so eligibility cannot explain a shortage of eligible people at the top.
    (b) Healthcare shifted down in score in the model's new profiles (Oct 19: 451-500 -12%, 501-550 -21%, 401-450 +7%): program-blind
        per-range factor (src/make_hc_range_fix.py, data/hc_range_fix_oct19.json, config_BF6*). From start: 451-500 healthcare 9,034 ->
        9,436, Sep 8 total 30,571-31,229 (closer to IRCC), but round bias -2.38 -> -2.50, MAE 3.00 -> 3.00, CEC 1.35 -> 1.43. After the
        reset: Nov 22 253->231 / seed 3 231->286, Dec 6 237->248 / 243->229, healthcare above 491 3,770->3,888. Not adopted (no held-out gain).
    (c) Stock-ratio group fix (item 44): worse. (d) Error vs gap since last round: no relation. (e) Error vs round size: smaller for big
        rounds (1,000: -5; 2,500: -3.8; 3,500: -2.3; 4,000: -0.5; slope +1.5 per 1,000, t about 1.4, n = 8): not significant.
    Endpoint: no data-backed explanation improves held-out rounds; keep the backtest-chosen half correction (+1), full (+2) in the worst
    case, none in the best. Note: the Oct 19 reset removes the stock shortage at 451-550 that existed before, so the post-reset bias may be
    smaller; this cannot be checked until a healthcare round.
    501-600 wave: closest match to Dec 6 = x3 after Nov 18 (fact: IRCC job-offer page update) -> B config now config_BF5w.json
    (= config_BF4step3), forecast fc32. Combined: src/combine_final_v14.py -> scenarios_final_dec9_v14.json (= _current): this week 488.1
    (486.6-492.4), P491 0.458 (0.214-0.528); Dec 21 week 490.7 / 0.343; Jan 4 week 493.0 / 0.246; Jan 18 week 495.1 / 0.165.
46. Dec 9 01:35-02:10 whole pool (owner: every recalculation covers all NOCs and categories). data_ircc/rts43447/make_targets_cat.py ->
    data/occ_targets_oct19_cat.json: Oct 19 groups = 2026 category (HC/STEM/TRADES/EDU/TRANSPORT/OTHER; NOC 2021 lists from IRCC's Feb 18
    2026 announcement via immigration.ca, same source as tables.py) x tier (24 groups). engine.occ_recon uses T['groups'] when present;
    occ_tag/occ_delta use the same groups. fit_post.py now records every non-PNP round from Oct 20 on (pred before the round, actual).
    Category reset alone (config_BFcat, no solve) vs 8-group: Nov 22 457->397 (seed 3 509->476), Dec 6 257->258 (221->228), Transport
    Oct 28 miss -37/-39/-32 -> +1/0/-2 (held out), STEM Nov 26 within 1, French Nov 25 -12..-17 -> -14..-19, healthcare above 491 noise.
    Category solve: inverse_resp.py <seed> <prm> inv_cat; inverse_solve.py inv_cat 300 -> data/inv_cat_delta_lam300.json (Nov 22 fit
    387->200, ~2,750 relabelled). config_BF7 (= BF5w with category reset + category solve) vs BF5w: Nov 22 253->201 (seed 3 231->281),
    Dec 6 165->146 (143->125; MAPE 0.90->0.84, 0.76->0.65), Transport -31 -> -6..-8, French Nov 25 -16..-18 (open), STEM 0.
    ADOPTED: A_F7 = config_AF7.json (fc34), B_F7 = config_BF7.json (fc33); combine_final_v15.py -> scenarios_final_dec9_v15.json.
    Result (= scenarios_final_current.json): this week 488.4 at 3,500 (486.6-492.4), P491 0.443 (0.214-0.528); Dec 21 week 490.8 / 0.333;
    Jan 4 week 493.2 / 0.234; Jan 18 week 495.4 / 0.164; by size this week 4,000 484.5, 3,000 495.4, 2,500 499.4.
47. Dec 9 01:55-02:15 round schedule (found while auditing for the owner's whole-model question). forecast.py had a 5,000 French round the
    day before every possible healthcare round, every fortnight. IRCC history: French in the week before a healthcare round 1 of 13 since
    2024 (0 of 10 since 2025); 2026 French rounds every 24.3 days (sizes ~5,000, last Nov 25); physicians round in the week before all 3
    healthcare rounds of 2026 (391, 271, 229). forecast.py FR_MODE 'hist' (French Dec 19, Jan 12, Feb 5; physicians kept); run_fc.py
    6th arg. fc35 (B_F7) / fc36 (A_F7) hist; corners fc37 (worst: B_F7 + hc_shift +300 + full learning, own pile, +2) / fc38 (best: A_F7 +
    hc_shift -300, pile 0.17, +0), both hist. Effect: the French round itself removed only ~50 healthcare above 491 (Dec 10 3,403 ->
    3,446 without it); most of the ~330 drop Dec 7 -> Dec 10 is the physicians round + ageing. Sandbox this week +0.3..+0.9.
    CEC-first chance this week 0.25 (no CEC round on Tuesday), applied to sandbox and main model (main p491 adjusted by size mix).
    src/combine_final_v16.py (hist 0.92 / fortnight 0.08) -> scenarios_final_dec9_v16.json (= _current): this week 488.8 at 3,500
    (487.0-493.5), P491 0.422 (0.214-0.483); Dec 21 week 490.8 / 0.329; Jan 4 week 493.5 / 0.234; Jan 18 week 495.4 / 0.164.
    By size this week: 4,000 484.9, 3,000 496.1, 2,500 499.7.
48. Dec 9 02:15-02:50 physicians (owner asked for a physicians-then-healthcare prediction). IRCC 2026 physicians rounds: Feb 19 391 at 169,
    Jun 24 271 at 223, Sep 3 229 at 198, each the day before a healthcare round; every eligible physician invited; 2.2-3.2 newly eligible
    a day. Sandbox had ~600 eligible physicians on Dec 7 (median score 527, ~430 above 491) and predicted past physicians-round cutoffs
    411-471 (+252). Physicians get +70 on Nov 3 (hw_list: 31100/31101/31102 tier 70). IRCC Oct 19: 230 physicians in CEC (mostly 401-500),
    3,568 FSW, ~28 above 501. Fixes: make_targets_cat2.py -> occ_targets_oct19_cat2.json (PHYS own group, 28 groups; reset gives 226 CEC
    physicians, right ranges); engine 'phys_new_factor' (keep share of new physicians; rest relabelled; 'phys_relabel' hc / hc_tier /
    nonhc_tier) + 'phys_new_factor_start'; inv_phys solve (lam 300). Factor 0.25 (IRCC rate): sandbox physicians round this week 257-313
    (IRCC-implied ~265, 215-315). Past physicians rounds (factor from start): +252 -> +136; healthcare bias -2.38 -> -2.19 (not explained).
    Pool fit vs B_F7: Nov 22 201 -> 228-239, Dec 6 146 -> 171-176 (worse; not isolated: group change + re-solve + factor). Adopted on the
    direct IRCC physicians evidence. Configs A_F9 / B_F9 (fc40 / fc39); corners worst9 (factor 0.15, relabel within healthcare tier 70,
    hc_shift +300, full learning, own pile, +2; fc41) and best9 (factor 0.37, relabel outside healthcare, hc_shift -300, pile 0.17; fc42).
    forecast.py records physicians invited (phys_k). combine_final_v17.py -> scenarios_final_dec9_v17.json (= _current): this week 489.4
    at 3,500 (487.0-496.5), P491 0.406 (0.063-0.483); sandbox A/B 491.6/492.1, P 0.34; main 487, 0.47. Dec 21 week 491.6 / 0.309;
    Jan 4 week 494.1 / 0.215; Jan 18 week 496.2 / 0.143. By size this week 4,000 485.4, 3,000 497.4, 2,500 500.1.
49. Dec 9 11:46 ROUND #458: CEC, Dec 9, 6,000 at 550 (tie-break Nov 30 2026 07:58:29 UTC). Scored: sandbox scan (cec_size_scan.py, 10:20
    call) 551 (+1); main flow-anchored, extended to 6,000 with method unchanged (/tmp/cec_ext.py -> /home/claude/nov22/flows/
    cec_from_flows_ext6000.json) 552 (540-556) (+2); main headline only at 3,000 (562). Timing call 0.18-0.30 for the rest of the week.
    ircc_rounds.csv: #458 appended (backup ircc_rounds_before458.csv; distribution = Dec 6). forecast.py: this week physicians Thu Dec 10,
    healthcare Fri Dec 11 (key '2026-12-11'). Reruns fc43 (B_F9), fc44 (A_F9), fc45 (worst9), fc46 (best9), all 'hist'. Physicians
    invited Dec 10: 236-263. combine_final_v18.py (main this week = its CEC-first branch, p491 0.495) -> scenarios_final_dec9_v18.json
    (= _current): Fri Dec 11 at 3,500 488.3 (485.5-493.0), P491 0.466 (0.214-0.589); by size 2,500 498.2, 3,000 494.5, 4,000 484.6.
    Dec 21 week 490.5 / 0.348; Jan 4 week 493.3 / 0.24; Jan 18 week 495.1 / 0.164.
    Weekly-total lens (owner): 2026 weekly ITA totals median 7,515, max 10,670 (Feb 16 week: CEC 6,000 + physicians 391 + HC 4,000); this
    week 6,717 so far. Sizes keeping the week <= 10,670 (HC <= 3,700): P491 if healthcare 0.33 (sandbox 0.28, main 0.38) vs 0.47 with
    the usual size mix. Precedent Dec 8 2025: CEC 6,000 then HC 1,000. History: 6 of 44 CEC rounds since 2024 followed by healthcare
    within 3 days; 3 of 13 CEC rounds >= 4,000.
STANDING (from 12:05): configs A_F9 / B_F9, schedule 'hist' (this week HC Fri Dec 11), combine_final_v18.py.
PREVIOUS STANDING (from 02:50): configs A_F9 / B_F9, schedule 'hist', combine_final_v17.py.
PREVIOUS STANDING (from 02:15): configs A_F7 / B_F7, schedule 'hist', combine_final_v16.py.
PREVIOUS STANDING CONFIGS (from Dec 9 02:10): A_F7 = config_AF7.json (fc34), B_F7 = config_BF7.json (fc33); combine_final_v15.py.
PREVIOUS STANDING CONFIGS (from Dec 9 01:55): A_F4 = config_AF4.json (fc31), B_F5w = config_BF5w.json (fc32); combine_final_v14.py.
PREVIOUS STANDING CONFIGS (from Dec 9 00:55): A_F = data/config_AF.json, B_F3 = data/config_BF3.json (= config_BF_surge20 + listed_moves A15;
B_F2 kept). Run both; combine_final_v12.py (central = own pile and 0.17 at +1; worst own +2; best 0.17 +0).

## Dec 23 2026: stock-flow accounting of every category (owner: explain and fix every gap)
Every state change of a replay is censused and attributed (arrival, expiry, withdrawal, nomination, invitation by round type, relabel,
table correction); identity checked, no unattributed change. Setup A, seeds 7/11/13, Apr 13 - Oct 19 2026, BEFORE the Oct 19 correction,
vs IRCC's table (RTS000000043447) counted in IRCC's own NOC 2021 codes with the official lists (converting IRCC's table to the model's
NOC 2011 codes first loses 10% of healthcare, 13% of STEM, 7% of transport: pharmacy assistants, social/community workers, counsellors,
cybersecurity, pilots). Model / IRCC: trades 0.34, transport 0.22, STEM 1.28, physicians 1.23, education 1.10, healthcare 1.06,
researchers 0.87, senior managers 0.89, pool 0.99; CEC 47% of the pool vs 73% (CEC <= 400: 0.19x; FSW <= 400: 2.1x).
Causes, tested against IRCC's 2025 invitations to category-eligible candidates (2026 consultation page; each on its 2025 list):
share of other rounds' invitations to the category, model vs IRCC: trades 3.2% vs 3.3%, healthcare 8.6% vs 5.3% (French rounds: 15.5%
healthcare), STEM 4.4% vs 5.8%, education 4.2% vs 5.7%, French speakers in other rounds 4.2% vs 4.9%. The remaining gaps are arrivals:
newcomers' occupations follow the 2025-26 INVITEE mix (selected by score: trades 5.1% of CEC invitees vs 9.8% of the CEC pool; 16.6% of
CEC candidates at 300-349 vs 1% at 500+), plus the program mix above. Re-running with IRCC's program split from the start leaves
healthcare 0.98, STEM 1.13, trades 0.46, education 0.83, transport 0.23, physicians 0.68: the occupation part. Fix adopted: occ_learn
(see config_challengers.json note); per-stream version forward-tested (occ_learn_by_stream). Not adopted: hc_fr_mult 0.5 (healthcare
spill-over 8.7% -> 7.7% only, rounds unchanged or worse). Not fixable with public data: physicians round misses (IRCC's table counts
CEC-eligible physicians, 230 on Oct 19, more than round sizes imply; the model's eligible physicians grow ~1.5/day after Oct 19 vs
IRCC's 2.2-3.2), PNP (no nominee score data), the pre-Oct 19 program mix (no earlier program x score table; sin_file 'start' was
rejected Dec 8). Tools: /tmp scripts flows.py, shape.py (not stored).
Dec 23 (later): every-gap pass, all categories and the whole pool.
- Whole pool: after Nov 3 2026 the model runs short at 501-600 at every IRCC table (Nov 22, Dec 6, Dec 13; IRCC 20,535 on Oct 25 ->
  43,754 on Nov 22 -> +3,800 net in the week to Dec 13 after 6,000 CEC invitations). Setup A now learns arrivals after the reform
  (learn_post), as B does: shortfall Dec 6 -1,191 -> -906, Dec 13 -2,206 -> -1,770; still short in the latest week (inflow rising).
- Multi-category eligibility: model 17.2% of 2025 category-eligible invitations to people in 2+ categories (IRCC 18.0%; any/sum 0.828
  vs 0.820, seeds 7 and 11). One primary occupation per candidate does not distort the totals.
- Program mix of invitees (IRCC open data, ITAs by program x score): French converters now drawn from abroad (fr_convert_in 0).
- Healthcare in French rounds: matching IRCC (hc_fr_mult ~0.4) worsens healthcare rounds; offset elsewhere, needs a joint recalibration.
- PNP and physicians rounds invite everyone eligible (PNP size = IRCC's 601+ count the day before): cutoff = lowest eligible score.
  PNP: extreme-value model (pipeline/extreme_value.py) beside the headline. Physicians: IRCC's Oct 19 table gives ~203-205 for the lowest
  of 229-391 eligible (actual 169, 223, 198), consistent with the published 198.
- Provenance pass (owner: confirm nothing unverifiable informs the models): work/PROVENANCE.md lists every input, setting and rule with
  its source and class; tests/provenance_test.py keeps it complete. A traced machine run read only files in this repository.
  Fixed: (1) the Oct 19 targets and the main model's rule effect counted 33109 (not on IRCC's 2026 healthcare list; 790 people)
  as healthcare. Rebuilt on the official lists (src/make_occ_targets.py; nov22/tight/export_rule_effect_v8c.py): the reset now
  matches IRCC's official healthcare share exactly (401-450 15.94%, 451-500 14.26%); replay errors unchanged within noise.
  (2) Forward schedule: CEC size, French gap and French size from IRCC's last 12 months (CEC 3,000 -> 2,500; French unchanged);
  nominee rounds invite every nominee (was 95%). (3) Healthcare tie-break lags checked against IRCC's feed (drawCutOff): 10/10.
  Found, not changed: on Oct 20 the simulated healthcare share inside 451-500 sits at 451-470 (24%, 22%) and is thin at 481-500
  (5.6%, 1.4%); IRCC gives only the 50-point total, so this rests on the fitted solve (pile 0.17 scenario brackets it).
- Independent review of the register (separate agent, read-only) found: the nominee-round fix had gone into an unreachable branch
  (now at the top of the loop: every nominee; IRCC's 2026 sizes were a median 100.6% of the 601+ count, 92-103%, not 99-101%);
  the corners were still the Dec 9 setups (no French converters, nominee rule or occupation learning; worst learned post-reform
  arrivals at 0.25, not the documented 1.0): rebuilt as base setup + corner settings, kept so by a test; several classes and
  missing methods corrected in work/PROVENANCE.md. Replays (setup A, setup B, challengers) now run one per core (4 on GitHub's
  runner): the slowest challenger needs ~0.8 GB, so 4 at once fit in 16 GB.
- Four independent audits (IRCC rules, engine logic, statistics, data and publishing; read-only agents). Fixed in this batch:
  * Privacy: data/noc_mix_pool_oct19.csv (NOC-level counts from IRCC's private Oct 19 table, committed Dec 22) removed with its
    challenger pool_mix_by_score; the file stays out of this public repository (removed from the repository's history on Dec 23).
  * Healthcare chance of a 491: the simulation's share now carries its own tested miss (category_tests simulation p80 / 1.2816,
    normal; the tie-break chance from the equation model) instead of the rank alone. Same runs: Jan 7 0.180 -> 0.201, worst 0.010
    -> 0.017; this week 0.248 -> 0.255. The apparent +2.2 simulation bias in the healthcare tests is one round (May 2 2025, 500
    invitations, +28); without it the misses average -0.7, so the +1 correction stays.
  * Live calibration: forecasts log the factor they used and calibrate.py measures misses against the spread before it, so the
    factor can grow to what the misses need (it could stall at ~1.2 before). Not yet active: no post-reform healthcare round.
  * Site: one margin per type (the headline band's own); the card range says the size it assumes; the healthcare timing column is
    "chance the next healthcare round falls that week" (it was labelled as the chance a round runs that week).
  * hist/ee_rounds_all.csv rows 3 (type), 11 (date), 54 (size) corrected to IRCC's feed; the #458 simulation call removed from the
    record (made after the draw by the evidence available; it had been listed with the pre-round calls).
  * Setup A learns post-reform arrivals at 1.0 (Dec 13 table, unseen by every setup: 539/509 -> 465/493; B at 1.0 was worse on
    Dec 6, so B stays at 0.5). A re-solve of the within-range placement on the official lists fitted Nov 22 better (420/466 ->
    357/320) but Dec 6 and Dec 13 slightly worse: not adopted.
  Open from the audits (next batch): Nov 3 either/or rule for job offers (IRCC CRS page: work experience or a high-wage job offer,
  not both; offers outside high-wage occupations 0; max 150/140); French converters' second-language points (+~16); old IRCC tables
  applied after a nominee round they predate (Dec 2025-Feb 2026 replay); look-ahead in the healthcare band lesson drift and in the
  Oct 19 reset dates (backtest honesty); the healthcare test scores (simulation + bt25 ensemble), not the published (simulation +
  equation); this week's cards show January values under today's date; newcomers' occupations drawn at their post-points score.
- Batch 6 (Dec 23 afternoon; owner: "arrivals who would have joined the pool with less CRS points ... have you considered that", and
  the 3 pool tables and 7 rounds since Nov 3). All replays setup A, seeds 7 and 11, scored on the Nov 23 table (fit) and the Dec 7
  and Dec 14 tables plus every round since Nov 3 (not fitted):
  * Arrivals: regular newcomers were already right: placed at their score before the Nov 3 points (settle off), occupation drawn
    there, points added on top. The people added to match IRCC's tables are placed at a score that includes the points, and their
    occupation was drawn there. arrival_base draws it at the score before the points, weighted by the pre-reform arrival rate there
    (engine._noc_before_points, test: 1/3 in a worked case). Unseen tables 392 -> 405, French 8.2 -> 8.8, PNP 63.5 -> 67.2:
    not adopted; healthcare-eligible above 491 on Dec 17 +4-5%. Worst corner and challengers.
  * IRCC's Nov 3 either/or rule (lmi_rule 'official', test of six worked candidates): fits the Nov 23 table worse and the unseen
    tables worse (392 -> 424 with arrival_base), so the standing setups keep the additive reading they were fitted under. The whole
    difference sits with candidates abroad who have Canadian work (Nov 23, 491-500: 28 -> 487 of them earning points); the library
    gives 5% of candidates abroad one year of Canadian work by hand, so p_lm_ab (share whose Canadian work earns the points) was
    added: the fit picks 1.0; 0.25 looks better on the Dec tables but was picked by looking at them, so it is forward-tested only.
    Healthcare-eligible above 491: +15-16% (p_lm_ab 1), +5% (0.25). Worst corner = setup B + lmi_rule official + arrival_base.
  * corr_post (arrival rates learned after Nov 3 placed at their table score): PNP 63.5 -> 58, CEC 1.0 -> 0.5, tables 392 -> 404;
    challenger arrival_post.
  * Engine audit fixes, measured one at a time: score offsets reset when a block is re-templated (was counted twice; no measurable
    effect in this window); IRCC tables taken before a replayed PNP round lose that round's invitees from 601+ (2025-11-24,
    2026-04-12, 2026-05-24: 779/325/332 less 777/324/334; skipping them instead cost the Apr 15 French call 8-10 points) -> pool
    tables 342 -> 297; a 7-day floor on rates learned between tables -> tables 342 -> 300, PNP 34.5 -> 30.8. Together: tables
    342 -> 299, PNP 34.5 -> 31.7, Researchers 23 -> 18, Transport 29 -> 26; healthcare calls 2.7 -> 3.2 and French 5.3 -> 5.8
    (Dec 11 2025 and Feb 20 2026 healthcare, right after the corrected tables: the bug had been helping them). Adopted: they are
    corrections of the replay's own bookkeeping against IRCC's numbers.
  * French converters (audit): IRCC gives the 50-point French bonus plus second-language points (12-24); the simulation gave 50.
    fr_lang2 adds them. Same runs: Jul-Dec 2025 French (where fr_convert was fitted) 5.3 -> 10.8 (10.6 at 70 a day), 2026 French
    6.3 -> 4.8, healthcare 3.2 -> 2.9, PNP 31.7 -> 40.2. Not adopted; forward-tested (challenger fr_lang2); PROVENANCE says so.
  * 600-point cap before Mar 25 2025: a nominee's job-offer points no longer escape it (2015-start replays only). The exact-round
    mirror runs only for round types it can switch (PNP, CEC, French, categories); it no longer offsets ineligible blocks in the
    General/FSW/FST rounds of the 2015 replays.
- Batch 7 (Dec 23 evening): chances for every score; no individual profile is modelled. The equation model (hc_model) and the combiner (combine_auto) publish each week's whole-point cutoff
  distribution (pmf) for every setup, both corners and the blend instead of one score's chance, and any score's chance is
  P(cutoff below it) + half P(cutoff at it), the site's tie rule (or, on the site, the visitor's own profile date against IRCC's
  past tie-break times). The site shows the chance at the visitor's own calculator score, or at 480/490/500/510; the pool
  fit summary covers every score line; the changelog records the cutoff's direction; the simulation's precision target is every
  published cutoff. Same math on run 6's data: this week 3.5% at 480, 55% at 500, 76.7% at 510.
- Batch 8 (Dec 23 evening): repository clean-up of personal and private details in code comments, logs and examples; no
  model input or number changed. Obsolete scripts built on the old single-profile outputs were deleted (src/forecast_v_before_dec8.py,
  cec_size_scan.py, summarize_fc.py, compare_hyp.py, combine_scen.py, combine_final_v16-18.py, make_dec8_md.py, make_mirror_md.py,
  make_audit_md.py); the changelog's old direction field was migrated to the cutoff's direction. Also fixed: since the Dec 23 profile-date change the
  site's profile-date listener ran at load in the Node test VMs, which have no document, so 4 UI tests failed in CI; it is now
  guarded (site behaviour unchanged).
- PNP challenger (Dec 23 evening): the size and gap equation E1 (pipeline/size_gap_eq.py; cutoff ~ 1 + ln size + ln days since the last
  PNP round + the last cutoff, least squares on PNP rounds from 2023 before each call) is scored walk-forward in category_tests next to
  the other methods (42 rounds: average miss 25.9 vs mean_last3 31.0; it fails the selector's bar: 2025 gain 8% < 10%, luck test
  p 0.100) and frozen before every PNP round by prereg_models (sizes 100-3,000, scored by score.py, kept out of the primary record).
  The selector can only make it a candidate while switching is paused; no published forecast or selected method changes.
- Puzzle pass (Dec 23 evening; owner: how do the categories' fits interact with each other and the pool). One ledger of every
  simulation-minus-IRCC miss since Jul 2025 (setups A and B, five standing seeds; the baseline replay reproduced the machine's seed-7
  calls exactly, 118 of 118 rounds). Fits: CEC (n 27, bias -0.1, miss 1.0), healthcare (n 8, -1.2 / 3.2). Partly: French (n 18,
  miss 5.2; +3.8 in 2025H2, -3.7 in 2026; tied to the 401-460 bands, r +0.42: the fixed French conversion cannot make that flip).
  Does not fit: PNP after Nov 3 (n 2, +64: the simulation holds fewer eligible nominees than IRCC invited, Nov 23 about 1,850-1,950
  vs 1,999, Dec 7 about 575-645 vs 717, because since Nov 3 the 601+ band also holds non-nominees with the new points and the band
  reconcile no longer makes the right number of nominees); the 501-600 band after the reform (-410 to -1,690 per table; volume, not
  placement, dominates after Nov 3, while before it 63% of the band error was flows landing in the wrong band); the small categories
  (physicians +253, senior managers miss 75, transport, trades, Researchers -17: the newcomer occupation mix comes from invited
  candidates, not arrivals). Healthcare-eligible share of other rounds' invitations: 9.6-9.8% in the model vs IRCC's 5.3% (2025),
  offsetting errors below the healthcare cutoffs. Tested on held-out rounds and tables, none adopted: French band learning
  0.0/0.3/0.6 and pre-reform arrival learning 0.15/0.25/0.40 (training keeps the current values), healthcare among French speakers
  at 0.4 (healthcare 3.22 -> 3.08 but French 5.44 -> 5.62 and PNP 30.1 -> 32.7; registered as challenger hc_fr_04). Possible link,
  not tested (an inference): IRCC's Nov 18 change counting stipend-paid NOC 41200 work fits the post-reform 501-600 shortfall.
- Official category counts (Dec 23 evening): IRCC's Year-End Reports give the pool by category on Jan 8 2024 and Dec 1 2024 (Tables
  37 and 17a, already used by start_2015_official), new eligible profiles by category per year (Tables 35 and 16a) and invitations
  to category-eligible candidates (Tables 39-41 and 18a); the 2026 consultation page gives category-eligible invitations 2023-2025
  with PNP excluded and the count eligible for at least one category (overlap 1.08 / 1.13 / 1.22). Against the 2015-start
  challenger (seed 7): trades, transport and agriculture pools 3-5x too small, healthcare-eligible invitations 12-61% too many;
  French, transport invitations and the at-least-one count within 7%. Tested and not adopted: newcomer occupations weighted to
  IRCC's 2023 arrival mix (Table 35; weights fitted on 2023 only: healthcare 0.588, STEM 1.586, trades 1.659, transport 4.832,
  agriculture 3.343). Held out 2024-25 (seeds 7, 11): trades 37.5 -> 30.7, transport 38.5 -> 14.5, agriculture 74.5 -> 43.0, all calls
  26.69 -> 25.58, pool tables 292 -> 284, but healthcare calls 10.0 -> 12.1 and French 25.5 -> 26.9 got worse, the Dec 1 2024
  healthcare pool went from IRCC/sim 1.10 to 1.60 and the 2025 invitations-by-eligibility error from 0.172 to 0.337. Cause: the
  arrival mix moved in 2024 (Table 16a: healthcare 5.6% -> 9.5%, trades 2.1% -> 3.8%), so one fixed weight per list under-fills
  healthcare in 2024. Being tested: year-by-year weights with 2025 held out.
- Combination challengers (Dec 24 morning; owner: review every approach and combine where it helps). A common walk-forward
  scoreboard of 60 non-simulation methods found the families complementary only in PNP (simulation vs equation errors correlate
  0.6-0.7) and healthcare (simulation, equation and ensemble all 2.4-3.2); free searches over many combinations overfit (CEC and
  French got worse). Two fixed combinations were pre-registered (pipeline/combos.py; members and weights never tuned): combo_pnp, the
  mean of avg_sim_size and size_gap_eq where a simulation call exists, else size_gap_eq (42 rounds: 25.8 vs mean_last3 31.0; it clears
  the selector's bar, so it is a PNP candidate, with no switch while switching is paused), combo_pnp_guard, the same with no weight on
  history-only members in a type's first 2 rounds after a rule change (combos.RULE_CHANGES, shared with export_site; identical so far:
  the simulation has no scored PNP call in a guard window), and combo_hc, the mean of the simulation, the healthcare equation and the
  ensemble (5 rounds: 2.1 vs avg_sim_ens 2.6 on the same rounds). Each is scored walk-forward, routable only in its own category and
  frozen before every round by prereg_models (display only). No published number or selected method changes.
- Harmonise pass (Dec 24 morning). Simulation scoreboard (/tmp/sb, 35 settings on setup A, one seed for most): setup B's 501-600
  wave helps everywhere (already half the published blend); arrival_base, arrival_post and occ_learn_by_stream help their own
  target without hurting beyond noise; the rest trade off or hurt. Stacking test, setups A and B, seeds 7 and 11: the "safe" bundle
  (arrival_base + corr_post + occ_learn_by_stream + pnp_floor_learn) only robustly closes the nominee shortfall (126 -> 64 on A,
  119 -> 47 on B, both seeds); its calls and pool tables move within seed noise. Adding hc_fr_mult 0.4 fixes the healthcare
  spill-over (9.0% -> 5.2%, both seeds) but worsens the small categories (35.1 -> 41.3 before the reform, 10.0 -> 12.8 after, both
  seeds) and the 501-600 band on A. So the pieces do not stack into a better whole: nothing adopted; each stays a forward-tested
  challenger. Statistical scoreboard (60 methods, 4,058 calls): combining pays only where families are similarly accurate and miss
  differently (PNP, healthcare); pre-registered combo_pnp and combo_hc are now scored forward.
- PNP nominee placement (Dec 24 morning, diagnosis only). A PNP round invites every nominee, so its cutoff is the lowest
  nominee's score. The single exponential tilt the engine learns from those cutoffs (nom_beta about -2.5) puts the bulk of
  simulated nominees far too low against IRCC's open-data PNP invitee bands. Drawing nominees to IRCC's prior-year shares by
  100-point band fixes the mix on held-out data but does not improve the PNP calls (741-748 vs IRCC's 673 / 688 after the reform),
  so it was not kept (work in a side copy only). The post-reform PNP misses stay an open gap.
- Healthcare display without best/worst (Dec 24, owner asked for a realistic range instead of corners). Walk-forward over
  every scored category round, the best/worst corner band held IRCC's actual cutoff 53% of the time (healthcare 20%, French
  36%), so it was not a usable range. A band of each method's own past 80% misses held 81% at equal CRPS (6.47 vs 6.42); a
  likelihood-weighted mixture of all methods held 88% but scored worse (CRPS 8.76) and stays a side check. The site now shows
  the middle half and 8 in 10 of the published whole-point distribution and a table of what moves the cutoff (each round size
  and week, with how often IRCC did it). Not yet measured from published data: a CEC round earlier the same week, an arrival
  surge, French rounds draining shared candidates. Corner fields stay in the data for the record.
- Category refill learned from each round (Dec 24, side copy only). Before each replayed category round, the newcomer rate of
  that category was scaled by (IRCC's size / simulated count at or above IRCC's cutoff)^0.5, learned only from earlier rounds,
  like the PNP nominee floor. Setup A, seeds 7 and 11, mean call miss base -> v1 / v2 (v2 skips each category's first round,
  where the count is the whole stock; that fix was made after seeing v1): healthcare 3.44 -> 3.88 / 3.44, French after Nov 3
  7.0 -> 8.0 / 8.5 (2 rounds), all category rounds 29.7 -> 27.9 / 26.1 (mostly physicians, whose arrivals already follow
  IRCC's sizes), all rounds 22.7 -> 23.6 / 23.8, pool tables after Nov 3 about 5% worse. Fails the adoption rule; not kept.
- Researchers and the Nov 18 stipend rule (Dec 24, observation only). IRCC's first Researchers round (Dec 17, 500 at 518) came 19
  points above the simulation's call (499, seeds 7 and 11, about 875 eligible): the simulation holds too few high-scoring NOC 41200
  candidates, which fits the Nov 18 rule counting stipend-paid 41200 work (no GC count of how many that adds). One round, so nothing
  is fitted; the next Researchers round is the test. The published Researchers forecast uses the last round (last_size_adj), not
  the simulation, so it is unaffected.
- Independent statistical audit (Dec 24, a fresh agent that built none of this; read-only). Findings checked and acted on:
  * The margins and "within 5" figures come from retrospective tests that use IRCC's actual round size (category_tests.py),
    and the simulation's settings were tuned on the period it is scored on, so they overstate live accuracy. Live calls since
    Oct 28: French #455 410.1 vs 401, French #460 400.1 vs 424 (outside its range), CEC #458 556 vs 550, PNP #457 743 vs 688.
    Action: healthcare and CEC confidence lowered from high to medium (no "high" until live calls under the Nov 3 rules back
    it); the margin text now says the tests knew the round size and points to the live record; under 10 calls it shows
    "x of n" instead of a percentage (healthcare: 5 of 5, all before Nov 3).
  * Cutoff forecasts were shown to one decimal; they now show whole numbers (track-record rows keep one decimal, matching
    their misses). Healthcare bands are labelled "all round sizes".
  * Combinations and size_gap_eq were chosen on the same rounds they are scored on, so "fixed in advance" is not out-of-sample;
    the true holdout starts after Dec 24 2026. combo_pnp: DM p=0.09 (HAC 0.082), best of 22 routable challengers; after a
    Bonferroni correction (0.10/22) nothing passes. combo_hc 2.1 vs 2.4 on 5 rounds is noise. Switching stays paused.
  * x1.6 after-change factor: set in-sample from about 6 rule-change events; recorded as an assumption in PROVENANCE.
  * Small categories' size slope was the full-sample healthcare coefficient in the tests (look-ahead); the tests now refit it
    on rounds before each call (category_tests.py slope_before): pooled small-category MAE 21.9 -> 23.4 (naive 28.4), no
    method choice changes. Live forecasts keep the coefficient fitted on all rounds to date, which is not look-ahead.
  * Not changed: the HLN Diebold-Mariano test is implemented correctly; scoring at the published size (not only IRCC's
    actual size) is the next test to add; it needs each size's chance saved in the live ledger.
