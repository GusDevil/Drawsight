# Where every input comes from

Every data file the machine reads, every setting of the live simulation setups, every rule built into the simulation, the forward
schedule and every setting of the main (equation) model, with where it came from and how it was checked. Built Dec 23 2026 from
a traced machine run (every file each step opened) and the live configurations; `tests/provenance_test.py` fails if a live
setting, a simulation input or a main-model setting is missing here.

Classes:
- **Official**: IRCC or Government of Canada data or rule, used as published.
- **Official (request)**: IRCC data released to a requester (RTS000000043447, Oct 19 2026 pool table); IRCC's numbers, not public.
- **Derived**: computed from official data by a script; rebuilt and compared where marked "rebuilt".
- **Fitted**: IRCC does not publish this number; the value was chosen by testing against IRCC data (test named).
- **Assumption**: no data pins it; set by judgment or convention. Its measured effect is given where measured.
- **Off**: defined or read, but not used by the live setups.

What the assumptions do to accuracy: see "Sensitivity" at the end.

## 1. Data files the machine reads (traced Dec 23 2026)

| Name | Class | Where it came from / check |
|---|---|---|
| `ee_model/data/ircc_rounds.csv` | Official | IRCC rounds feed (canada.ca ee_rounds_123_en.json): every round, size, cutoff, pool table. Last 12 rounds re-checked against IRCC Dec 23; 2026 rounds matched an independent list Dec 1. Ingest checks IRCC's own band sums. |
| `sandbox/data/arrival_cat_weights.json` | Derived | Challenger arrival_w_yr only. Weights fitted (2015-start challenger, seed 7) so the simulated new profiles of 2023 and 2024 qualify for each category at IRCC's shares: Express Entry Year-End Report 2023 Table 35 and 2024 Table 16a (eligible profiles submitted that year that qualify for each CBS category; counts and URLs in the file). |
| `hist/ee_rounds_all.csv` | Official | Same rounds, kept in sync by ingest.py. |
| `hist/policy_events.csv` | Official | Dates of rule changes, levels plans, elections and ministers (public record, compiled by hand). Used only by next_round.py's resets. |
| `hc_noc/Healthcare_invitees_by_NOC_IRCC_data_2024_2026.csv` | Derived | IRCC open data (Express Entry candidates by occupation); every count rebuilt from IRCC's workbooks Dec 1. IRCC suppresses 1-4 (imputed 2); NOC 2011->2021 mapping. |
| `sandbox/data/noc_mix_2025_26.csv` | Derived | IRCC open data, invitations by program x occupation 2025-26; reproduces IRCC's counts exactly (279 CEC, 238 FSW codes). |
| `sandbox/data/occ_targets_oct19_cat2.json` | Official (request) | IRCC Oct 19 2026 pool table (program x NOC 2021 x 50-point range) -> category x tier shares per range. Builder sandbox/src/make_occ_targets.py (rebuilt Dec 23: identical with the Dec 9 lists). Dec 23: official 2026 lists (33109 removed from healthcare, 790 people). Table total within 1-1.7% of IRCC's published counts. |
| `sandbox/data/inv_phys_delta_lam300.json` | Fitted | Inverse solve (sandbox/src/inverse_solve.py, ridge lambda 300) of where each occupation group sat inside IRCC's 50-point ranges, fitted to IRCC's Nov 22 10-point counts; every IRCC total kept. Held-out seed and Dec 6 checked (sandbox README items 43, 48). |
| `sandbox/data/ODP-EE_*.pkl` | Official | IRCC open data, Express Entry invitations by program x score, age, Canadian education, foreign education and occupation (www.ircc.canada.ca/opendata-donneesouvertes/data/ODP-EE_*.csv). Seven refreshed Dec 23 2026 from the copies the research-cycle workflow fetched 2026-12-23 08:32 UTC, after IRCC's update of about Dec 15 (sha256 of the CSVs: AgeGroup 2543bdbd, CdnEduLvl 34bf16b1, FrnEduLvl fff8c8db, ITA_score 267260d0, Occ_CEC 64f11c7e, Occ_FSW 519457a2, Occ_PNP c39f7ee7; Occ_FST unchanged and not replaced). The files state no period: the added 2026 rows (92,655 -> 107,505 invitations) match August's rounds band by band, so 2026 now runs to about August (was July). Earlier years are unchanged apart from +-5 re-rounding in the two education tables. The machine reads only ITA_score's 2015-2021 rows (run.py official_inflow; output identical after the refresh). library_w1.npz and noc_mix_2025_26.csv keep the earlier vintage (see Known gaps). |
| `sandbox/data/library.npz` | Derived | Candidate templates (src/library.py): exact CRS per template; attribute priors from IRCC open data (data/ODP-EE_*.pkl). Ages/education partly hand-set (sandbox README item 23), then weighted (next row). Assumption inside: 5% of candidates abroad have one year of Canadian work (library.py, hand-set; no IRCC count found); after weighting that is 21% of candidates abroad at CRS 420-500. It decides how much IRCC's either/or rule moves people abroad (lmi_rule). |
| `sandbox/data/library_w1.npz` | Fitted | Template weights fitted (src/calib_lib.py) so invitees match IRCC open data 2025-Sep 2026 by program (age x Canadian/foreign education). Scores unchanged. |
| `recon/hc_invitee_bands.json` | Derived | Score bands of the people each healthcare round invited, from IRCC's before/after pool tables. Builder recon/hc_invitee_bands.py; since Dec 23 each round's normal drift comes only from clean windows that ended before it (it averaged every window to Nov 30 2026, so 2025 lessons knew 2026 drift; rounds with fewer than 3 earlier windows teach nothing). Rebuilt from IRCC rounds to Nov 30 2026. Used by eta_band. |
| `recon/post_nov3_nophys.json` | Off | Occupation-by-score reconstruction; read only with noc_by_score (not set). |
| `sandbox/data/config_AF9.json` | Fitted | Setup A (section 2). |
| `sandbox/data/config_BF9.json` | Fitted | Setup B (section 2). |
| `sandbox/data/config_corner_worst9.json` | Assumption | Worst-case corner = setup B + corner settings (section 2). |
| `sandbox/data/config_corner_best9.json` | Assumption | Best-case corner = setup A + corner settings (section 2). |
| `sandbox/data/config_challengers.json` | Fitted | Forward-tested alternatives; none feeds the published numbers unless the method selector promotes it. |
| `ee_model/live/hc_rule_effect.json` | Derived | Nov 3 rule effect for the main model: structural simulation (nov22/tight/export_rule_effect_v8c.py with the model store's posterior; v8b rebuilt Dec 23: identical to the live file). Inputs in section 5. Dec 23: official healthcare counts (33109 out). |
| `ee_model/live/err90.json` | Derived | 90% of absolute misses in the 2025-26 walk-forward backtests (IRCC rounds). |
| `ee_model/live/config.json` | Fitted | Main-model settings (section 5). |
| `ee_model/live/calibration.json` | Derived | Live range calibration from scored misses (calibrate.py). |
| `ee_model/live/accuracy_all.csv` | Derived | Every forecast scored against IRCC's result (score.py). |
| `ee_model/live/accuracy_log.csv` | Derived | Primary forecasts scored against IRCC's result. |
| `ee_model/live/forecast_history.jsonl` | Derived | Every forecast with the time it was made (never edited). |
| `ee_model/live/weekcall_latest.json` | Derived | Week call from IRCC round history (week_call.py). |
| `bt25/bt2025_withdata.csv` | Derived | Walk-forward backtest rows, 2025 rounds. |
| `bt25/bt2026_withdata.csv` | Derived | Walk-forward backtest rows, 2026 rounds. |
| `pipeline/highwage_2026.json` | Official | IRCC Nov 3 2026 occupation list (186 codes, 31/89/66 by tier); matches IRCC's page exactly (checked Dec 23). Display copy of hw/hw_list.py. |
| `pipeline/categories_2026.json` | Official | Category lists for the site (display). |
| `pipeline/noc_2021.json` | Official | NOC 2021 titles (Statistics Canada), display only. |
| `pipeline/pool_observations.json` | Official | IRCC pool tables as published with each round. |
| `pipeline/category_methods.json` | Fitted | Which method each round type uses (walk-forward tests, category_tests.py). |
| `pipeline/approved_model_weights.json` | Assumption | Healthcare headline = 50/50 blend of the simulation and the equation model (the owner's both-models rule). learn_weights.py only proposes weights; none has been promoted, and no healthcare round since Nov 3 has been scored. |
| `pipeline/simulation_settings.json` | Assumption | Seeds 7/11/12/13/14 and precision targets (1-point cutoff MCSE, 1-point probability MCSE). |
| `pipeline/method_state.json` | Derived | Method selector state (promotion paused). |
| `hw/hw_list.py` | Official | IRCC Nov 3 2026 high-wage occupation list and tiers (+20/+40/+70); identical to IRCC's page (186 codes, checked Dec 23). |
| `hw/cec_listed.py` | Assumption | Manual NOC 2011 concordance of tiers for the top-110 CEC occupations (one 2011 code can hold several 2021 codes). |
| `recon/crs.py` | Official | Exact CRS grid (IRCC criteria); verified on hand cases incl. 491. |
| `pipeline/ircc_category_itas.json` | Official | Read only by pipeline/pool_fit.py's check, not by the simulation. IRCC's 2026 category-based selection consultation page, table "ITAs issued to category-eligible candidates in 2023, 2024 and 2025, by category" (MBR_FACT_EE_ITA_CBS as of Apr 7 2026, PNP ITAs excluded; a candidate can count in several categories); counts copied Dec 23 2026, quotes in the file. Shares use IRCC's non-PNP invitations from ircc_rounds.csv, not the page's percentage column (its base differs between rows and years). |
| `sandbox/data/category_lists_official.json` | Official | Read by tests and builders, not at run time. Category lists copied from Government of Canada pages (Reports to Parliament 2023-24, 2024-25 Annex B; category-based selection page modified 2026-11-18; IRCC notice Nov 18 2026). tests/category_lists_test.py checks src/tables.py against them. |
| `sandbox/data/noc2016v1_3-noc2021v1_0-eng.csv` | Official | Read by tests and builders, not at run time. Statistics Canada NOC 2016->2021 correspondence (2016 V1.3 unit groups = NOC 2011 codes). |

Machine outputs that later steps read, all produced each run from the inputs above: simulation runs (`sandbox/data/r<round><time>*.json`,
`standing.json`, `scenarios_final_current.json`), replays (`catbt_*.json`, `poolfit_*.json`, `catshare_*.json`: the category eligibility of each replay's invitations), `pipeline/category_tests.json` (walk-forward
misses that set the published margins), `pipeline/machine_state.json`, `ee_model/live/hc_latest.json`, `forecasts_latest.json`, and score.py's
`state.json`, `p491_log.csv`, `weekcall_log.csv`.

## 2. Simulation settings (setups A and B, and the two corners)

Corners (Dec 23: rebuilt as their base setup plus corner settings; tests/provenance_test.py keeps them so). Worst = setup B +
phys_new_factor 0.15, hc_shift +300, phys_relabel hc_tier, learn_inflow_post 1.0 (full post-reform learning, as documented Dec 9),
lmi_rule official and arrival_base (Dec 23: IRCC's either/or rule and newcomers drawn before the points, about 16% more healthcare
candidates above 491), own pile, +2 correction. Best = setup A (learn_inflow_post 1.0 since Dec 23) + phys_new_factor 0.37, hc_shift -300, phys_relabel nonhc_tier, 0.17 pile, no correction.
Until Dec 23 the corners were the Dec 9 setups: no French converters, nominee rule or occupation learning, learn_nom 0, and the
worst corner learned post-reform arrivals at 0.25 instead of 1.0.

| Name | Value | Class | Where it came from / check |
|---|---|---|---|
| `eta_cec` | 1.4 | Fitted | How strongly each real CEC cutoff updates the class curves. Replays vs IRCC cutoffs (final_bt.py). |
| `eta_fr` | 1.4 | Fitted | Same for French rounds. French is sensitive to it (see Sensitivity). |
| `eta_cat` | 1.4 | Fitted | Same for category rounds. |
| `om_cec` | 0.6 | Fitted | Weight of the lesson window for CEC (with eta). |
| `om_fr` | 0.6 | Fitted | Same for French. |
| `om_cat` | 0.6 | Fitted | Same for categories. |
| `win` | 30 | Fitted | Lesson window. |
| `win_strength` | 0.5 | Off | Fallback for om_*; every group has its own. |
| `learn_curve` | 0.6 | Off | Fallback for eta_*; every group (cec, fr, cat) has its own. |
| `learn_inflow` | 0.25 | Fitted | How fast per-band arrivals learn from each IRCC pool table. |
| `shrink` | 0.04 | Fitted | Shrinks learned curves toward flat. |
| `kw` | 10 | Fitted | Healthcare/category lessons act within 10 points above a cutoff; chosen with IRCC's before/after band counts (sandbox README item 2; disclosed: chosen on all windows). |
| `fr_ratio` | 8 | Fitted | French ability 8x as common abroad; IRCC open data, invitations by score x program, Jan-Jun 2026 (table mismatch 30% -> 12%). |
| `gamma_listed` | 0.3 | Fitted | In-Canada high-wage share thins below 510; IRCC Nov 22 table and CEC invitee mix; tested on the next table. |
| `recreate` | 0.6 | Assumption | Share of expired profiles re-created. IRCC publishes no series. Band totals are re-anchored to every IRCC table, so it acts on who arrives and leaves, not on the totals. |
| `exit_rate` | 0.10 per year | Assumption | Withdrawals and other exits. Same anchoring note. |
| `retest_rate` | 0.15 per year | Assumption | Language retests (one ability +1 level). Same anchoring note. |
| `nom_rate` | 30 per day (start) | Derived | Start value only: relearned at every IRCC table from the 601+ count. |
| `nom_beta0` | -1.0 | Fitted | Who gets nominated: weight exp(beta (score-450)/100); fitted (src/fit_nom.py) to IRCC PNP invitee data (base score, age, Canadian education). |
| `nom_in_boost` | 5.0 | Fitted | In-Canada boost in the same fit. |
| `learn_nom` | 0.5 | Fitted | Nominee score shape learns from each PNP cutoff. 0.5 is the run default, tested only against 0 on the same rounds (Dec 22: PNP replay miss 43.1 -> 28.2; it had been off since Dec 3, when it dragged nominees below 300 before the nominee rule). |
| `pnp_all` | true | Derived | Nominee rounds clear the nominees: 2026 sizes were 92-103% of the 601+ count in the table the day before (median 100.6%, 23 rounds; the two since Nov 3: 96.7%, 92.0%). |
| `cap_nomination_additional` | true | Official | CRS rule: additional points capped at 600. |
| `offer_cec` | 0.06 | Fitted | Share of in-Canada candidates with job-offer points from Nov 3; fit_post grid vs IRCC Nov 22 / Dec 6 tables (0.049 start). |
| `offer_abroad` | 0.019 | Fitted | Same abroad; doubling it fitted worse. |
| `lib_w` | library_w1.npz | Fitted | Template weights (section 1). |
| `eta_band` | 0.3 | Fitted | Healthcare band lesson from IRCC's before/after counts (mirror composite 0.77, Dec 3). |
| `eta_frband` | 0.3 | Fitted | French band lesson at each IRCC table after French rounds; out-of-sample Dec 6 band miss 1.20%. |
| `occ_recon` | occ_targets_oct19_cat2.json | Official (request) | Oct 19 reset to IRCC's table (section 1). After Dec 23 the reset matches IRCC's official healthcare share exactly (401-450 15.94%, 451-500 14.26%). |
| `sin_file` | recon | Official (request) | Newcomers' CEC share from IRCC's Oct 19 table ('start' variant rejected Dec 8). |
| `occ_delta` | inv_phys_delta_lam300.json | Fitted | Within-range placement (section 1). |
| `phys_new_factor` | 0.25 | Fitted | Tuned so the simulated physicians round matches IRCC's implied ~265 (2.2-3.2 newly eligible a day); pool fit got worse (sandbox README item 48). Corners 0.15 / 0.37. |
| `occ_learn` | counts per category | Derived | Arrival rates per category from IRCC's Oct 19 table, official lists, standardized to IRCC's program x range cells (Dec 23); each rate capped at x1/3..x3. |
| `fr_convert` | [100, 350, 430, 50] | Fitted | Pool candidates adding a French result: rate and score range fitted on Jul-Dec 2025 French rounds. The +50 is IRCC's French bonus only: the rule also gives second-language points (12-24), about 16 more (audit Dec 23); the fit absorbed the gap. The full gain (fr_lang2) is forward-tested: it fits Jul-Dec 2025 much worse (5.3 -> 10.8) and 2026 better (6.3 -> 4.8). 2026 French 8.38 -> 5.21. |
| `fr_lang2` | off | Off | Challenger fr_lang2: converters gain the bonus plus second-language points (see fr_convert). |
| `fr_convert_in` | 0.0 | Fitted | French converters come from abroad: of x1 / x0.25 / x0, x0 matched IRCC open data (invitations by program x score) best (Dec 23). |
| `learn_post` | true | Fitted | Arrivals keep learning after the Nov 3 reform; out-of-sample Nov 22 -> Dec 6; Dec 13 shortfall reduced (Dec 23 for A). |
| `learn_inflow_post` | A 1.0, B 0.5 | Fitted | Its rate. Dec 23: A at 1.0 is closer to IRCC's Dec 13 table, which no setup had seen (seeds 7/11: 539/509 -> 465/493); B at 1.0 was worse on Dec 6 (155/158 -> 211/225) and mixed on Dec 13, so B stays at 0.5. Worst corner 1.0; best corner follows A. |
| `surge_listed` | [20, 501, 600, 1000] | Fitted | Setup B and the worst corner: continuing high-wage arrival wave at 501-600 (fit Nov 22, test Dec 6). |
| `surge_kind` | listed | Fitted | Setup B and the worst corner (with surge_listed). |
| `surge_step` | [1052, 3] | Fitted | Setup B and the worst corner: wave x3 after IRCC's Nov 18 job-offer page update (date official, size fitted on Dec 6 only). |
| `hc_shift` | +300 / -300 | Assumption | Corners only: healthcare moved between 451-475 and 476-500 inside IRCC's 50-point totals. |
| `phys_relabel` | hc_tier / nonhc_tier | Assumption | Corners only: where surplus physicians are relabelled. |
| `pile_share` | 0 (own) and 0.17 | Assumption | Forecast scenario: healthcare share at 441-475 capped at 17% on Nov 2. The simulation's own share there is ~21%; IRCC only gives 50-point ranges (14.3% at 451-500, 15.9% at 401-450, official lists). Central = mean of both. |
| `kw_fr` | 40 (default) | Assumption | French lessons act within 40 points; tested alternatives not adopted (sandbox README item 9). |
| `hc_fr_mult` | 1.0 (default) | Off | Healthcare share among French converters; 0.3-0.5 tested Dec 23, not adopted. |
| `arrival_cat_w` | off (default) | Off | Challenger arrival_w_yr only: newcomer occupations weighted to IRCC's arrival mix by category (data/arrival_cat_weights.json; 2024 weights carried into 2025-26, an assumption). Held out on 2025 rounds it helped healthcare and PNP but hurt French and the invitations-by-eligibility check, so it is not adopted. |
| `exit_pre` | learned | Off | Only before IRCC's feed (2015-2021 challenger). |
| `official_inflow` | off | Off | 2015 challenger only. |
| `noc_by_score` | off | Off | Sensitivity only. |
| `new_occ_pool` | off | Off | Rejected Dec 9 (fits worse). |
| `new_grp_fix` | off | Off | Rejected Dec 9. |
| `listed_tilt` | 0 | Off | Tested Dec 9, not adopted. |
| `listed_moves` | off | Off | Superseded by the inverse solve. |
| `recon_listed` | off | Off | Tested Dec 3. |
| `p_lm` | 1.0 | Fitted | All high-wage occupation holders' Canadian work counts; 0.7-0.9 fitted much worse (Dec 8). |
| `lmi_rule` | additive (A, B, best); official (worst) | Assumption | How the Nov 3 points combine. IRCC's page: Canadian work points plus high-wage experience points, *or* a high-wage job offer, "but not both"; experience counts wherever the candidate is now. 'official' does exactly that; the standing setups still add offer and in-Canada occupation points (the reading they were fitted under). Dec 23, A, seeds 7/11: official fits the Nov 23 table worse (479/467 vs 420/466) and the unseen Dec 7 + Dec 14 tables worse (388 vs 375), so not adopted; it raises healthcare-eligible candidates above 491 on Dec 17 by about 15% (5% with p_lm_ab 0.25). In the worst corner; challengers lmi_official*. |
| `arrival_base` | off (A, B, best); on (worst) | Assumption | The owner's Dec 23 point: someone placed at a score that already includes the Nov 3 points scored lower before them, so their occupation is drawn there (engine._noc_before_points). Regular arrivals were already placed before the points (settle off); this covers the people added to match IRCC's tables. Dec 23 (final code): unseen tables 392 -> 405, French 8.2 -> 8.8, PNP 63.5 -> 67.2 after Nov 3: not adopted; healthcare above 491 +4-5%. Worst corner; challengers. |
| `p_lm_ab` | 1.0 | Assumption | Under lmi_rule 'official': share of candidates abroad with Canadian work (the library gives 5% of them one year, hand-set) whose Canadian work earns high-wage points. Not identifiable from IRCC's band tables (the Nov 23 fit picks 1.0); challenger lmi_official_q25 forward-tests 0.25. |
| `corr_post` | off | Off | Arrival rates learned from IRCC's post-Nov 3 tables count people with the points included, but regular arrivals enter before the points; corr_post places the learned excess at its table score. Dec 23: PNP 63.5 -> 58.0, CEC 1.0 -> 0.5, but unseen tables 392 -> 404; challenger arrival_post. |
| `cat_foreign_q` | 0 | Off | Experience-rule test (no effect). |
| `stream_targets` | off | Off | Challenger stream_splits_2025. |
| `policy_entrants` | off | Off | Challengers fsw_offer_policy*. |
| `mix_file` | off | Off | Challenger pool_mix_by_score. |

## 3. Rules built into the simulation

| Name | Class | Where it came from / check |
|---|---|---|
| `CRS grid` | Official | recon/crs.py, IRCC criteria; rule dates Nov 19 2016, Jun 6 2017, Oct 20 2020, Mar 25 2025 (job-offer points removed), Nov 3 2026 (Ministerial Instructions). |
| `profile expiry` | Official | Profiles valid 12 months. |
| `tie-break` | Official | CRS, then profile submission time (IRCC). |
| `category eligibility` | Official | 6 months in the occupation in 3 years (2023-25 lists), 12 months from Feb 18 2026; physicians, senior managers, researchers need Canadian experience. |
| `category lists` | Official | src/tables.py by date, checked against category_lists_official.json by tests/category_lists_test.py. |
| `Nov 3 occupation points` | Derived | IRCC's list and tiers (+20/+40/+70, hw/hw_list.py) mapped to the simulation's NOC 2011 codes by hand and title matching (src/tables.py, hw/cec_listed.py; 5121 at half points). |
| `Nov 3 combination (standing setups)` | Assumption | Offer points and in-Canada occupation points are added; IRCC's rule is either/or and also counts Canadian work of candidates now abroad (see lmi_rule: tested, not adopted, in the worst corner). |
| `job-offer points mix` | Assumption | Point values are IRCC's; the split of offers by value (in Canada 10/20/30/50 at .35/.30/.25/.10; abroad 50/70/100 at .35/.55/.10) is not published. About a quarter of Nov 3 gainers hold offers. |
| `stale tables` | Official | A table IRCC took before a round already replayed (2025-11-24, 2026-04-12, 2026-05-24, each before a PNP round) still counts that round's invitees: its 601+ count is reduced by those PNP invitations (779/325/332 less 777/324/334, IRCC's own numbers); with another round type in between it would be skipped (none so far). Dec 23 audit fix (run.load_events). |
| `table gap floor` | Assumption | Per-day rates learned from a table (arrivals, nominations, early exits) use at least 7 days between tables; tables 1-2 days apart multiplied their noise (audit). Dec 23, with the stale-table fix and the offset fix: pool tables 342 -> 299, PNP 34.5 -> 31.7, healthcare calls 2.7 -> 3.2 (2 seeds, Jul 2025-Nov 2026). |
| `exact mirror` | Official | At every IRCC pool table the simulation's band counts are reconciled to IRCC's exactly (verify_exact: every table and every round size/cutoff). |
| `cec_lesson_window` | Assumption | CEC lessons act within 40 points above a cutoff (original default, never re-tested). |
| `suppressed cells` | Assumption | IRCC suppresses counts of 1-4; counted as 2.5 (Oct 19 table) or 2 (open data). |
| `French share start` | Assumption | Flat 7% at the start (engine.py), learned from French rounds after; IRCC's yearly share is used only in the 2015 challenger. |

## 4. Forward schedule (sandbox/src/forecast.py, schedule_auto)

| Name | Value | Class | Where it came from / check |
|---|---|---|---|
| `french_gap_days` | 24 (Dec 23) | Derived | Mean gap of IRCC French rounds in the 12 months to the last round; recomputed each run (forecast.py recent_sizes). |
| `french_size` | 5,000 (Dec 23) | Derived | Median French round size, same 12 months. |
| `draw_week_grid` | 14 days from 2026-11-23 | Derived | 70 of 73 rounds in 2026 fell in these weeks (40 of 43 since June). The 3 that did not are the latest (Dec 14-17). The machine now follows a move by itself: two draw weeks in a row on the other fortnight, 14 days apart, move the grid and open an issue (work/pipeline/draw_grid.py; replay since 2023: 80 of 99 draw weeks on the grid vs 57 fixed). |
| `in_week_order` | PNP Mon, CEC Tue, physicians Wed, healthcare Thu | Assumption | Order from 2026 (physicians the day before each healthcare round, 3 of 3; CEC earlier in the week). The weekday itself is a convention: healthcare fell on a Friday in 2 of 3 2026 rounds, on a Thursday in 2 of 10 since 2025. |
| `cec_size` | 2,500 (Dec 23) | Derived | Median IRCC CEC size, same 12 months (was a typed 3,000; mean 3,355, latest 6,000). A 6,000 CEC round instead lowers the simulated 3,500 healthcare cutoff by ~3 points (Dec 23 scenarios). |
| `physicians_size` | every eligible | Derived | Every 2026 physicians round invited every eligible physician. |
| `pnp_size` | every nominee | Derived | IRCC's 2026 nominee rounds were a median 100.6% of the 601+ count (92-103%); was 95%. |
| `healthcare_sizes` | 1,000-5,000 swept | Derived | Reported by size; size odds from IRCC history (section 5). |
| `cec_first_weight` | week call's CEC chance | Derived | week_call.py base rates from IRCC history. |
| `holiday_rules` | weekdays, no federal holidays, no rounds Dec 24-Jan 1 | Derived | pipeline/ircc_calendar.py: first rounds of the year came Jan 5-8 in 2022-2026. |

## 5. Main (equation) model settings (ee_model/live/config.json and hc_rule_effect.json)

| Name | Value | Class | Where it came from / check |
|---|---|---|---|
| `seq_origin` | French 2026-11-25, Healthcare 2025-08-19 | Derived | Restart dates of the sequential models (first round after a rule change). |
| `hc_bias` | 3.0 | Assumption | Applied in next_round.py's healthcare forecast (until 3 live errors exist), which is logged, scored and shown beside the headline when its date matches; the headline itself comes from hc_model.py and the simulation. |
| `sizes` | per type | Assumption | Sizes reported on the site (display). |
| `extra_sizes` | per type | Assumption | Extra sizes reported (display). |
| `extra_sizes_note` | text | Off | Note. |
| `rescore_date` | 2026-11-03 | Official | IRCC's Nov 3 2026 CRS change. |
| `note` | text | Off | Note. |
| `next_dates` | dates | Derived | Set each run from the forward schedule. |
| `next_dates_note` | text | Off | Note. |
| `p_cec_before_hc` | 0.5 | Off | Judgment (Dec 2); used only while no CEC round has run since the last healthcare round. CEC ran Dec 9, so the model uses the CEC-first effect. |
| `p_cec_before_hc_note` | text | Off | Note. |
| `p_cec_before_hc_prev` | 0.73 | Off | Old value. |
| `p_cec_pause_continue_2wk` | 0.7 | Off | Judgment; same condition as p_cec_before_hc. |
| `p_cec_pause_continue_2wk_note` | text | Off | Note. |
| `draw_grid_anchor` | 2026-11-23 | Derived | See draw_week_grid. |
| `draw_grid_since` | 2025-01-06 | Derived | First week of the current fortnight (IRCC moved to it over the 2024-25 New Year break); moved with the anchor. Counts the in-between weeks shown on the site (4 of 51 had a round by Dec 21 2026). |
| `hc_selection_inflation` | 1.26 | Derived | Nested leave-one-out RMSE incl. model selection / plain LOO RMSE on IRCC healthcare rounds. |
| `hc_selection_inflation_note` | text | Off | Note. |
| `weekcall_prior_strength` | 8 | Assumption | Prior pseudo-rounds in the week call; Brier 0.101 vs 0.103 for plain rates. |
| `tie at the cutoff` | Official | IRCC breaks ties at the cutoff score by profile date and time. Since Dec 23 the models publish the whole-point cutoff distribution; a chance counts a tie as half, or, on the site, by the visitor's own profile date against IRCC's past tie-break times (hc_tiebreak_lag_days, checked IRCC data). |
| `hc_tiebreak_lag_days` | 285, 65, 131, 118, 156, 347, 15, 73, 35, 101 | Official | Days from each healthcare round's tie-break time to the round (May 2025-Sep 2026). Checked Dec 23 against IRCC's feed field drawCutOff: 10 of 10 identical. |
| `hc_tiebreak_source` | text | Off | Note. |
| `kappa_prior_sd` | 0.3 | Assumption | Uncertainty of the rule effect's scale (Dec 2 review: single assumptions move the effect 10.5-18 at 3,500). |
| `cec_learning` | round 458 | Assumption | Round #458 (CEC 6,000 at 550) is IRCC's; kappa_prior_mean 1.056 assumes half of that CEC surprise carries to healthcare (none vs all moves the 3,500 healthcare number about -0.6 / +0.6). |
| `level_model` | a + b ln(size) + c ln(gap) + d previous cutoff | Fitted | IRCC healthcare rounds since 2025 Version 2; nested LOO MAE 3.1, strict walk-forward 2.5. |
| `size_odds` | recency-weighted groups | Fitted | IRCC healthcare/STEM/trades/education sizes since 2023, half-life 2 years (walk-forward log score -1.027 vs uniform -1.099). |
| `timing` | week model + lognormal gap | Fitted | IRCC draw weeks (Brier 0.164 vs 0.169); Dec 21-25 week x0.4 (a round that week in 4 of 10 years). |
| `rule_effect_shares` | 301-400 17.26%, 401-450 15.94% x f; 451-500 10,015 x f | Official (request) | IRCC Oct 19 table, official 2026 healthcare list (Dec 23; v8 used 38 codes incl. 33109). |
| `rule_effect_n501` | 402 x g | Official (request) | Healthcare at 501-550 on Oct 19 (official list; was 442). |
| `rule_effect_near` | U(0.087, 0.118) | Official (request) | In-Canada high-wage healthcare share near the cutoff (IRCC 10.9% at 451-500, official list). |
| `rule_effect_csh` | U(0.85, 0.95) | Official (request) | CEC share of healthcare above the CEC cutoff (IRCC 91-92% at 501-550). |
| `rule_effect_tiers` | IRCC 2024/2025/2026/Oct 19 splits | Official | +20/+40/+70 split drawn from IRCC's invitee data by year. |
| `rule_effect_ranges` | f U(0.85, 1), g U(0.8, 1), SD 80, French U(0.08, 0.13) | Assumption | Eligible part of primary-occupation counts and match tolerance; readings C 0.95 / B 0.05 (profile-update reading). |
| `calibration` | shrink 8 pseudo-rounds, clip 0.8-2.0 | Assumption | Range widening from live misses (calibrate.py). |
| `sandbox_correction` | +1 (worst +2, best 0) | Fitted | Half of the simulation's walk-forward healthcare bias (-2.2/-2.6), chosen on that backtest. |

## 6. Other published methods (pipeline and main model)

| Name | Value | Class | Where it came from / check |
|---|---|---|---|
| `SLOPE` | -15.658 | Assumption | Healthcare level model's ln(size) coefficient, reused to move the last cutoff of physicians, STEM, education, transport, senior managers and researchers to another size (category_tests.py). |
| `AFTER_CHANGE` | x1.6 | Fitted | Margins widened in a type's first 3 rounds after a rule change: across all 462 rounds since 2015, 80% margins covered 68% there; x1.6 restored 82% (export_site.py). Set in-sample; those rounds come from about 6 separate rule-change events, so the effective sample is about 6 and the factor is an assumption (plausible range x1.2-x1.6); the script behind it is not in the repo. |
| `NU` | 3 | Assumption | The small-category average counts as 3 rounds of a category's own evidence (export_site.py). |
| `next_round_blend` | 0.5 | Assumption | French and healthcare comparison forecasts = half leftover-stock model, half adaptive average; CEC = half pool model, half 3-round average (next_round.py; walk-forward 2025-26 within 5 points: 65% excl. PNP). |
| `next_round_prior` | French (1600, 50), healthcare (350, 15) | Assumption | Priors and search grids of the leftover-stock model (next_round.py PRIOR, GRIDS). |
| `ev_min` | Gumbel, location a + b ln N, last 24 rounds | Fitted | PNP lowest-nominee model on IRCC PNP rounds (pipeline/extreme_value.py; walk-forward 26.9 vs 31.0). |
| `method_selection` | >=8 paired rounds over >=2 years, >=10% gain, one-sided DM p<0.10 | Assumption | Pre-set bar before a method replaces another (method_selector.py); promotion paused. |
| `SIM_FROM` | 2025-07-01 | Assumption | Simulation rows are scored only from Jul 2025, in the 80% tests and the 95% tails alike (since Dec 23; before, only the tails), as in run.score_from (the replays start Apr 13 2025). |
| `SIM_GAP` | 2026-10-20 to 2026-12-07 | Official | Simulation calls in this window are not scored: the replays apply IRCC's Oct 19 occupation table (received Dec 8) and occ_delta (fitted to the Nov 22 table) from Oct 19 (engine audit). |
| `coherence` | diagnostic | Derived | pipeline/coherence.py: for each published cutoff, the simulated eligible candidates at or above it just before the round (forecast.py counts_near and pools), weighted as the published number; gap = round size minus that count. Changes no forecast. |
| `hc_display_bands` | 25-75% and 10-90% of the published pmf | Derived | Healthcare page range (since Dec 24): quantiles of the whole-point distribution over all round sizes, replacing the best/worst corner range, which held 53% of actual cutoffs walk-forward against 81% for a past-miss band (work/sandbox/README.md). |

## Sensitivity: do the assumptions limit accuracy?

Dec 22 screen (Morris, 10 non-official settings each moved -40%..+40%, seed 7, rounds since Jul 2025). Change in average miss for a
full move: CEC at most 0.2 points for any setting; healthcare at most 0.75 (recreate), most under 0.5; French up to 2.7 (eta_fr)
and 1.4 (recreate); trades up to 3.0 on 3 rounds. Settings chosen on Jul 2025-May 2026 and scored on Jun-Dec 2026: CEC 1.40 vs
1.50, healthcare 2.50 vs 3.50 (2 rounds), French 9.0 vs 9.0, trades 19 vs 23; no single set helps every category, so the
alternative (calibrated_m2_3) is forward-tested as a challenger. The largest remaining errors (physicians, PNP, senior managers,
researchers, French) come from rounds that clear everyone eligible, missing nominee score data, and one to three rounds of history,
not from these settings.

## Known gaps

- PNP nominee floor (Dec 24, challenger pnp_floor, engine key pnp_floor_learn, off in the standing setups): IRCC can invite only
  nominees who are in the pool, so after the reform the nominees the exact mirror adds at each PNP round are learned as nomination
  inflow. In replays it fixes the count (Dec 7 eligible nominees 768 / 778 vs IRCC's 717, from 606 / 588) but not the PNP calls
  (747 / 741 vs 688): the simulated nominees sit too high, and no IRCC data on nominees' scores since Nov 3 exists to place them.
- Puzzle pass (Dec 23, sandbox README): where the simulation does not fit IRCC yet, and why, each without a fix that passed a
  held-out test: PNP after Nov 3 (too few eligible nominees in the 601+ band since the reform), the 501-600 band after the reform
  (a volume shortfall; IRCC's Nov 18 stipend rule for NOC 41200 is not modelled), French 2025H2 vs 2026 (fixed conversion rate),
  healthcare-eligible candidates taken by French and PNP rounds (9.7% of their invitations vs IRCC's 5.3% in 2025), and the small
  categories (newcomer occupations follow invited candidates, not arrivals). Data that would settle them: scores of nominees invited
  since Nov 3, the 601+ band split by nominees, the pool by NOC x score band after Nov 18, French speakers by band over time.
- Open-data refresh (Dec 23): library_w1.npz was not refit to IRCC's newer open data. Held-out test (setup A, seeds 7 and 11; the same fitting procedure and invitee dump with old and with new targets, the committed weights as baseline), mean absolute call miss / pool-table RMSE: calls from Sep 1 (n 22) committed 25.9, old-target refit 30.3, new-target refit 28.6; calls from Nov 3 (n 7) 21.5 / 21.9 / 22.1; tables from Sep 1 (7) 350.1 / 351.1 / 350.4; Dec 7 + 14 369.9 / 369.2 / 367.7; French 5.9 / 5.9 / 6.0 (Sep 1) and 7.0 / 7.75 / 7.75 (Nov 3). The new targets do not beat the committed weights, so these stay. The committed weights cannot be rebuilt exactly from this repository: they were fitted Dec 3 on that day's replay invitees and their factors file is not stored. Refits on the Dec 13 and Dec 19 invitee dumps differ from them by 2.5-4.4% and 3.7-5.2% on average and from each other by 0.7-1.3%, so the gap is the dump's drift with engine changes; the fitting code is unchanged since Dec 9.
- noc_mix_2025_26.csv: its counts reproduce exactly from the open data it was built from. Only its stored tier column predates the Dec 3 tier fix for NOC 2011 codes 2148, 0651 and 5121 (0 instead of 40, 20 and half of 20). The engine recomputes tiers with tables.lmif_tier when it loads the mix and does not read that column, so results are unaffected; the file is left as it is.
- History rewritten Dec 23 2026: every earlier commit SHA changed. Archived machine receipts that name an older revision refer
  to the earlier history.
  Old commits stay reachable on GitHub by SHA (including through the 96 pull requests) until GitHub Support removes them; the
  owner sends that request. Pull request titles, descriptions and comments were checked Dec 24: none hold the removed details.
- Minor, left as it is (engine audit, Dec 23): whole years of Canadian work and age turn over a day late in 3 years of 4
  (365 days / 365.25). (The audit's other minor items concerned code removed on Dec 23.)
- IRCC rules the simulation does not carry (rules audit, Dec 23): certificate-of-qualification transferability points (25/50; no
  data on who holds one, so trades candidates can sit up to 50 points low; site calculator has them); the category experience rule
  (12 months in a listed occupation in 3 years) never removes anyone, because every in-Canada template has 1+ year and candidates
  abroad are not checked (no data on months in the occupation); NOC 33103 pharmacy assistants (on the 2026 healthcare list) has
  no NOC 2011 code of its own: 3414 was dropped with 33109, and 3414 is 0.18% of 2026 CEC invitations (95 of 53,235) and 0.04% of
  FSW (10 of 28,015) in IRCC open data, so newcomers miss at most that; the Oct 19 healthcare totals include 33103 (official lists).
- Builders not runnable from this repository alone: hc_rule_effect.json (needs the model store's posterior), library_w1.npz
  (needs library_w1.json from the store), inv_phys_delta_lam300.json (needs per-seed response files, not stored), and the Oct 19
  targets (need IRCC's table, not public).
- On Oct 20 the simulated healthcare share inside 451-500 sits at 451-470 (24%, 22%) and is thin at 481-500 (5.6%, 1.4%); IRCC gives
  only the 50-point total, so this rests on the fitted solve. The 0.17 pile scenario brackets it.
