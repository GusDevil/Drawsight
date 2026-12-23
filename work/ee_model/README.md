# Express Entry forecasting model: live updater

Owner: owner (name removed) (Toronto; CRS 491; NOC 42201 social and community service worker; healthcare & social services category;
42201 earns no high-wage points). Goal: the most accurate, UNBIASED forecasts of Express Entry rounds. Standing instruction from
owner: "do not skew the results to give me a favourable answer for my 491 score, do not mislead me to make me happy".

## Layout (extract the package into /home/claude so absolute paths work)
- ee_model/data/ircc_rounds.csv: every IRCC round 1..N with the published pool distribution (dd1..dd18) and type.
- hist/ee_rounds_all.csv: round list used by the adaptive models (kept in sync by ingest.py).
- ee_model/live/ingest.py: adds new rounds (pipe format, see file header). Checks IRCC's internal sums.
- ee_model/live/score.py: scores each new round against the latest forecast made before it; appends accuracy_log.csv.
- ee_model/live/next_round.py: next-round forecasts for every type (validated walk-forward: 2025+2026 rounds within +/-5:
  43% all, 65% excluding PNP, vs 33% / 48% for the first version). Writes forecasts_latest.json; logs to forecast_history.jsonl.
- ee_model/live/forecast_history.jsonl: every forecast with the date it was made. First lines = pre-registered forecasts of
  Oct 28, 2026 from the full rescore model (data_ircc/final7.py + hc_dist/hc_bands3.py), incl. 491 odds.
- ee_model/live/config.json: seq-model origins, healthcare bias (+3), size scenarios, most likely next dates.
- data_ircc/final7.py: full Monte Carlo rescore model (Nov 3, 2026 labour market integration factor). Anchored to the Oct 25, 2026
  snapshot; re-anchor only if needed (see below). hc_dist/hc_bands3.py: healthcare score-band count model (deterministic).
- bt/, bt25/, hist/: backtests 2015-2026 (bt25/bt2025_withdata.csv, bt25/bt2026_withdata.csv), adaptive meta-ensemble
  (hist/adaptive3.py = partial resets: keep 3 rounds and 30% memory after a rule event; hist/policy_events.csv lists rule events).
- adm/, hw/, hc_noc/: IRCC open-data analysis (healthcare invitees by NOC 2025-26; high-wage list; CEC listed share).

## Each run
1. Get the newest rounds: WebFetch https://www.canada.ca/content/dam/ircc/documents/json/ee_rounds_123_en.json with a prompt
   asking for every round record as one line: drawNumber|drawDate|drawName|drawSize|drawCRS|drawDistributionAsOn|dd1|...|dd18
   (numbers without commas). The newest ~50 rounds are inside the first 90,000 characters. Save to a text file.
2. cd /home/claude/ee_model/live && python3 -I ingest.py <file>. If it prints NO NEW ROUNDS: stop (no doc edit, no message),
   unless a scheduled re-check below applies.
3. Run the v2 pipeline below (score, learn_cec, calibrate, next_round, week_call, hc_model).
4. Update config.json next_dates if a date passed (most likely next dates: CEC/French every ~2 weeks, healthcare ~every 6-10 weeks,
   PNP every ~2 weeks). After the FIRST post-Nov 3 round of French or healthcare, set seq_origin for that type to that round's date.
5. python3 next_round.py  (about 30 s). Use its forecasts for any type that already had a post-Nov 3 round. For types still
   flagged "no-change baseline", keep the pre-registered rescore-model forecast, but if a post-rescore pool distribution has been
   published, check whether the CEC pool component moved and say so.
6. Healthcare / 491: use hc_model.py (see v2 pipeline below), not next_round.py. Report by size (2,500 / 3,500 / 4,000) with the
   80% range and the chance a 491 is invited (cutoff <= 490, half credit at 491), the size-weighted chance if healthcare runs, and
   the by-week odds. Never round toward the outcome anyone hopes for.
7. Write results into the Claude Doc (artifact https://claude.ai/artifact/MHcXSXnK8xCN9U1vbvsT8v), tab "Live tracker" (prose node id 0274ed00-b50e; doc id a4489104-7af8-4946-99ac-75e20bcbd913):
   one row per new round (date, round type, size, IRCC cutoff, forecast, range, miss, within +/-5) and an updated
   "Next rounds" table + running live accuracy. Load the docs skill/guide before editing. Keep plain, factual wording.
7b2. BOTH MODELS, SIDE BY SIDE (standing instruction, Dec 3, 2026: neither model overrides the other; plan for the worst,
   hope for the best, prepare for anything in between). After hc_model.py, re-run the sandbox on the new rounds (it reads
   ee_model/data/ircc_rounds.csv). FROM DEC 9 00:45 (fine-tuned): cd /home/claude/sandbox && python3 src/run_fc.py fc<N> "$(cat data/config_AF.json)"
   and python3 src/run_fc.py fc<N+1> "$(cat data/config_BF_surge20.json)" (before Dec 9: config_AR.json / config_BR.json) (12 runs each, ~7 min each pair of configs at 2 at a time; the
   configs include IRCC's Oct 19 occupation table, data/occ_targets_oct19.json), then for each:
   python3 src/summarize_fc.py 'data/fc<N>_*.json' 'fc<N>_s(?P<seed>\d+)_p(?P<pile>[\d.]+)_(?P<cec>\w+)\.json' data/sandbox_forecast_summary_fc<N>.json
   and python3 src/combine_v11.py (edit its two input file names). combine_v11 weights the piles by IRCC's data: central = mean of
   the sandbox's own pile and 0.17; worst = own pile +2; best = 0.17 pile +0; the 0.13 pile is retired (still computed, not used). Report in the Live tracker for each likely healthcare date: main model,
   sandbox, combined (equal weight), worst case, best case, and the "whenever" row. Check verify_exact.py still prints
   "all exact" (every published snapshot band and every round size/cutoff mirrored).
7c. Pool sandbox check (added Dec 3, 2026): if the new rounds carry a pool distribution dated after Nov 22, 2026, score
   /home/claude/sandbox/data/PREREG_next_snapshot_2026-12-03.json against it (pick the prediction date closest to the as-of date;
   report per-band miss and % miss, total, and whether 501-600 is still overfilled) in the Live tracker under the sandbox
   cross-check and in the "Pool sandbox" tab. Never edit the pre-registered file. If a healthcare round ran, also record the
   sandbox's forecast miss: its Dec 10 cutoff by size is in sandbox/data/sandbox_forecast_summary_v4.json and the doc tab.
   Also (added Dec 3 evening): score sandbox/data/PREREG_hypotheses_2026-12-03.json with the same count: IRCC 431-500 total minus
   the H0 value for the nearest date; < +703 = one-off (no change), > +1,405 = continuing surge (move the sandbox to the fc10c /
   fc10b runs, rerun combine.py), between = undecided. Write the result in the "Error audit (Dec 3)" tab. The v3 snapshot file
   (PREREG_next_snapshot_v3_2026-12-03.json) is the final band-by-band prediction; v1 is kept as the earliest.
8. Re-package and re-upload this folder (see "Persist") so the next run starts from the updated state.

## v2 pipeline (added Dec 1, 2026) - run in this order after ingest.py finds new rounds
1. python3 -I score.py      Scores new rounds against forecasts made BEFORE them. Primary forecast per type = latest entry marked
   "primary" (else latest non-baseline). Every source is also scored (accuracy_all.csv), plus the chance-491-is-invited calls
   (p491_log.csv, Brier) and week calls (weekcall_log.csv, Brier). Reads every old forecast format (low/high, p10_p90, scenarios).
2. python3 -I learn_cec.py  Once, after the first post-Nov 3 CEC round: compares it with the primary CEC forecast (558 at 3,000,
   made Nov 24) and sets config cec_learning.kappa_prior_mean (half the CEC surprise is transferred to healthcare: an assumption).
3. python3 -I calibrate.py  Live calibration: per type and source, are stated ranges too narrow or too wide? -> calibration.json
   (factor shrunk toward 1 with 8 pseudo-rounds, clipped 0.8-2.0). hc_model.py uses it.
4. python3 next_round.py     Unchanged: CEC, French, PNP and small categories.
5. python3 -I week_call.py   Probabilities for each round type in the next draw week (14-day grid from Nov 23, 2026) + "any other
   category"; logged as {"type": "weekcall"}; the latest call made before the week starts is the one scored.
   Honest note: in a 2026 walk-forward test it scores Brier 0.101 vs 0.103 for plain long-run rates (always-50% = 0.25):
   time-since-last barely helps; treat the numbers as calibrated base rates.
6. python3 -I hc_model.py    PRIMARY healthcare forecast (replaces next_round for healthcare). Level model validated on IRCC's
   healthcare rounds (nested LOO MAE 3.1 incl. model selection; strict walk-forward 2.5; old model 7.0 / 5.8) + Nov 3 rule effect
   (hc_rule_effect.json, simulated, CEC-first vs no-CEC scenarios) scaled by kappa, which each post-Nov 3 healthcare round
   updates. Round sizes from IRCC's own history (launch vs non-launch rounds; barely beats uniform - size is IRCC's choice).
   Output hc_latest.json: by size (80% range, p25-p75, chance 491 is invited), size probabilities, chance if healthcare runs,
   by_week (odds if healthcare comes in each of the next draw weeks), and p491_invited_next_draw_week (x week_call's healthcare odds).
   Logs a primary "Healthcare" entry.
Doc "Next rounds" table: healthcare from hc_latest.json; CEC: before the first post-Nov 3 CEC round use the primary CEC entry
(Nov 24: 2,000 565 / 2,500 561 / 3,000 558 / 3,500 555 / 4,000 553, +/-10), afterwards next_round.py; others next_round.py.
Running accuracy: paste score.py's LIVE ACCURACY, WEEK CALLS and 491 CALLS lines.
Friday of each draw week, even with no new round: run week_call.py and hc_model.py and re-save (pre-registers the next week call).
Concurrency: before re-saving, check the store version; if another run saved since you restored, restore the newer package and
re-run ingest.py with the same rounds file - NO NEW ROUNDS means the other run already did the work: stop without saving.
Testing: every new script accepts EE_BASE=/path (default /home/claude) and --nolog, so a sandbox copy can be tested safely.

## Audit log
Dec 23, 2026 (four independent audits): calibrate.py now undoes the factor each forecast used (hc_model logs calibration_factor;
score.py carries it as column cal), so the live factor can reach what the misses need. hist/ee_rounds_all.csv rows 3, 11, 54 corrected
to IRCC's feed. The #458 pool-simulation row removed from accuracy_all.csv: it was added after the round and could not be shown to
predate the draw. Healthcare P(491): the simulation's share now includes its tested miss (combine_auto.py).
Dec 23, 2026 (provenance pass): RULE EFFECT v8c installed (nov22/tight/export_rule_effect_v8c.py; v8b is in git
history; v8b was first rebuilt from the store and reproduced the live file exactly). IRCC's Oct 19 counts
recomputed on the official 2026 healthcare list (33109 out): 301-400 17.26%, 401-450 15.94%, 451-500 10,015, 501-550 402, near-cutoff
gainer share x1.024. Effect at 3,500 for Jan 7: cec_first 11.66 -> 11.33, no_cec 14.89 -> 14.35. hc_model (Jan 7): P491 at 3,500
0.504 -> 0.526, at 4,000 0.734 -> 0.752, if healthcare runs 0.341 -> 0.353; next healthcare round whenever 0.24 -> 0.25.
Tie-break lags (config hc_tiebreak_lag_days) checked against IRCC's feed (drawCutOff): 10 of 10 identical.
Dec 3, 2026, afternoon (errors from every angle; both models side by side; exact mirror):
- Sandbox now mirrors IRCC exactly at every published point (45/45 snapshots, 114/114 rounds); predictions stay pre-data.
- Fixed: listed-occupation gradient for in-Canada (gamma 0.3), 3 tier misses, open-data window (Jan-Sep 2026, ~65% of ITAs).
- Withdrawn: the "healthcare 70% vs 53% in Canada" error (wrong comparison; like-for-like 54% vs 53%).
- Doc: first tab's Oct 20 "Dec 3 healthcare round" text marked superseded with a current bottom line (two-week cycles; next
  cycle week of Dec 7). New tab "Nov 3 gainers". Live tracker shows both models + combined + worst/best.
- Both models: P(invited | healthcare) Dec 10 0.505 main / 0.47 sandbox / 0.49 combined (worst 0.21, best 0.59);
  whenever 0.35 / 0.32 / 0.33 (worst 0.19, best 0.40). Main forecast unchanged.

Dec 3, 2026 (pool sandbox errors, on request):
- Fixed: 2026 healthcare list (32104, 32123 had been dropped); French ability by stream (IRCC invitees by score x program,
  Jan-Jun 2026: mismatch 30% -> 12%); physicians cleared.
- Found, not fixed (fixes broke other IRCC matches): healthcare invitees 70-74% in Canada vs IRCC 53% (likely pessimistic for
  healthcare candidates near the cutoff, ~170 places); Nov 22 snapshot residual (501-600 +1,600; 431-500 -300..-1,100 per band).
- Sandbox now: Dec 10 at 3,500 -> 489 (486-492); P(invited | healthcare) 0.45 / 0.34 / 0.24 / 0.21 for Dec 10 / Dec 24 / Jan 7 /
  Jan 21 vs hc_model 0.505 / 0.43 / 0.38 / 0.32. Main forecast UNCHANGED; sandbox flags January as possibly optimistic.
- Pre-registered the sandbox's next IRCC snapshot (sandbox/data/PREREG_next_snapshot_2026-12-03.json): score it when published.

Dec 2, 2026, late (pool sandbox, ../sandbox/README.md; doc tab "Pool sandbox"):
- Built an agent-based replay of the whole pool (one block per candidate, exact CRS, every IRCC round at its real size,
  snapshots used only when published). Walk-forward Jul 2025-Nov 2026: CEC MAE 1.3-1.4, healthcare 3.0-3.1 (bias -2.2 to -2.6),
  French 7.9-8.3, STEM Nov 26 exact, French Nov 25 0-3; small categories and PNP not usable.
- Fixes: post-Nov-3 placement (_settle), healthcare cutoff lessons within 10 points (IRCC before/after band depletions:
  kw=40 put 400-760 too many healthcare invitees at 501+ in 2026; kw=10 within 2-8% above 491), learn_post off,
  physicians cleared before healthcare rounds, +1 cutoff correction. Independent review run
  (/tmp/review_sb); its findings applied except the +/-500-place Nov 3 uncertainty, which is reported, not modelled.
- Result: Dec 10 healthcare at 3,500 -> 488 (485-491) vs hc_model 487; P(invited | healthcare round) 0.51 vs 0.505; later
  dates 0.42 / 0.35 / 0.23 vs 0.43 / 0.38 / 0.32. Not independent (same size odds, same implied pile share). Main forecast
  UNCHANGED; the sandbox is a cross-check. Re-run it after the first healthcare round since Nov 3 (its first real test).

Dec 8, 2026, 10:10-11:10 (IRCC customized pool tables, request RTS000000043447; data_ircc/rts43447/):
- Oct 19 2026 table: program x primary occupation (NOC 2021) x 50-point CRS. Band totals within 0-1.7% of IRCC's published Oct 12/25
  counts (total 225,515 vs 228,724-229,456; IRCC: may not match official reporting). Healthcare list (38 NOCs) by primary occupation:
  ~33,100 (14.7%); 16.4% of 401-450, 14.6% of 451-500, 2.2% of 501-550. CEC share of healthcare: 55% / 57.5% / 92% in those ranges.
  In-Canada listed healthcare (Nov 3 gainers): ~2,430, 1,090 at 451-500. NOC 42201: ~4,140 (3,450 CEC). Sep 8 table (no CRS):
  healthcare ~31,400 (+/-2,100 suppressed) -> ~33,100 on Oct 19.
- SANDBOX: had CEC share far too low below 450 (351-400 15% vs IRCC 54%; 401-450 47% vs 72%) and in-Canada listed healthcare at
  451-500 38% too high. New engine.occ_recon (Oct 19: program + 8 occupation groups per range, scores kept) and sin_file 'recon'
  (IRCC CEC share for newcomers from Oct 19); engine p_lm option (tested 0.7: Nov 22 fit much worse; kept 1.0). Tests: CEC MAE 1.3-1.4,
  healthcare 3.0 (unchanged); one-step post-reform band RMSE Nov 22 556 -> 499; Dec 6 A 374 -> 358 (MAPE 1.20 -> 1.05%), B 304 -> 292
  (0.98%). 'start' variant (IRCC share from Apr 2025) rejected (worse). NEW STANDING CONFIGS A_R / B_R (sandbox/data/config_AR.json,
  config_BR.json). Dec 6 healthcare above 491: 3,964-4,149 -> 3,694-3,765; at 491 81-99.
- MAIN MODEL: rule effect v8 installed (nov22/tight/export_rule_effect_v8.py; v7b kept as live/hc_rule_effect_v7b_superseded.json):
  healthcare share below 475 from IRCC's table (<=400 0.175f, 401-450 0.164f, 451-475 set so 451-500 = 10,255 f after arrivals since
  Sep 4 and ineligible pile-up; f U(0.85, 1)) instead of U(0.09, 0.17); CEC share of healthcare above the CEC cutoff U(0.85, 0.95)
  (IRCC 92% at 501-550) instead of U(0.45, 0.62); gainer share U(0.085, 0.115) (IRCC 10.6%). Ablation: share +3, CEC share +1-2,
  gainer share -2 points. Effect at 3,500: +10/+11 -> +13/+14. hc_model: Dec 10 3,500 487 -> 489 (481-499); P491|HC Dec 10 0.503 ->
  0.41; whenever 0.35 -> 0.288. (Check: the sim's healthcare at 501-550 on Oct 19 ~565-615 vs IRCC 442 primary: its tail above 500 runs
  high; affects both worlds of the paired effect, not corrected.)
- 11:30 RULE EFFECT v8b INSTALLED (export_rule_effect_v8b.py; v8 kept as live/hc_rule_effect_v8_superseded.json): each world weighted by
  IRCC's Oct 19 healthcare count at 501-550 (442 x g, g U(0.8,1), sd 80; v8 worlds put ~595 there). Matching worlds: arrival level
  0.87x, lighter tail above 500; effect correlates +0.5 with that count. Effect at 3,500: +13 -> +10/+11 (sd 60: +10/+11, sd 100:
  +11/+12). hc_model: Dec 10 3,500 487 (480-495), P491|HC Dec 10 0.48, at 3,500 0.735, 4,000 0.904; whenever 0.313.
- Sep 8 table check: old sandbox had the same stream error on Sep 8 (in-Canada healthcare 10,600-10,900 vs IRCC 15,840; abroad
  21,700-21,950 vs 15,590); healthcare growth Sep 8 -> Oct 19 sandbox +1,310-1,470 vs IRCC +1,690 (+300 to +3,000).
- Combined v11 (combine_v11.py -> combined_view_v11.json = combined_view.json), with v8b: Dec 10 if healthcare main 0.48, sandbox 0.44,
  combined 0.46, worst 0.28, best 0.50; Dec 24 0.35; Jan 7 0.24; Jan 21 0.17; whenever 0.28 (0.18-0.33); this week 0.13 (0.08-0.15).
  (At 11:00 with v8: main 0.41, combined 0.42.)
- Dec 9 11:46-12:10 ROUND #458 CEC 6,000 at 550 (sandbox README item 49). Sandbox 551, main flow-anchored 552 (540-556). Both models
  re-anchored with it; healthcare this week now Fri Dec 11: 488.3 at 3,500 (485.5-493.0), P491 0.47 (0.21-0.59); 0.33 if the week's
  total stays within 2026's maximum. The corners are not full ranges: full 80% range at 3,500 about 482-494.
- Dec 9 02:15-02:50 PHYSICIANS FIX (sandbox README item 48). Sandbox had ~2x too many eligible physicians, mostly above 491, so its
  physicians round removed ~430 healthcare competitors before the healthcare round (IRCC history implies ~265 physicians in total, about
  half above 491). Fixed to IRCC's rate. Toward a higher cutoff: this week 488.8 -> 489.4 at 3,500, P491 0.42 -> 0.41 (sandbox 0.37 -> 0.34; main
  0.47 unchanged); worst case 0.06. Bias audit written (every adopted and rejected change tonight with its direction).
- Dec 9 01:55-02:15 ROUND SCHEDULE FIX (sandbox README item 47): sandbox forecasts no longer assume a French round before every
  healthcare round (IRCC: 1 in 13 since 2024); French every ~24 days; physicians round kept (3 of 3 in 2026). CEC-first this week 0.25
  (both models). Headline: this week 488.8 at 3,500 (487.0-493.5), P491 0.42 (0.21-0.48); Dec 21 week 490.8 / 0.33; Jan 4 week 493.5 /
  0.23; Jan 18 week 495.4 / 0.16. Correction: the French round removed ~50 healthcare above 491, not ~330 (that was French
  + physicians + ageing).
- Dec 9 01:35-02:10 WHOLE POOL (owner: every recalculation covers all NOCs and categories; sandbox README item 46). Oct 19 reset and the
  10-point solve now use 24 groups (2026 category x tier) instead of healthcare-vs-rest. Held-out Transport round (Oct 28) miss -37 -> ~0
  (-7 with the solve); Dec 6 one-step MAPE 0.90 -> 0.84 (seed 3 0.76 -> 0.65). Standing configs A_F7 / B_F7 (fc34 / fc33). Headline:
  this week 488.4 at 3,500 (486.6-492.4), P491 0.44 (0.21-0.53). Open: French Nov 25 round -16..-18 (pre-reform French MAE 8.4, bias -5).
- Dec 9 01:30-01:55 WORKING RULE adopted: every error -> test every data-backed explanation on data it was not fitted to; adopt
  only what improves held-out data; stop when nothing more does or candidates cannot be told apart; then closest match, with the rest
  carried into best/worst. Report leftovers in one line each (never hide them). Do not assume anything not backed by data, facts or logic.
  Applied (sandbox README item 45): healthcare-round bias -2.4 -> no explanation survives (experience rule: sandbox already counts every
  healthcare-NOC holder eligible; healthcare score shift: no gain; size/gap: not significant) -> keep +1 (+2 worst). 501-600 wave x3
  after Nov 18 adopted in config B as closest match. Headline: this week 488.1 at 3,500 (486.6-492.4), P491 0.46 (0.21-0.53).
- Dec 9 01:10-01:40 WORKING BACK FROM OCT 19 + DISCREPANCY AUDIT (owner; sandbox README item 44). The model's own new-profile occupation
  draw reproduces IRCC's healthcare totals (Sep 8 +2-3.5%, Oct 19 +1-3%, 6-week growth 1,400-1,500 vs 1,700): kept. Reweighting new
  profiles by IRCC/model stock ratios fails backward (Sep 8 +5,900; healthcare-round MAE 3.00->3.31): rejected. Pool-mix newcomers
  imply near-zero healthcare growth after Oct 19: rejected again. Stepped-up job-offer wave after IRCC's Nov 18 page update closes
  most of Dec 6's 501-600 gap (628->150) with healthcare above 491 unchanged; kept as a scenario pending the next snapshot (later weeks
  +0.6-0.7, toward a higher cutoff). Headline unchanged: this week 488.2 at 3,500 (486.6-492.4), P491 0.46 (0.21-0.53). One-number confidence:
  about 67% that a healthcare round's cutoff lands within 4 points of the model's number for its actual size (pre-reform track
  record ~85% within 4; widened for the untested Nov 3 effect).
- Dec 9 00:40-01:10 INVERSE SOLVE + NEWCOMER MIX (owner; sandbox README item 43). Direct solve of the 10-point occupation split on Oct 19
  (all IRCC totals kept; Nov 3 gains are multiples of 10 so bands map exactly): Nov 22 RMSE 457 -> 253 (held-out seed 509 -> 231),
  Dec 6 about even; adopted in both configs (A_F4, B_F4; forecasts fc31, fc30). Newcomers taking the pool's own occupation mix: rejected
  (fits worse on both dates and 3 seeds) though it would cut healthcare above 491 on Dec 6 by 31% (3,744 -> 2,576), toward a lower cutoff.
  Final (scenarios_final_dec9_v13.json): this week 488.2 at 3,500 (486.6-492.4), P491 0.458 (0.214-0.528). Unchanged in substance.
- Dec 9 00:15-00:55 WITHIN-RANGE PLACEMENT (owner's point: IRCC's Oct 19 occupation table is in 50-point ranges). Search first: IRCC asked
  candidates to update job-offer info before Nov 3; the Nov 3 recalculation used declared Canadian experience but not job offers never
  entered; no source found for a post-Nov 3 profile-creation campaign. Fit (sandbox README item 42): moving 15% of listed-job CEC people
  recorded at 401-430 into 441-450 (swapping occupations, scores unchanged) explains about 380 of the ~1,050 extra at 481-490 on Nov 22 and
  improves Nov 22 on 3 seeds; Dec 6 mixed. Healthcare above 491 unchanged within noise. Standing B config is now B_F3 (config_BF3.json).
  Final (scenarios_final_dec9_v12.json): this week 488.4 at 3,500 (best 486.6, worst 492.4), P491 0.454 (0.214-0.528). Unchanged in
  substance from 00:45 (488.3, 0.462).
- Dec 9 00:00-00:45 AUDIT + FINE-TUNE + COMBINED SCENARIOS (owner asked; doc tab "All scenarios (Dec 8 night)", section "Audit and fine-tuning"):
  Audit (code): eligibility per category is independent and an invitation in any round removes the block from every pool (French+CEC,
  French+healthcare, healthcare+CEC overlaps handled); daily: ageing, Canadian work anniversaries (points, CEC at 1 yr, healthcare 12-month
  rule), language retests 15%/yr, expiry with 60% re-created, withdrawals 10%/yr, new profiles per band learned from IRCC counts (declined
  ITAs that return arrive inside that newcomer rate), nominations; not person-by-person: foreign experience growth abroad, new degrees,
  spouse changes. Fine-tune (fit_post, 40 combos x 3 seeds, data/fitpost_d8ft_s*.json): best offer_cec 0.06, offer_abroad 0.019 (x2 worse),
  learn_inflow_post 0.5. Post-reform wave search (29 combos, fit Nov 22 / test Dec 6, data/fitpost_d9surge*.json, surge_search_dec9.csv):
  continuing listed wave 20/day at 501-600 better on both (80/day 481-600 best on Nov 22, worse on Dec 6). NEW STANDING CONFIGS:
  sandbox/data/config_AF.json (A_R + offer 0.06) and config_BF_surge20.json (A_F + learn_post 0.5 + wave). Forecasts fc24 (A_F, 4 seeds),
  fc25 (B_F, 4 seeds), fc28 (B_F + wave, 2 seeds), corners fc26 (worst: shift +300, learning 1.0, own pile, +2) and fc27 (best: shift
  -300, pile 0.17, +0). src/combine_final_surge.py -> data/scenarios_final_dec9_surge.json: 3,500 this week 488.3 (486.6-492.4), P491|HC
  0.46 (0.21-0.53); Dec 21 wk 490.8 / 0.34; Jan 4 wk 492.9 / 0.24; Jan 18 wk 495.1 / 0.175. Equation (src/fit_equation.py ->
  data/cutoff_equation.json, 3,136 rows, R2 0.990, resid sd 1.0): raw cutoff = 490.9 - 29.2 ln(size/3500) + 1.65/week - 1.26 CEC-first
  - 0.78 CEC-first x weeks - 1.79 pile 0.17 + 0.18 per 100 moved to 476-500 + 0.50 learning + 0.32 learning x weeks - 0.33 ln(size) x
  weeks + 0.05 per 10/day wave (+1 backtest correction on top). Main model equation: level = 411.1 - 15.66 ln(size) + 11.49 ln(days
  since last healthcare) + 0.295 previous cutoff, plus kappa (1.0, sd 0.3) x rule effect v8b (+10/+11 at 3,500 this week).
- 23:10 ALL SCENARIOS (sandbox/data/scenarios_dec8.json, timing_dec8.json; src/combine_scen.py; doc tab "All scenarios (Dec 8 night)"):
  fit_post grid (fitpost_d8grid_s*.json): p_lm 1.0 best (0.9/0.8 much worse), offer_cec 0.07 slightly better than 0.049, learn_inflow_post
  1.0 lowest Dec 6 RMSE but worse MAPE. Forecasts fc20 (A_R hc_shift +300: engine.occ_recon 'hc_shift' swaps healthcare between 451-475
  and 476-500 inside IRCC's 50-point totals), fc21 (-300), fc22 (A_R offer_cec 0.07), fc23 (B_R lp 1.0); run_fc.py takes a pile list
  (4th arg). 3,500 this week: all scenarios 487-490, central 488; Dec 21 week 491; Jan 4 493; Jan 18 495. P491|HC central 0.46 / 0.35 /
  0.26 / 0.18. IRCC history: no January healthcare round 2024-26; history-adjusted whenever 0.23 at 491. What-ifs: 2027 FHS 100k (-10%) -> +3-4 points; social services ~15% of category candidates (narrowing
  under consultation for 2027) -> about -3.
- 22:35 PRE-REGISTERED healthcare single-number call (sandbox/data/one_cutoff_dec8_v2.json; Live tracker): this week 4,000 485, 3,500 488,
  3,000 493, 2,500 499; 80% range at 3,500 484-493, risk skews higher. Later weeks at 3,500: Dec 21 491, Jan 4 493-494, Jan 18 ~496.
  The 8 am call (490, one_cutoff_dec8.json) stays on record; score both when the round comes.
- 11:45 CEC (owner asked): week_proj.py with A_R/B_R -> data/wp_AR|BR_s*.json: CEC this week 2,000 571-572, 2,500 567-568, 3,000 563-564,
  3,500 560-561, 4,000 558, 5,000 554-555 (old configs 564-565 at 3,000). Main primary CEC (Dec 1): 3,000 562 (552-572). CEC round this
  week 0.62 (pre-registered). IRCC table: CEC 164,580 (73%); listed share 24/34/42% at 401-450/451-500/501-550 (~45,400 listed).

Dec 8, 2026, 07:00-08:30 (owner: flows, natural growth, mirror, projection; sandbox/README.md items 34-36):
- Flow accounting Oct 25 -> Dec 7 published in doc tab "Pool flows & mirror (Dec 8)". Out-of-sample post-reform test chose two
  mirrors (A 1.20%, B 0.98% band miss at Dec 6). STANDING 7b2 CONFIGS: A and B (see sandbox README), combine_v10.py.
- Combined (v10): Dec 10 if healthcare 0.42 (main 0.50, sandbox 0.33; worst 0.16, best 0.50); this week 0.12; whenever 0.29.
- Healthcare rounds in 2026 were all 3,500-4,000 after a physicians round the day before; under those sizes the chance is 0.81-0.85.

Dec 8, 2026, 00:20-02:30 (owner asked to look at the pool distributions; merged the Dec 7 watcher's store first):
- Store concurrency: a watcher run saved at 21:05 Dec 7 after this session's last save; restored it to /home/claude/store_dec7,
  merged forecast_history.jsonl (union), README entry, combined_view_v8 / summary v8 / *_dec3 files, its fc13 runs kept as fc13w_*.
- hc_model.py FIXED (the watcher's KNOWN ISSUE): week calls are matched to their own draw week; inside a started week the call
  made before the week began is used (WC dict from forecast_history). This week (Dec 7) healthcare 0.291, Dec 24 week 0.276 x0.4.
- Sandbox FIXED: run.py replays every published round (end=None; was fixed at Nov 26); forecast.py starts after the last IRCC round
  and skips only events on or before it (a first fix compared with the moving t and skipped the physicians round on the French
  day: fc13/fc14 runs deleted). verify_exact: 46/46 snapshots, 115/115 rounds exact.
- Step 7c scored (SCORE_prereg_dec6.json, score_prereg_dec6.py): total +404 vs v3; 501-600 +1,387 under; 401-410 -650 over.
  Hypotheses: +642 < +703 -> one-off. French-round bias found (french_bias.py: per 1,000 French ITAs 401-420 -45, 431-490 +140,
  2-4 SE); engine eta_frband (walk-forward French band lesson at each snapshot after French rounds). Validation d8_* runs:
  composite 0.77 either way; French 9.05 -> 8.50, Dec 6 miss 411 -> 375, healthcare 2.90 -> 3.00 (noise).
- Forecasts: fc15 (adopted config) and fc16 (adopted + eta_frband 0.3), both anchored to Dec 6/7; combine_v9.py -> combined_view_v9
  (= combined_view.json): sandbox = mean of both versions. Dec 10 if healthcare: main 0.50, sandbox 0.37 (0.41 / 0.34),
  combined 0.44, worst 0.21, best 0.53; this week incl. 29% round chance 0.13; whenever 0.30 (0.17-0.36).
- STANDING CONFIG for 7b2 from now: run BOTH run_fc.py fc<N> '<adopted>' and fc<N+1> '<adopted + "eta_frband": 0.3>', then
  summarize each and combine_v9.py (edit file names).

Dec 7, 2026, 21:05 (hourly watcher, round #457 PNP 717 @ 688, pool as of Dec 6):
- Scored: PNP forecast 743 (680-806, Nov 27) -> miss -55, inside range. LIVE ACCURACY 0/2 within 5; 2/2 inside range.
- config next_dates PNP -> 2026-12-21. week_call on a draw-week Monday rolls to the NEXT week (Dec 21: healthcare 0.276) while
  hc_model still targets Dec 10 -> hc_latest mislabelled the Dec 21 odds as Dec 10's. Fixed for this run by re-running hc_model
  with the Dec 4 pre-registered call for the Dec 7 week (0.291) in weekcall_latest.json, then restoring the Dec 21 file. KNOWN ISSUE,
  not fixed in code: hc_model should take the week call whose week contains its target date.
- Step 7c: PREREG snapshot scored vs IRCC Dec 6 (total -428 / -404 v3; 501-600 under-predicted by 1,296-1,387; 401-410 +646).
  Hypotheses: 431-500 excess +642 vs H0 (< +703) -> one-off, forecast unchanged (thin margin, 0.9 SD).
- Step 7b2: sandbox re-run as fc13 (adopted config, run_fc.py, 12 runs) -> summary v8, combined_view_v8.json (v7 kept as
  *_dec3.json); reproduces v7 within 0.01. NOTE: forecast.py / run.py replay only to Nov 26 and simulate Dec 7 themselves; the
  Dec 6 snapshot and #457 are not absorbed. Re-anchoring is a model change for the Saturday self-improvement run.
- Library rebuilt (library.py + calib_lib --rebuild) and /home/claude/work/* symlinked to /home/claude/* for the sandbox paths.
Dec 3, 2026, afternoon (errors from every angle; both models side by side; exact mirror):
- Sandbox now mirrors IRCC exactly at every published point (45/45 snapshots, 114/114 rounds); predictions stay pre-data.
- Fixed: listed-occupation gradient for in-Canada (gamma 0.3), 3 tier misses, open-data window (Jan-Sep 2026, ~65% of ITAs).
- Withdrawn: the "healthcare 70% vs 53% in Canada" error (wrong comparison; like-for-like 54% vs 53%).
- Doc: first tab's Oct 20 "Dec 3 healthcare round" text marked superseded with a current bottom line (two-week cycles; next
  cycle week of Dec 7). New tab "Nov 3 gainers". Live tracker shows both models + combined + worst/best.
- Both models: P(invited | healthcare) Dec 10 0.505 main / 0.47 sandbox / 0.49 combined (worst 0.21, best 0.59);
  whenever 0.35 / 0.32 / 0.33 (worst 0.19, best 0.40). Main forecast unchanged.

Dec 3, 2026 night (mirror loop on request; sandbox/README.md items 24-28, doc tab "Mirror loop (Dec 3)"):
- Sandbox hidden attributes refitted to IRCC open data (invitee ages/education by program; PNP nominee base score/age/Canadian
  education; healthcare invitees by band, eta_band 0.3). Composite of all checks 0.77 vs 1.00; still exact 45/45 + 114/114.
- ADOPTED sandbox config (forecasts data/fc12_*, summary v7, combined_view.json = v7; v6 kept): FINAL + lib_w library_w1.npz,
  nom_beta0 -1.0, nom_in_boost 5.0, learn_nom 0, eta_band 0.3. Pass it as the prm JSON to forecast.py / run_fc.py.
- Effect on P491: sandbox Dec 10 0.47 -> 0.42, Jan 7 0.33 -> 0.25; combined Dec 10 0.49 -> 0.47, whenever 0.33 -> 0.32.
- PREREG files of Dec 3 were made with the earlier sandbox and stay as they are (never edit pre-registered files).

Dec 3, 2026 evening (error audit on request; details sandbox/README.md items 18-23, doc tab "Error audit (Dec 3)"):
- Root causes of my errors: hand-typed numbers, non-like-for-like comparisons, secondary sources, stale doc text, tuning on test
  data, patches without invariant checks. Fixes: doc tables printed by script; like-for-like rule; primary sources; prereg.
- Nov 22 miss is structural (14x the noise floor, 5.2 SD of normal one-step error). 833 mechanism combinations tested; best single
  = ~3,250 extra new profiles at 431-500 after Nov 3. Several explanations fit equally; one snapshot cannot decide.
- Effect on a 491: one-off explanations none; continuing surge up to -0.07 (Jan 7). Main forecast UNCHANGED pending the
  pre-registered test (sandbox/data/PREREG_hypotheses_2026-12-03.json): score it at the next IRCC pool count (step 7c).

Dec 1, 2026 (full audit on request):
- Data: all 68 rounds of 2026 match an independent list (immigration.ca) exactly; 2023-25 healthcare rounds match IRCC year-end
  reports and CIC News. No data errors found.
- Healthcare level model: drop-one-round test moves the Dec 10 level by <= 1.6 points; no bias by size (+0.03 / +0.13) or year
  (2026 -0.37); light tails (max miss 4.7). Model averaging over the forms still valid after Nov 3 gives no gain, so the single
  form stays; pool-count forms were excluded (the rescore moves people out of 471-500 without removing them).
- Structural inputs checked against IRCC's healthcare invitee data by NOC (hc_noc): gain share 12.4% (model range 8-16%),
  gain tiers 16.8/76.1/7.2 (model 17/76/7), in-Canada share 53-56% (model range widened to 45-62%).
- SKEW FOUND AND FIXED (was toward a lower cutoff): the no-change comparison world lacked IRCC's usual CEC rounds during the pause
  (Oct 29, Nov 12, Nov 26), understating the rule effect by 2-3 points. hc_rule_effect.json is now v3
  (nov22/tight/export_rule_effect_v3.py); v1 kept as hc_rule_effect_v1_superseded.json.
- Small skew found and fixed (was toward a higher cutoff, ~0.5 point): the "profile update" reading double counted healthcare gains; dropped
  for healthcare (readings C 0.95 / B 0.05).
- Sensitivity (rule effect at 3,500, CEC first, central +13): gain share 11-15, abroad job offers 11-15, healthcare pool share
  11-14, CEC cutoff 11-13, arrivals 12-13, CEC-eligible share no effect (nov22/tight/sensitivity.py).
- CEC: new primary = mean of structural (Nov 24) and a flow-anchored estimate (nov22/flows/cec_from_flows.py): 3,000 -> 562
  (552-572). Data-only 537 (extrapolation) and next_round 527 (no-change baseline) excluded and kept as scored comparisons.

Dec 1, 2026, 19:57 (owner: "all data I shared in files is factual"):
- File check. IRCC-sourced files confirmed and already used as fact: draws_2026 (68/68 match), pool_snapshots, the ODP-EE
  workbooks, and Healthcare_invitees_by_NOC_IRCC_data (every count rebuilt exactly from IRCC's EE-candidates-by-occupation
  workbooks; caveats: NOC 2011 -> 2021 mapping, IRCC suppresses 1-4 counts, imputed as 2).
- NOT measured data, kept labelled as estimates: Healthcare_pool_by_NOC_estimate.csv (reproduced number for number by
  hc_noc/noc_model.py from assumed shares / in-Canada % / "q"; e.g. RN gainers 1,100 = 1,470 x assumed 0.75) and
  healthcare_age_by_noc_estimate.csv (gives an age split for 41301 with 0 invitees; IRCC age data is by province/program
  in 19-29/30-39 bands, never by occupation). Treating them as fact would overstate certainty. The forecast does not use either.
- Inputs re-anchored to IRCC year-by-year data (in-Canada physicians excluded as before): point-gainer share near the cutoff
  2024 12.6 / 2025 14.7 / 2026 9.9% -> U(0.099, 0.147) (was 0.08-0.16); +20/+40/+70 split sampled from each year's actual
  split (was fixed 17/76/7). In-Canada share above the CEC cutoff kept at 0.45-0.62: IRCC's 45-56% is all invitees, not
  those above ~520; narrowing it was tested and rejected (unsupported, and toward a lower cutoff).
- METHOD FIX: the rule effect was each change path minus ONE whole-point no-change median, which can jump a full point when
  an input range moves (seen: ~0.9). Now paired: each change path minus a no-change path with the same inputs. Under the
  paired design the in-Canada range question is worth ~0.1 point.
- hc_rule_effect.json is now v4 (nov22/tight/export_rule_effect_v4.py); v3 kept as hc_rule_effect_v3_superseded.json.
  Result vs 19:45: cutoffs unchanged (3,000 -> 492, 3,500 -> 489, 4,000 -> 485), P491 if healthcare 0.476 -> 0.481,
  Dec 7 week overall 17.6% -> 17.8%. A 19:55 entry from the unpaired v4 is superseded by the 19:57 primary.

Dec 1, 2026, 20:20 (owner: backtest walk-forward vs all draws, with actual sizes; learn from it). New folder bt3/:
- bt3/poolshare.py: cutoff from IRCC's published pool counts x a stable eligible share (A walk-forward / B own snapshot /
  C hindsight). 2025-26 walk-forward MAE: CEC 5.5, healthcare 12.1, French 61.5; even with hindsight 3.6 / 9.8 / 36. Worse
  than production for every type. Reason: each round invites everyone eligible above its cutoff, so the eligible share above
  a cutoff collapses after each round; IRCC's pool counts do not say who is eligible. REJECTED.
- bt3/stock.py: depletion-aware version (eligible share below the previous cutoff + arrivals above it). Still worse
  (healthcare walk-forward MAE 31, hindsight 10). REJECTED.
- bt3/hc_bt.py: production healthcare level model on the 10 list-v2+ rounds, actual sizes and dates: in-sample MAE 1.5 (5 of 10
  within 1 point, all within 4), leave-one-out 2.5, strict walk-forward 2.5 (n=5). Adding pool growth above the previous
  cutoff (from snapshots) makes it worse (LOO 4.7, walk-forward 5.2). Production model kept.
- Production walk-forward 2025-26 (actual sizes): CEC MAE 2.3 (91% within 5), French 9.4 (62%), PNP 35 (4%), small
  categories 28 (10%); healthcare old next_round 6.0 (bias -5.9), replaced by the level model above.
- LEARNED, AND APPLIED (toward a higher cutoff): rounds that reached below the previous healthcare cutoff after a short gap
  (Aug 19 and Nov 14, 2025) imply a healthcare share of the pool just below the cutoff of 0.16 and 0.14 at the arrival rate
  measured from neighbouring rounds (38-40/day above 475; 32 Feb-Jun 2026; 49 Jun-Sep 2026); 0.12-0.19 over that range
  (bt3/hc_implied_share.csv). The simulation used 0.09-0.13, anchored to the 21,500 total from a MODELLED table.
  export_rule_effect_v5.py: share U(0.12, 0.18). Rule effect +1.7 points (3,500, CEC first: 11.9 -> 13.7).
  hc_rule_effect.json = v5; v4 kept as hc_rule_effect_v4_superseded.json.
  Result (20:20 primary): 2,500 499 (492-506) 8%; 3,000 495 (488-502) 24%; 3,500 491 (484-498) 51%; 4,000 486 (480-493) 82%;
  P491 if healthcare 0.48 -> 0.38; Dec 7 week overall 17.8% -> 14.1%.

Dec 1, 2026, 20:33 (owner: iterate backtest -> errors -> causes -> improvements). Rule fixed before each test: a candidate replaces the
current method only if it wins on BOTH walk-forward scores. All candidates and scores are in bt3/iter*.json.
- Iteration 1, healthcare cutoff given size (bt3/iter1_level.py): 9 candidates (all rounds since 2023 with list-version offsets,
  recency weighting, ridge, + CEC volume, simpler forms, repeat-last, mean-of-3). None wins both. Production kept (walk-forward
  2.5, LOO 2.5; repeat-last 13.0). Recency weighting: LOO 2.25 but walk-forward 2.78 -> rejected.
- Iteration 2, round size (bt3/iter2_size.py, 13 rounds): ADOPTED recency-weighted group shares from healthcare+STEM+trades+education
  rounds with the same launch status (half-life 2 years): log score groups -1.027 vs -1.083 (uniform -1.099), exact -2.175 vs
  -2.231. Next round large 0.54 -> 0.47. Small gain; size remains IRCC's choice.
- Iteration 3, healthcare timing (bt3/iter3_timing.py, 48 draw weeks): ADOPTED Healthcare = half week model + half lognormal
  days-since-last hazard: Brier 0.164 vs 0.169 (overall rate 0.179), log loss 0.512 vs 0.529. Week of Dec 7: 0.37 -> 0.29.
  Timing remains barely predictable (healthcare weeks got 0.25 vs 0.22 from the old model).
  Pattern for alerts (not a forecast input): in 2026 every healthcare round came the day after a Physicians round (3 of 3).
  Each run: if a NEW Physicians round is found and no healthcare round followed it, say so in the alert.
- Iteration 4, calibration: healthcare 80% range held 10/10 (LOO) and 5/5 (walk-forward); 50% range 4/10 and 3/5. Consistent with
  honest ranges on this few rounds; not narrowed.
- Result (20:33 primary): sizes unchanged per size; P491 if healthcare 0.38 -> 0.345; P(healthcare in Dec 7 week) 0.37 -> 0.29;
  overall Dec 7 week 14.1% -> 10.0%. Pre-change methods are near the limit of what ~16 healthcare rounds can support; the largest
  remaining uncertainty (Nov 3 effect) can only be tested by the first post-change healthcare round.

Dec 2, 2026 (owner: "use the reviewer"):
- Tie at exactly 491: was a flat 0.5. Now P(win tie) = share of past healthcare rounds whose tie-break time was no more than
  (round date - profile date) days before the round (hc_tiebreak_lag_days: 285, 65, 131, 118, 156, 347,
  15, 73, 35, 101 days for the 10 rounds May 2025-Sep 2026), smoothed. Dec 10: 0.41; Jan 7: 0.50; Jan 21: 0.59; Feb 4: 0.68.
  Year taken as 2026 (a 2025 profile at 491 would likely have been invited Sep 4, 2026 at 475). Effect: P491 if healthcare 0.345 -> 0.340.
- Independent review (separate agent, read-only, Dec 2 08:37-09:00). Arithmetic and code correct; headline reproduced exactly; level model
  robust (drop-one moves 3,500 by <=1.0); no leakage in backtests. Findings and actions:
  1. CONFIRMED: P491 0.345 assumed healthcare runs Dec 10; odds fall each later week. FIXED: hc_latest.next_healthcare_round = odds for
     the next healthcare round whenever it comes (week 1 from week_call; later draw weeks lognormal gap hazard; Dec 21-25 week x0.4,
     a round ran that week in 4 of 10 years 2016-25, none 2024-25; tail at the last week's odds = upper bound). 09:04: 0.282.
  2. CONFIRMED: share U(0.12, 0.18) came from the top of the evidence; the hand-computed 0.16/0.14 had no script. FIXED: bt3/hc_implied_share2.py
     (saved): applicable rounds (band below 476) at measured arrival rates span 0.096-0.168 (Aug 19 2025 0.148-0.168, Nov 14 2025
     0.131-0.143, Feb 20 2026 0.096-0.124). v6 share U(0.09, 0.17). Jul 22 2025 (0.07) is above 475, not applicable to the share below 475.
  3. CONFIRMED: reading B weighted twice (0.27% instead of 5%). FIXED in v6.
  4. CONFIRMED: rule-effect uncertainty understated (single assumptions move it 10.5-18 at 3,500). FIXED: kappa prior sd 0.15 -> 0.30
     (config kappa_prior_sd).
  5. CONFIRMED minor: experience gainers are CEC-eligible but were skimmed at csh -> FIXED (separate gainer stock, cleared fully by
     CEC rounds); 3,750 snapped to 3,500 -> FIXED (split half/half); --nolog overwrote hc_latest.json / weekcall_latest.json -> FIXED
     (README's testing claim was false before this). by_week reuses the Dec 10 rule effect for later weeks -> NOT fixed, noted.
  PLAUSIBLE, not implemented (opposite directions, each unproven; covered by kappa sd 0.30): gainer realization vs Nov 22 posterior
  (-2.4 / +2.5 to +3.5), post-Oct 28 arrivals below 476 dropped (+0.8 to +1.5, toward a higher cutoff), CEC no-change cadence 521 vs 2025's 533
  (-1.6, toward a lower cutoff), p_cec_before_hc 0.73 (P491 0.32-0.36 over p 0.5-0.9).
  8. Fair criticism accepted: "rejected ... and toward a lower cutoff" (Dec 1) mixed direction into an evidence decision. Rule from now on:
     decide on evidence only; direction is reported, never used as a reason. 10. iter2 (size) and iter3 (timing) gains are within noise;
     kept under the pre-set rule, disclosed as such.
  v6 (nov22/tight/export_rule_effect_v6.py): effect at 3,500 CEC-first 14.3 -> 12.8, no-CEC 16.6 -> 15.8. hc_rule_effect.json = v6
  (v5 kept as hc_rule_effect_v5_superseded.json).
  Result (Dec 2 09:04 primary): 2,500 497 (489-507); 3,000 493 (485-502); 3,500 489 (482-498); 4,000 485 (478-493); P491 if healthcare
  on Dec 10 0.345 -> 0.409; Dec 7 week overall 0.100 -> 0.119; NEXT healthcare round whenever it comes 0.282 (upper-bound tail).
- Dec 2 19:30 owner: physicians are drawn separately (Physicians with Canadian work experience: Feb 19 391@169, Jun 24 271@223, Sep 3 229@198,
  each the day before a healthcare round). Forecast already excludes in-Canada physicians from Nov 3 gainers (v4+, IRCC data excl. them):
  no change. Reconstruction redone without in-Canada physicians (recon/post_nov3_nophys.py/.json): 491+ group +37% (19-66%) instead of
  +66%; no-points share of 491+ 63% -> 46%; 42201 18% -> 13%; RNs 9% -> 20%. Risk noted: if separate physician rounds stop (2027 list),
  ~300 in-Canada physicians per round would join healthcare rounds, mostly 491+ after +70: est. +1-2 points on healthcare cutoffs.
  Small known bias: the Jun/Sep invitee-band measurement includes physicians invited the day before (maybe 50-100 in 476-500), which
  slightly overstates healthcare density near the cutoff (~0.2 points toward a lower cutoff); not corrected.
- Dec 2 19:45 RULE EFFECT v7b (nov22/tight/export_rule_effect_v7b.py, live/hc_rule_effect.json; v7 kept as hc_rule_effect_v7_superseded.json):
  found via the occupation reconstruction (recon/post_nov3.py): after Nov 3, newcomers entering BELOW 475 in listed occupations arrive with
  +20/+40/+70 and some land above the cutoff; v6/v7 only tracked arrivals above 475 (bias toward a lower cutoff). Added below-475 arrivals:
  466-475 = 2.57/pt/day (IRCC: 1.67 measured Nov 14-Feb 20 window, /0.65 to the Jun-Sep level) x lvl x U(0.7,1.3); 400-465 = x U(0.15,0.55)
  (stock 115-245/pt from Oct 25 bands x share, residence 180-270 days). First run used x U(0.8,1.5) -> +12 at 3,500, rejected as
  inconsistent with the stock. Check: newcomers off reproduces v7 exactly (8/9 at 3,500). Effects now simulated per round date
  (Dec 10 ... Feb 18, CEC every two weeks; change-world CEC cutoffs T1,T2,T3 then T3) -> hc_model picks the nearest date (re_table).
  3,500: +10/+11 Dec 10, ~+12/+15 Feb 18 (cec_first/no_cec). hc_model: p_first_at(d) = 1-(1-0.5)*0.7^(two-week periods after target)
  (config p_cec_pause_continue_2wk 0.7; 0.5/0.9 move next-round odds 35.3%/33.2%).
  Forecast 19:45: Dec 10 if HC: 2,500 495 (26%), 3,000 491 (51%), 3,500 487 (479-495, 75%), 4,000 483 (90%); P491|HC 0.505 (was 0.585);
  week 0.147; next HC round whenever 0.347 (was 0.458); by week 43/38/32/26/23% (Dec 24 .. Feb 18).
  Reconstruction after Nov 3 (post_nov3.json): 491+ group +66% (31-127%); no-points occupations' share of 491+ 60% -> 36%.
- Dec 2 19:10 pool-history study (recon/pool_history.py/.json, pool_snapshots_2024_2026.csv): 65 snapshots since Sep 2024, median 14 days apart.
  Healthcare removals by band for every round since Nov 2024 (control-adjusted). Healthcare arrivals at 491-500 are steady at ~6-8/day
  (pooled 7.1), 481-490 ~11/day, above 500 ~10/day net of CEC (noisy residual). French rounds take ~45-60 per 1,000 ITAs from each band
  471-500. Nov 3 window (Oct 25 -> Nov 22): 501-600 +23,219, 601+ +1,281; bands 351-500 lost ~13,000 beyond normal growth and the Oct 27
  French round (491-500: -963 vs usual +550). Cross-check from counts alone: ~2,000-3,300 healthcare at 491+ by Dec 10 and ~1,100 at
  481-490 -> 3,500 round ~481-490, consistent with hc_model (485). Not a new forecast; nothing changed in the model.
- Dec 2 18:50 (owner: "could thousands have sat at 475?" + reconstruct CRS by occupation):
  * NEW MEASUREMENT (recon/hc_invitee_bands.py; corrected by review 2, review_v7/rederive2.py): IRCC's whole-pool band counts before/after
    each healthcare round show who it invited. Three 475 rounds agree; Sep 4 (control-band corrected): 476-480 ~989, 481-490 ~986,
    491-500 ~563, above 500 ~962. Noise per band ~100-180 (two-week windows).
  * 475 question (recon/band475b.py): about 4-6 people/day land at exactly 475 (0-10 plausible, 15+ ruled out). The many-worlds reconstruction
    finds no arithmetic spike at 475 (475 vs 470-480 average 1.07, range 0.63-1.46), so the pile at 475 comes from the queue: since Feb 20
    no round cleared 475, so leftover 475s accumulate (several hundred at each 475 round, perhaps 400-1,000 by Dec, minus leavers).
    CORRECTION of my earlier reply: the tie-break dates prove the 475s outnumbered the places left, not that the group was large.
  * RULE EFFECT v7 (nov22/tight/export_rule_effect_v7.py, installed as live/hc_rule_effect.json; v6 kept as hc_rule_effect_v6_superseded.json):
    arrival shape above 475 replaced by the IRCC-measured one (v6's scale-35 shape put 13/21/16/49% in those bands; measured is ~29/29/16/26%).
    Independent review 2 (review_v7/): adopt with changes -> control-band-corrected bands drawn jointly, tail = 3,500 minus bands, plus the
    two-stock CEC fix (old code re-skimmed non-CEC-eligible people at every CEC round since v1). Effect at 3,500: +8 (5-12) CEC first,
    +9 no CEC (v6 +13/+15). Level model's ln(itas) elasticity agrees with v7's density near the cutoff (5 vs 5.3 points 2,500->3,500).
  * config p_cec_before_hc 0.73 -> 0.5 (no CEC round since Oct 15 while other categories resumed).
  * Forecast (hc_model 18:49): Dec 10 if healthcare 2,500 493 (486-502) 36%, 3,000 489 65%, 3,500 485 (478-492) 86%, 4,000 481 95%;
    P491|HC 0.585 (was 0.409); next draw week 0.17; next healthcare round whenever 0.458 (was 0.282).
  * RECONSTRUCTION (recon/crs.py exact grid verified on 3 hand cases incl. 491; recon/hcabc.py 6,000 worlds x ~155k people; abc_summary.py):
    occupation requirements + IRCC invitees by NOC x stream; scored on 4 IRCC-measured shape facts; 1,069 worlds fit within 2 sd.
    Facts barely narrow any single assumption (posterior ~ prior) -> report ranges. In-Canada medians ~410-455 by occupation;
    abroad typical ~330-370 but the abroad top tail is too thin to produce IRCC's 11,005 abroad invitees -> abroad shares are lower bounds.
    Gainer share by band (in-Canada listed NOCs): <400 0.2%, 400-449 3.4%, 450-475 7.7% (5-13%), 476-490 12.5%, 491+ 20%; the rule-effect
    sim uses ~12% at 450+ (from IRCC invitee data). Reconstruction would lower the effect, but it is assumption-heavy: NOT adopted.
  * Stale/contaminated scripts: recon/sens_v7.py (ran on pre-review v7; now path() resets the shape) and recon/check_v7.py (loads v6+v7 in
    one process). Do not use their outputs.
- Dec 2 17:55: IRCC data requested under ATIP is pending. If it arrives and gives healthcare-eligible
  pool counts by NOC and/or CRS band, replace the INFERRED inputs with them - healthcare share below 475 (now U(0.09, 0.17) from 4 rounds),
  gainer share 'near' (now from invitee data), NOC mix - rerun the rule-effect export, backtests and hc_model, and log the change.
- Dec 2 17:40 info sweep: no round since #456 (Nov 26); no Ontario Workforce Priority draw yet (checked to Nov 29); IRCC's 2027
  category consultation (Aug 4-Sep 1, 2026) put healthcare and social services under review for narrowing - announcement expected
  late 2026 or Q1 2027 (2026 list: Feb 18).

## Self-improvement run (weekly, Saturdays; scheduled task "Express Entry model self-improvement")
Purpose: keep re-testing the model on every new round and adopt only changes that earn it. The scheduled machine check already does the
per-round learning (score.py, learn_cec.py kappa prior, calibrate.py, hc_model kappa update). This run re-tests the METHODS.
Rule (fixed, Dec 1-2, 2026): a change is adopted only if it beats the current method on BOTH walk-forward scores of its test, using
only data published before each round. Decide on evidence only: report the direction (cutoff up / down), never use it as a reason.
An adopted method that later loses on both scores is reverted under the same rule.
1. Restore the store (Persist), and the posterior if any export will be rerun:
   cat nov22_posterior_part00.txt nov22_posterior_part01.txt | base64 -d | tar xzf - -C /home/claude/nov22
2. Read ee_model/live/improve_state.json. If no round in ee_model/data/ircc_rounds.csv is numbered above last_round_reviewed,
   stop: "Nothing new to learn from."
3. cd /home/claude/bt3 && python3 build_hc_features.py && python3 hc_bt.py && python3 iter1_level.py && python3 iter2_size.py &&
   python3 iter3_timing.py && python3 hc_implied_share2.py   (keep copies of the previous *.json as *_prev.json first)
   If a new healthcare round cut below the previous healthcare cutoff, add it to WIN in hc_implied_share2.py with the arrival-rate
   range measured nearest to it, and check whether the share range U(0.09, 0.17) in the current export still covers the evidence.
4. Live record: cd /home/claude/ee_model/live && python3 score.py (LIVE ACCURACY), calibrate.py. After the first post-Nov 3
   healthcare round: compare its cutoff with the pre-registered primary (inside the 80% range?) and report hc_model's updated kappa.
5. Decide per the rule. If anything would change, and the Agent tool is available, first run an independent read-only review of the
   proposed change (as on Dec 2: copies under /tmp, --nolog, no edits, ranked findings). Apply only what survives.
6. If anything changed: python3 week_call.py && python3 hc_model.py (pre-registers), add a dated entry to the Audit log, update the
   Live tracker doc (Backtest section + Next rounds), re-save the store (Persist, concurrency check).
7. Set improve_state.json last_round_reviewed to the newest round, reviewed_at to today; re-save the store if not done in 6.
7b. Policy check (WebSearch, two sources or canada.ca): (i) has IRCC announced the 2027 Express Entry categories? If so, which
   occupations are in each category list, and from what date? If occupations are added or dropped, re-run the category models on
   the new lists at once, report it (push notification) and note it in the Audit log and Live tracker.
   (ii) Any new CRS change in force (Express Entry reform consultation, Apr-May 2026, 12-18 month rollout)? Report effects across scores.
8. Summary (push notification only if something changed or the live record shows a miss outside the 80% range): what was
   re-tested, what changed and in which direction for the cutoffs, or "No change: current methods still best on all tests."

## Persist (model store: https://claude.ai/artifact/BwDUCBFsB1xsfTTB9u53Ea)
Restore: Artifact action "read", url = store URL, path "ee_model_package.txt" -> saved file; then
  base64 -d <saved file> | tar xzf - -C /home/claude
Save after a run that changed anything:
  cd /home/claude && tar czhf pkg.tgz --exclude='__pycache__' --exclude='work' --exclude='*.npy' --exclude='*_rows*.csv' --exclude='.claude-crawl' --exclude='abc_noc_records.csv' --exclude='W.pkl' --exclude='abc_worlds.csv' --exclude='library.npz' --exclude='fc2_*' --exclude='*.err' --exclude='*_backup.py' --exclude='library_w1.npz' --exclude='sandbox_invitees.pkl' --exclude='inv_*.pkl' --exclude='*_abl_*.json' --exclude='inv_resp_*.npz' --exclude='inv_cat_s*.npz' --exclude='inv_phys_s*.npz' ee_model hist data_ircc bt bt25 hc_dist hc_noc adm hw nov22 rebuild bt3 recon review_v7 sandbox && base64 -w 0 pkg.tgz > ee_model_package.txt
  (-h: several folders are symlinks into /home/claude/work; without it only the links are saved; first
   ln -sfn /home/claude/work/sandbox /home/claude/sandbox after a restore if the link is missing)
  Artifact action "read", url = store URL (no path) -> it names the saved page file; publish with file_path = that page file,
  url = store URL, files = {"ee_model_package.txt": {"from": "<path>/ee_model_package.txt", "contentType": "text/plain"}}.
  Optionally update the page's "Updated" line with `edits` on the same publish.
  Package excludes *.npy, *_rows*.csv, library_w1.npz (rebuild: sandbox/src/calib_lib.py --rebuild), sandbox_invitees.pkl and the
  per-run invitee dumps inv_*.pkl (Dec 8: without these three it is ~45 MB; keep it under the 4 MiB read limit). The structural posterior needed to rerun
  nov22/tight/export_rule_effect_v4.py is stored beside it in two text parts, nov22_posterior_part00.txt and part01.txt
  (read each with its own read_file call), then: cat part00 part01 | base64 -d | tar xzf - -C /home/claude/nov22

## Honesty rules
- Score against what was said BEFORE each round (forecast_history.jsonl); never edit past forecasts.
- Report misses plainly, including which direction the model was wrong in.
- If a rule change happens (new category list, CRS reform, levels plan), say the forecasts are less reliable until re-tested.
