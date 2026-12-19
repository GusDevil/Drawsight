# Independent model challenger lab

## Purpose and safety boundary

This is a research-only program to evaluate a new, evidence-backed challenger for Express Entry cutoffs and related probabilities.
It does not change `site/data`, production forecasts, model weights, or the live pipeline. A candidate remains isolated until its
data, code, and results have been reviewed and the owner explicitly approves promotion.

The "model meeting" is an evidence review, not a vote by algorithms. Each method contributes its saved predictions, assumptions,
training window, and scored misses. A method is useful only where its time-available inputs and out-of-sample results support that
claim. Combining every method is not automatically better; avoid averaging correlated models or treating an assumption as an
IRCC fact.

## Live pool observations

After a direct IRCC response is archived, the machine restores and verifies the archive before recording the latest pool
snapshot in `work/pipeline/pool_observations.json`. New dates and revisions retain their first observed time and archive
identity; unchanged observations do not create duplicate entries. Conflicting or invalid latest snapshots fail explicitly.
After saving a newer or revised observation, the machine schedules a follow-up check to rebuild the forward simulation. It is replayed at its as-of
date only for current simulations, not written into historical round data or historical backtests. If a round happened on that
date, the ordering is unknown and the observation is held back. An unchanged snapshot already represented in round data does
not trigger a rebuild. Follow-ups do not recursively schedule further follow-ups; any subsequently observed revision is picked
up by the next regular check. The as-of date is not a publication time. This mechanism does not lock forecasts or authorize promotion.
Public pool exports can show verified revised counts without exposing archive identifiers or attributing a revision to a
particular round. A same-day ordering conflict blocks the machine run until a later unambiguous snapshot is available.

## Kickoff evidence (repository snapshot)

The current IRCC round file has 459 records from 2015-01-31 to 2026-12-09. Current published test summaries (`site/data/forecasts.json`,
generated 2026-12-11) select different approaches by round type:

The shared pool forecast must fail if a computed category snapshot errors; cached simulations that record category errors are
not reusable. This is a completeness safeguard, not evidence that every category is scheduled or accurately modeled.

| Round type | Current method | Backtest sample | Relevant reported MAE |
|---|---|---:|---:|
| CEC | Pool simulation | 30 common rounds | 1.6 points (simulation); 1.8 (simulation + ensemble) |
| Healthcare | Simulation + equation blend | 10 | 2.3 points (blend); 5.4 (simulation); 6.0 (equation ensemble) |
| French | Simulation + ensemble | 18 common rounds | 5.3 points |
| PNP | Mean of last 3 | 40 common rounds | 29.4 points |
| Physicians | Last cutoff moved for size | 2 common rounds | 37.9 points |
| Senior managers | Last cutoff moved for size | 2 common rounds | 20.0 points |
| Trades | Pool simulation | 3 common rounds | 13.8 points |

These are useful starting comparisons, not proof that one method is universally best. In particular:

- The apparent CEC edge is narrow: simulation 1.6 vs blend 1.8 over 30 common rounds; in 2026 alone the blend is 1.1 vs 1.2.
- Healthcare has only 10 scored rounds; the blend's 2.3-point MAE is promising but still uncertain.
- Rare categories have too few rounds to support reliable winner selection. Their errors must be reported with sample size and
  wide uncertainty, not hidden inside a pooled score.
- The fixed sandbox setup was tuned using data through 2026-12-06. Its replay on earlier rounds is a softer comparison than a
  strict historical walk-forward, as documented in `work/sandbox/src/category_bt.py`.
- Post-2026-11-03 points reform is a distinct regime. For a method that cannot rescore the pool under those rules, mark a forecast
  as a baseline rather than evidence of post-reform predictive skill.
- Only three actual live cutoff calls are currently scored in the checked-in record (French #455, PNP #457, CEC #458). There are
  256 forecast-log entries, but repeated daily forecasts are not 256 independent outcomes. There is not enough live post-reform
  evidence to estimate reliable new model weights; historical replay must be point-in-time and nested, and uncertainty must remain
  explicit.

Run `python3 work/model_lab/audit.py` to regenerate the inventory from the checked-in IRCC rounds, scorecard, and forecast reports.
The output is descriptive; it does not rank or promote a model.

## Evidence and data provenance

Keep every input in one of these explicit classes:

1. **Published facts:** IRCC round dates, sizes, cutoffs, published pool score-band counts, published program/occupation tables,
   official CRS rules, official category occupation lists, and published invitee open data. Preserve source URL, publication date,
   retrieval date, file hash, and any suppressed-cell/mapping caveat.
2. **Reconstructed history:** values derived from published facts. Keep the transformation and reconciliation checks so another
   run can reproduce them.
3. **Model estimates:** hidden pool attributes IRCC does not publish (individual occupation, language, work history, job offer,
   profile date, withdrawals, and future arrivals). Store their priors/ranges and label them as assumptions, not facts.
4. **Scenario assumptions:** possible future round schedules, policy choices, and alternative inflow or invitation behaviour.
   Evaluate separately; never present a scenario as an IRCC announcement.

Existing source inventory includes:

- `work/ee_model/data/ircc_rounds.csv`: 459 IRCC rounds and published pool distributions.
- `work/sandbox/data/ODP-EE_*.pkl` and `work/sandbox/data/noc_mix_2025_26.csv`: imported IRCC open-data inputs; their coverage
  and suppressed counts are documented in `work/sandbox/README.md`.
- `work/sandbox/data/occ_targets_oct19_cat2.json`: occupation-table targets from the IRCC table described in the sandbox notes.
- `work/hw/`, `work/hc_noc/`, `work/recon/`: rule, occupation, invitee, and reconstruction inputs; each analysis must retain its
  source/version caveats.
- `work/ee_model/live/forecast_history.jsonl`, `accuracy_all.csv`, and `score.py`: dated forecasts and scored outcomes. The
  forecast's timestamp and feature availability are part of the evidence.

The next source sweep should use primary IRCC releases first: the official Express Entry rounds feed, published CRS/category rule
pages, IRCC open-data downloads, and IRCC pool distributions. A secondary source can explain context but cannot override an
official record. Do not silently add scraped, undated, inferred, or unverifiable data. Network retrieval was not available during
this kickoff, so no new external source is claimed as reviewed or incorporated.

## Candidate design to test

Do not build one opaque model by concatenating every model's output. Test a **regime-aware, type-specific stack of experts**:

- Retain independent experts (the exact-score pool simulation, statistical/history models, and any validated structural or
  rule-specific model) as separately scored inputs.
- For each round type, consider a simple forecast, each expert, and a small set of non-negative/shrunk blends. Learn blend weights
  only from predictions that would have existed before each historical round.
- Use known policy effective dates as declared regime features. Where possible, re-score the pool under the current official
  rules; do not let an old-regime statistical baseline stand in for that.
- For scarce categories, prefer transparent pooled/shrunk estimates only if nested backtests show improvement; otherwise retain a
  baseline and clearly state that the data cannot select a winner.
- Forecast both cutoff and uncertainty. Optimize no single point-error metric at the expense of bias, interval coverage, or
  probability calibration.

Candidate model IDs, features, weights, data versions, and random seeds must be frozen before each evaluation run. A proposed
feature needs an auditable source and an ablation test; a proposed blend needs to beat its component methods out of sample.

### Preparing a future paired comparison

`prospective_candidate` creates a research-only next-round challenger from a restored machine forecast archive and its linked
official-source archive. It verifies both manifests and files, reconciles every training round with the official feed, rejects
same-day outcomes, and pairs the candidate with the site's recorded forecast at each listed size. New candidate archives also
freeze a size-matching policy: log-size interpolation strictly between saved sizes, or a size-independent baseline only when
the recorded `mean_last3` forecast is verified against the earlier cutoff history. The challenger adapts among
simple past-cutoff methods; it does not use a future round's actual date or size, so its cutoff is the same at every size. Its
interval uses past adaptive residuals and may be absent when data are scarce.

After restoring both archives as described in the repository README, run:

```
python -m work.model_lab.prospective_candidate --forecast-dir /path/to/forecast \
  --source-dir /path/to/source --manifest-sha256 FORECAST_MANIFEST_HASH --output /path/to/new-report.json
```

The inputs must be from the same UTC day as generation. The report records input and code hashes, but is not by itself a
durable or independently timestamped preregistration. It does not evaluate future outcomes, control production promotion,
or authenticate the past publication vintages of the source data. The nightly research cycle collects evidence and never
changes production forecasts or authorizes promotion.

After a healthy machine refresh archives its forecast and official feed, `machine_candidate` restores and verifies both
archives and privately archives a challenger under `prospective-candidate-evidence/machine/`. If the latest round is on
the current UTC day, generation is explicitly deferred to avoid using a same-day outcome. Its receipt is stored in
`work/pipeline/candidate_archive_receipt.json` and Git history. Archival errors fail the machine workflow after its normal
site update and trigger its alert. `publish_candidate` restores the verified archive and writes only the experimental
cutoff and range by category and size. It checks the complete baseline forecast hash and values before publishing;
the site hides comparisons when the forecast generation timestamp no longer matches. It does not publish private source
files or the candidate's internal fingerprints.
New site exports include a timezone-aware, sub-minute generation time so the verifier can distinguish an official capture
and forecast generated within the same minute. It does not relax ordering checks for older minute-precision exports, and
runner timestamps do not independently prove when an input or forecast was published.

For private create-only storage with read-back verification, use `python -m work.model_lab.prospective_candidate_archive`
with `--kind manual --run-id RUN --attempt ATTEMPT --forecast-dir DIR --source-dir DIR
--forecast-manifest-sha256 HASH` and the archive environment variables. Save its manifest and candidate hashes outside
the bucket. Restore with `--kind manual --run-id RUN --attempt ATTEMPT --restore-dir NEW_DIR --manifest-sha256 HASH`.

`prospective_score` can compare restored candidate reports with a later restored official-source archive. Its `--reports`
file is a JSON list of `{"path": "/path/to/candidate.json", "sha256": "..."}` entries. Supply
`--source-dir DIR --source-manifest-sha256 HASH --run-id RUN --attempt ATTEMPT --start YYYY-MM-DD --output NEW_FILE`.
It uses the latest report before midnight UTC on each draw date. New reports may score a size-independent forecast or
interpolate between saved sizes under their frozen policy; it never extrapolates or substitutes an older report. Older
archives without a policy remain exact-size-only. Scored records identify the basis and interpolation endpoints. It rejects
mixed challenger code versions and reports paired ±1 and ±5 counts, head-to-head wins and ties,
accuracy, bias, interval coverage and mean interval width by category. These counts use unrounded
errors and do not change the frozen promotion gate. The
`log_interpolate_within_grid_v1` policy uses the linear fraction between log invitation counts for the saved point
forecasts and range bounds; it does not assert that the original model produced that exact intermediate value. It always
blocks promotion: the supplied hashes and runner timestamps do not independently prove preregistration, and a frozen
protocol, validated baseline identity, promotion gates and rollback mechanism are still required.

The machine indexes each previously published challenger against its verified private archive, recording when the
publication was observed. After a successful direct IRCC feed capture, `challenger_record` restores and verifies the
official observation and the most recent challenger observed before midnight UTC on the draw date. It follows that
archive's size policy, explicitly excludes ambiguous or unsupported cases, and updates `site/data/challenger_record.json`.
Later official corrections update the descriptive results. The lookback explorer can filter these research results,
which may include different model versions; they are not promotion evidence. If archive verification fails, the workflow
reports failure without blocking ordinary site updates or overwriting prior scores. Runner timestamps do not independently
prove publication time, and observations made on the draw date are not eligible.

## Cross-category transfer conclusion

The CEC result is a reason to test the pool-simulation framework on other categories, not evidence that the CEC calibration
transfers unchanged. The sandbox constructs synthetic candidate profiles, reconciles published score bands, then applies
date-dependent eligibility rules and learns from observed rounds; it does not recover the real hidden applicant-level pool.
Its category eligibility and occupation handling are explicit in `work/sandbox/src/engine.py` and
`work/sandbox/src/tables.py`.

The checked-in reported simulation tests already show sharply different category performance: CEC MAE 1.6 (30 common
rounds), Healthcare 5.4 (10), French 7.8 (18 common), PNP 162.3 (40 common), Trades 13.8 (3), Physicians 237.5 (2 common),
and Senior Managers 72.5 (2 common). Reported blends or simpler methods outperform simulation for Healthcare, French, and
PNP. These are historical summaries, not a fully nested cross-category evaluation; category and regime sample sizes differ.
The sandbox notes further report that several plausible healthcare/occupation adjustments were rejected because they failed
held-out pool-snapshot or cutoff checks. Adding more data or complexity alone has not reliably improved forecasts.

The next cross-category candidate should therefore keep the shared synthetic-pool engine but learn separate, shrunk
category-specific eligibility, inflow, and depletion corrections only from each category's earlier forecasts. Evaluate each
change against the unchanged engine and category-specific baselines on identical outer folds, and require both cutoff gains
and pool-snapshot reconciliation. Where the history is too sparse, retain the baseline and report that improvement is not yet
supported. Do not copy CEC rates to other categories or alter production.

### Oct. 19 composition to Oct. 25 snapshot check

The nearest available 10-point pool snapshot is as of Oct. 25, six days after IRCC's Oct. 19 occupation/program table. I replayed
the sandbox to Oct. 19, applied the 28-group `occ_targets_oct19_cat2.json` composition reset, disabled the later inverse
`occ_delta` adjustment, advanced to Oct. 25, and compared the live simulated pool with `work/bt/snapshots_all.csv`. This was
repeated with seeds 3, 7, and 11. The pool total was 226,470-226,579 versus IRCC's 228,724; per-band MAE was 261-264 and
mean band MAPE 3.95%. The same residual shape appeared across seeds: the model was low through most 301-500 bands (including
351-400 by 718-784), high in 501-600 by 828-904, and low in 601+ by 281-331. Thus the aggregate pool did not reconcile closely
enough, even after using the Oct. 19 category composition.

This is diagnostic, not a clean historical performance estimate: the replay uses the later fixed `FINAL`/`config_AF9`
parameterization, although it does not absorb the Oct. 25 snapshot before scoring it. The Oct. 19 source is more granular than
the transformed replay input: it reports primary-NOC-by-program counts in 50-point ranges. The replay used
`occ_targets_oct19_cat2.json`, which maps those counts into category/occupation-tier groups rather than preserving each NOC as
its own target. The Oct. 25 snapshot supplies aggregate score bands, not NOC-by-10-point cells. Consequently, it can validate
the combined score distribution but cannot, by itself, localize a 10-point residual to one NOC or category; the Oct. 19
cross-tab does anchor the NOC/program composition at 50-point resolution. The model's Oct. 19 `occ_recon` changes category
labels while preserving each simulated score, rather than forcing official absolute counts in every 50-point range.

Existing later experiments provide additional, but mixed, constraints: a 24-group inverse adjustment fitted to Nov. 22 and
evaluated at Dec. 6 reduced band errors in some seeds, but worsened Nov. 22 in another seed; 833 post-reform mechanism
combinations had multiple similarly fitting explanations. For the whole-pool case, reweighting new candidates to the existing
pool's occupation mix worsened both snapshots and was rejected. These results argue against forcing all categories to match
both snapshots with unconstrained per-band edits.

PNP remains a separate latent process: nominees receive the additional 600 CRS points, and nomination timing, province,
occupation, and candidate eligibility are not observable in the aggregate pool table. The 601+ residual makes nomination and
high-score profile generation important diagnostics, but does not prove PNP is the sole cause. PNP should be modeled and
validated separately from category-based rounds.

### One-point historical analogue experiment

`python -m work.model_lab.analogue_walk_forward --output /path/to/analogue-report.json`
compares a research-only historical analogue with the previous-cutoff baseline, by category,
including exact, within-one and within-five counts. It uses earlier same-category transitions
and does not use the target draw's invitation count. It is not a synthetic-pool forecast.
On the explored 2026 sample it reached 14/68 within one point versus 13/68 for the baseline;
both reached 4/57 in 2025. These small, retrospective differences are not evidence of a
reliable improvement. Category and date are supplied, publication vintages are unverified,
and the period has already been examined. A point-in-time audit and untouched future
evaluation are required before considering any production change.

The recurring draw and expert-committee research reports also include within-one cutoff
counts overall and by category. Divide by the accompanying sample size; individual experts
may have smaller samples. Committee counts use unrounded research estimates, which may
differ from published integer forecasts.

`python -m work.model_lab.hybrid_category_walk_forward --sandbox-report /path/to/seed-7.json
--output /path/to/hybrid-report.json` explores per-category selection among history, analogue,
committee and a regularized hybrid using the previous-size sandbox forecast. Challengers are
selected only when at least five paired earlier same-category predictions include more
within-one hits and no greater mean absolute error than the previous-cutoff baseline.
The report validates local outcomes, prior sizes and the input history hash; it does not
independently validate the saved sandbox forecasts or their later-tuned inputs. The gate and
models are exploratory, not a held-out result or a production routing change.

The sandbox replay records its eligible count at prediction time, before any same-day snapshot
reconciliation. The simulator otherwise returns the lowest eligible score (or zero) even when
the requested invitation count exceeds the simulated eligible pool. That value is not a valid
cutoff. The hybrid rejects reports without eligible counts and does not train or predict from
an infeasible previous-size scenario. Replay summaries compare all methods on rounds where
every scenario, including the realized size, fits; excluded counts are reported overall and
by category. Because this summary filter uses the realized size, it is diagnostic and may
select a biased subset. Raw replay rows retain the legacy values for diagnosis; check their
requested sizes against `eligible_count`. Separately, forward production simulation workers
omit unsupported CEC and French comparison sizes and fail if a scheduled draw or healthcare
scenario exceeds their eligible pool.

Before this feasibility guard, on the explored 2026 history, the selector reached 14–15/68 within one point across three
sandbox seeds versus 13/68 for the previous-cutoff baseline; French was 2/13 versus 1/13.
PNP ranged from 0–1/23 and its average error worsened in one seed. Rare categories generally
stayed on the baseline, and Military used history only because the sandbox excludes it.
Category and date are supplied, these periods have been examined repeatedly, and the seeds
are not independent draw outcomes. These results do not establish prospective improvement.

### PNP-specific size-history experiment

The recurring research cycle runs `python -m work.model_lab.pnp_walk_forward --output
/path/to/pnp-report.json`. It compares the previous PNP cutoff and mean of the last three
against a shrinkage-regression candidate using only earlier PNP size changes and cutoff
transitions. The target category and date are supplied, but its size and cutoff are not inputs.
On the explored history, the candidate reached 0/24 within one point in 2025 and 0/23 in
2026; its MAE was 42.8 and 33.3, versus 41.3 and 32.1 for the previous cutoff. These
retrospective results do not justify promotion. They are conditional, use unverified vintages,
and future paired evidence is needed.

The report also tests a research-only selector that chooses a shrinkage/window setting or the
last-three mean using up to 12 earlier rolling-origin validations. It falls back to the last cutoff
unless at least eight comparisons show a 5% MAE advantage. On the captured history its 2025 MAE
was 36.0 (1/24 within one), versus 41.3 for last and 32.8 for mean-three; in 2026 its MAE was
32.23 (0/23 within one), versus 32.13 for last and 33.09 for mean-three. The grid and thresholds
were explored retrospectively, the years are not locked holdouts, and source vintages remain
unverified. This does not justify a production change.

## Validation ladder

1. **Data integrity:** reconcile every round and available pool snapshot; assert no duplicate rounds, impossible dates, invalid
   cutoff/size values, or unexplained count differences.
2. **Point-in-time replay:** for each historical forecast origin, use only rounds, snapshots, rule versions, and external data
   actually available then. Timestamp snapshots by publication/availability, not just the period they describe.
3. **Nested rolling-origin selection:** choose transformations, hyperparameters, experts, and weights using inner chronological
   folds; score only the next unseen outer period. Never tune on the final period or select the winning model on the same scores
   used to report its accuracy.
4. **Locked temporal holdout:** keep the newest usable period untouched until candidate and gates are frozen. Report results by
   year, draw type, size band, pre/post policy regime, and forecast horizon. If a stratum is too small, say so instead of pooling
   it into a misleading headline.
5. **Simulation stability:** rerun stochastic methods with recorded independent seeds and compare both average forecast error and
   seed-to-seed variation. Reconcile simulated pool snapshots and round outcomes against IRCC facts independently of cutoff error.
6. **Scoring:** report MAE, RMSE, signed bias, absolute-error quantiles, error at actual invitation size, interval coverage and
   width, and Brier/log score for probabilities where outcomes exist. Compare contenders on the same rounds and show paired
   uncertainty; do not treat thousands of simulated candidates as thousands of independent real-world tests.
7. **Stress tests:** vary only evidence-supported uncertain inputs; test alternate timing, sizes, rule transitions, data gaps, and
   known model failure cases. Keep worst/best scenarios distinct from calibrated prediction intervals.
8. **Reproducibility:** a clean rerun must produce the same data manifest, fold boundaries, forecasts (within stated Monte Carlo
   tolerance), score tables, and report.

Promotion gate: a challenger is not a winner because of one draw or a smaller aggregate MAE alone. Require no leakage, factual
reconciliation, robust paired improvement on the locked temporal evaluation, acceptable bias and interval/probability calibration,
stability to seeds and defensible assumptions, and a human review of every failure case. If the evidence is insufficient or mixed,
keep the current production method and publish the uncertainty.

## Meeting format and outputs

For each model family, the evidence review records: what it predicts; what factual inputs it consumes and their release times;
what it estimates; where it performed and failed; its current validation strength; which lessons are transferable; and what test
could disprove the proposed improvement.

The lab's durable outputs should be:

- source/data manifest with hashes and known gaps;
- point-in-time expert forecasts and fold definitions;
- candidate and ablation results (including failed approaches);
- paired score/calibration/stress-test report;
- a separate promotion recommendation. Automatic method switching and rollback in `work/pipeline/method_selector.py` are paused: its retrospective comparisons use realized draw sizes and reconstructed model calls, not frozen prospective paired forecasts. Candidates remain informational until that evidence is available.

## Current status

- Kickoff inventory: recorded from checked-in evidence; automated by `audit.py`.
- External official-source sweep: pending because this environment could not resolve external hosts.
- Prototype tested: a past-only adaptive CEC blend of the 2026 pool-blind forecast and same-type last-cutoff baseline; implementation and focused leakage tests are in `cec_meta_blend.py` and `tests/cec_meta_blend_test.py`.
- Prototype result: **rejected**. On the 14 sequential test rounds after a 4-round weight-selection warm-up (2026-03-17 through 2026-10-15), the adaptive blend had MAE 2.64, versus 2.21 for naive and 3.93 for pool-blind. Bias was +0.07, -0.79, and +1.07 respectively. The candidate did not improve on its simple baseline.
- Replay source: `work/bt/backtest2026.py`, run in an isolated temporary directory against copies of `draws_all.csv` and `snapshots_all.csv`; it did not write into the repository or live forecast data. The source refits pool parameters from prior CEC rounds and uses the prior invitation size in pool-blind test predictions.
- Important limitation: this is a narrow 2026 CEC experiment, not the requested full strict validation. The inherited replay's fixed grid, feature assumptions, and historical snapshot-availability convention have not themselves been independently reselected/audited in nested folds. No locked-holdout pass, full type coverage, calibrated intervals, independent seeds, or new external-data incorporation has been completed. Do not treat this as a validated model or evidence to promote.
- Locked holdout and full strict evaluation: pending.
- Production models: unchanged.

## NOC-specific profile reconstruction: initial data audit

The next pool reconstruction must model candidate profiles rather than assigning a CRS score independently of age, education,
language, and work history. The checked-in source files support an initial audit, but not yet a defensible NOC-specific joint
probability model:

- `work/pipeline/noc_2021.json` lists 438 NOC 2021 codes with code, title, and TEER (48 TEER 0, 97 TEER 1, 161 TEER 2,
  66 TEER 3, 46 TEER 4, and 20 TEER 5), plus internal short-name hints. It does not contain official occupation-specific
  employment requirements.
- IRCC's checked-in Open Data files report occupation, age group, Canadian education, foreign education, and CRS score in
  separate tables. The age table is by invitation category, not by NOC. For 2025 and Jan-Sep 2026 invitees, age shares are
  19-29 / 30-39 / 40-64: CEC 59.9% / 36.9% / 3.2%; FSW 44.9% / 48.1% / 7.0%; PNP 37.7% / 42.6% / 19.7%.
  The occupation-by-program files do not join those attributes to an individual NOC or CRS band.
- The existing synthetic template generator (`work/sandbox/src/library.py`) draws age and education separately, then conditions
  profiles on CRS. Its active calibration (`calib_lib.py`, `library_w1.npz`, referenced by `config_AF9.json` and `config_BF9.json`)
  multiplies separate age and education factors to fit program-level margins. Score conditioning can induce associations, but
  the calibration does not estimate an age-by-education joint distribution or any such distribution by NOC. This leaves
  age-conditioned education attainment and occupation-specific profile likelihoods unresolved; multiplying observed margins
  as though they were a measured joint distribution would not resolve them.
- IRCC's Oct. 19 table (request RTS000000043447) supplies NOC × program × 50-point score-band counts, with cells rounded or suppressed as
  described above. It anchors those margins but does not identify a candidate's age, education, language, experience, or exact
  score within the band.

Modeling rules for the next stage:

1. Encode hard exclusions only from verified CRS arithmetic and applicable dated Express Entry program rules. A NOC's
   employment requirements describe the occupation; they are not automatically hard exclusions for every pool member.
2. Estimate soft profile likelihoods from joint, source-backed data where available. Do not manufacture a NOC × age × education
   joint table by multiplying separate margins. If only age-banded education data are available, preserve the bands and uncertainty.
3. Treat education/experience timelines (for example, a doctorate at age 24) as low-probability possibilities unless source data
   justify a structural impossibility. Do not remove a profile merely because it is uncommon.
4. Sample profiles conditional on program eligibility, NOC, published score band, and the CRS rules in force on the snapshot
   date; retain the resulting CRS components and likelihood weight for audit. Reconcile back to every published table without
   claiming that synthetic people are observed individuals.
5. Validate across independent pool snapshots and rounds, multiple seeds, and alternative defensible priors. Keep uncertainty
   from rounded/suppressed cells separate from profile-prior uncertainty.

The first local audit found no source-backed NOC-specific age/education prior. Attempts to retrieve Statistics Canada and IRCC
primary-source pages from this environment failed at DNS resolution. The later government-hosted requirements source below
adds occupational descriptions, not an empirical joint prior. Production remains unchanged.

The screening extract is generated by `work/model_lab/noc_eligibility.py` into `noc_eligibility.csv`. It records the local
TEER 0-3 screen, the repository's unverified 2026 occupation-point scenario, and the mirrored NOC employment requirements
described below. FST occupation eligibility and NOC-specific age/education priors remain unknown. The TEER screen and NOC
text are not findings that a person qualifies for any program. This inventory is not a simulator input.

### NOC employment requirements found in a government-hosted mirror

The [Government of British Columbia WorkBC repository](https://github.com/bcgov/workbc-ssot/blob/2f1ddf097fa0173258d058c4d70a0dcd9914d422/migration/data/NOC2021/noc_2021_version_1.0_-_elements.csv)
contains the English **NOC 2021 Version 1.0 elements** file. Retrieved December 12, its uncompressed SHA-256 is
`2757edfe6f659ac425846b2ede47adceef5f1bb6e7e666e0534aff62c1bd0274`. Its employment-requirement text covers 516 NOC unit
groups, including all 438 in the existing local inventory. A second public copy attributed to Statistics Canada contained
the same requirement entries for all 516 groups after whitespace normalization; the copies may share the same source, and
the direct Statistics Canada source remained inaccessible. Version 1.0 is not asserted to be the latest version.

The compressed source is `sources/noc_2021_v1_elements_bcgov.csv.gz`. Run `python -m work.model_lab.noc_requirements`
to verify its hash and regenerate `noc_2021_requirements.json`, then `python -m work.model_lab.noc_eligibility` to join
the requirements to the 438-code screening CSV. Source: Statistics Canada, National Occupational Classification 2021
Version 1.0, via the linked BC government mirror. Adapted from Statistics Canada; this does not constitute endorsement
by Statistics Canada. Source information remains subject to the
[Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence); the BC repository's Apache
licence does not replace the original data terms.

These are occupation descriptions, often conditional or phrased as usual requirements. They are not verified personal
qualifications, NOC-specific probability distributions, or a reason to eliminate every profile without a named credential.
No new NOC-by-age or NOC-by-education pool data were obtained. A WorkBC 2021 census file found in the same repository
describes British Columbia workers and regions, not the Express Entry pool; another education workbook describes typical
education under four-digit NOC codes, not measured candidate probabilities. Neither has been used to calibrate the pool.

### Further joint-data leads

The BC government's [data index](https://github.com/bcgov/lmo_alternative/blob/c50e3bf103bb3e2ae91602f00c6811d110a911e1/data_index/meta/2025_98100316.csv.yml)
identifies Statistics Canada census table [98-10-0316-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810031601)
as containing occupation, age, highest credential, admission category and immigration-period dimensions. Its
[analysis](https://github.com/bcgov/lmo_alternative/blob/c50e3bf103bb3e2ae91602f00c6811d110a911e1/05_adjust_supply.Rmd)
uses it for 2021 census immigrant occupational distributions. The index describes a 14.5 GB uncompressed CSV; only metadata,
not the actual counts, was accessible here. A related
[index](https://github.com/bcgov/lmo_alternative/blob/c50e3bf103bb3e2ae91602f00c6811d110a911e1/data_index/meta/2025_98100449.csv.yml)
identifies table 98-10-0449-01 as a NOC × age × education labour-force table. These are promising external-population
benchmarks, not measurements of the 2026 Express Entry pool. Do not use them as candidate probabilities without obtaining
the counts, checking suppression and population definitions, and testing selection and time differences.

`work/model_lab/profile_cohorts.py` exports joint cohorts from `library.npz` with the active `library_w1.npz` weights to the
gzip-compressed `profile_cohort_support.csv.gz`. Cohorts retain score band, age band, education, Canadian education, Canadian and foreign work
experience, first-language floor, spouse attributes, sibling points, and French points. It reports the pre-LMIF score basis and
separate hypothetical +20/+40/+70 LMIF cases for in-Canada profiles with at least one Canadian work year; those cases assume
the work is in the listed NOC and are not an NOC-specific eligibility finding. Abroad profiles do not receive these scenarios.
The output describes support in a finite, synthetic template library. A zero-weight or absent cohort is not proof of
impossibility, and a weighted share is not an empirically measured probability. These outputs are research diagnostics only.
This profile cross-tab is generic by stream class; it is not NOC-specific because the checked-in evidence does not join NOC to
candidate attributes. The separate NOC screening CSV must not be used to imply such a join.
Build it with `python -m work.model_lab.profile_cohorts`. The current generated extract contains 3,576,983 cohort rows. Its
95 populated class/scenario/score-band groups normalize to a calibrated within-group weight share of 1 (maximum numeric
deviation about 3e-13). A 5,000-profile exact CRS spot check in each of the four template classes matched the stored score
for all 20,000 checked profiles. These checks validate implementation consistency, not predictive accuracy or whether the
library priors match the real pool.

### Isolated grouped replay

`python -m work.model_lab.pool_replay --seeds 3 7 11 --write-candidates` runs the legacy simulator on isolated copies of its
inputs and writes research outputs under `work/model_lab/pool_replay_results/`. Each seed has a separate report and optional
synthetic-person file; the manifest records input hashes and limitations. The replay uses the 28-group October 19 derivative,
not the original NOC-by-program cells. Its final state is after the last replayed round on December 9, 2026, not an observed
current pool. NOC 2011 assignments, profiles, eligibility, and score adjustments are estimates; the simulator may force
adjustments to align with reported bands or cutoffs. Later-tuned settings make this a retrospective diagnostic, not independent
validation. It compares pool predictions on snapshot publication/event dates with counts from earlier as-of dates, so the
residuals also include intervening pool changes. PNP nominations remain modeled rather than known. The legacy engine includes
dated policy and points assumptions that have not been independently verified for this replay; treat them as model scenarios,
not established rules.

The first seed-7 run produced 230,035 synthetic profiles after December 9. Predicted versus reported snapshot totals were
226,780 versus 228,724 for October 25, 235,161 versus 238,692 for November 22, and 236,101 versus 235,802 for December 6
(predictions were made one day later in each case). Across seeds 3, 7, and 11, final pool totals were 229,990-230,035 and
mean absolute errors across score bands were 260-265, 360-381, and 183-194 for the three snapshots respectively. The
December 7 PNP predicted cutoff exceeded the observed cutoff by 214-237 points. These are three runs of the same model,
not an uncertainty interval; the error and low simulated post-round nominee counts indicate that PNP is not reliably
reconstructed. These results do not establish the true pool composition.

The replay now also records a prediction on each snapshot's **as-of date**, before its counts are incorporated, as well as the
separate publication-date pre- and post-reconciliation counts. The post-reconciliation fit is a forced correction, not
predictive accuracy. Sampling an extra as-of checkpoint splits an engine advance interval, changing random draws, so these runs
must not be treated as identical to the earlier publication-date-only runs. The simulator still incorporates a snapshot at
publication, not on its earlier as-of date. Settings and input data were tuned using later information; none of the resulting
metrics is a strict, clean historical holdout.

The `baseline` scenario above is compared with `--scenario post_inflow`, a previously documented setting that enables
post-reform inflow learning at rate 0.5. Both are model assumptions, not facts about arrivals. To reproduce the paired
comparison, run each scenario with `--seeds 3 7 11` in separate `--output-dir` directories, then run
`python -m work.model_lab.compare_replays --baseline BASELINE_DIR --post-inflow POST_DIR --rounds work/ee_model/data/ircc_rounds.csv --output COMPARISON.json`.
The comparison reports date-aligned band errors, post-correction residuals, category-specific cutoff errors, and a past-only
previous-PNP-cutoff baseline. Its sample is too small to select an objectively best scenario or calculate a reliable interval.
The optional synthetic individual export includes the engine's CRS input components and modeled additions for audit; these
attributes and any postulated points are not observed individual facts.

The paired as-of runs are recorded in `reconciliation_comparison.json`. Mean absolute error across the 15 published score
bands was 262.8 (October 25), 400.0 (November 22), and 191.2 (December 6) for the baseline, versus 262.8, 400.0, and 200.3
for post-inflow. Each run was forced to zero aggregate band residual at publication; that should not be confused with the
as-of prediction errors. Across three PNP rounds, mean absolute cutoff error averaged over seeds was 104.9 for the baseline
and 106.2 for post-inflow, compared with 38.0 for the previous PNP cutoff. The baseline was retained for this research
export because the alternative did not improve the later snapshot in this comparison; this is not evidence that the baseline
is globally optimal or that it reconstructs individual NOCs. No production model was changed.

### Retrospective reconstruction through December 12

`python -m work.model_lab.reconstruct_pool --seed 7 --end 2026-12-12` moves the October 25, November 22, and December 6
snapshot reconciliations to their as-of dates and simulates forward through the checked-in rounds. This is a retrospective
reconstruction: it applies snapshot counts before their publication, and the simulator can also adjust eligibility and scores
to assimilate published draw cutoffs. Neither the fitted bands nor the resulting implied cutoffs are independent predictions.
The locally available round history ends on December 9; the model advances December 10-12 assuming no additional draws in that
input. External source access failed, so absence of later draws has not been verified.

The seed-7 run matched all 15 reported aggregate bands after each correction: October 25 total 228,724, November 22 238,692,
and December 6 235,802. Before correction, mean absolute band errors were 263.6, 357.3, and 180.1 respectively. The
December 6 synthetic individual snapshot and the December 12 projection are saved in `reconstruction/`, alongside the report
and hashed-input manifest. The December 12 projection contains 231,814 synthetic individuals, not an observed pool count.
Scores in both saved individual files were recomputed from all exported simulator components and matched the stored values;
this checks internal arithmetic, not whether the assumptions or individual profiles are true. Matching the aggregate bands
does not identify the original NOC 2021/program cells, the people in the real pool, or the correct dynamics between snapshots.

### External round-data cross-check, December 12

Direct access to Canada.ca, Open Canada, and Statistics Canada failed at DNS resolution. Two public GitHub mirrors were
accessible, but neither substitutes for verifying the original IRCC feed:

- The [raw-feed mirror](https://github.com/RB9744/express-entry-draws/blob/b86f0f6ecdc081fd52f03bf2eea76db456b8cb76/data/ircc_rounds_raw.json)
  identifies its input as IRCC's rounds feed and was committed December 10. Its retrieved file SHA-256 is
  `ded77ecb3e02d712819972fb12d07e0e159935426a7ace0cb25c79a228afca78`. Its publisher requests attribution to
  [CRS Calculators](https://crscalculators.com/) under CC BY 4.0.
- A [second mirror](https://github.com/toolpacklabs/crs-data/blob/b002c4f75cbbf0e961ae214f947d86b5751c0f33/data/meta.json)
  records an HTTP refresh on December 11 at 13:13 UTC, identifies round 458 as latest, and reports SHA-256
  `bbc15e2a7040485df1afd8b9db48912acbfb08a1a219fa5bb030ece4f2804c0f` for its rounds file; the retrieved file matched.

Retrieved December 12, these mirrors agreed with each other and the local round data for rounds 451-458 on dates, names,
invitation counts, and cutoffs. The raw-feed mirror also agreed with the local file on all 15 modeled score bands and
snapshot as-of dates for those eight rounds. Both mirrors say they use the same IRCC feed, so agreement is not independent
confirmation of the underlying source. Neither establishes whether a new draw occurred after the December 11 refresh.
No new NOC-by-individual evidence or verified policy changes were obtained or incorporated.

### Daily no-draw timing challenger

`work/model_lab/daily_timing.py` tests a daily timing challenger against a simpler weekday-only baseline. The challenger
conditions on the number of days since the last draw and shrinks sparse gap/weekday observations toward the weekday rate.
Both methods train only on earlier calendar days; probabilities for individual categories are reported conditional on
at least one draw and as unconditional daily probabilities. Several categories can occur on the same day, so conditional
category probabilities need not sum to one. The gap buckets and shrinkage strengths are model assumptions.

The script requires an explicitly supplied `--confirmed-through` date and `--evidence` describing the source and retrieval
time for the assumed complete history; it does not verify that assertion or silently treat an unavailable feed as no draw.
`daily_timing_illustration_2026-12-10.json` is a **stale retrospective illustration**, not a current forecast. It assumes
the second public mirror's reported December 11 HTTP refresh contained complete data through December 10, which could
not be independently checked from IRCC. In the 2026 walk-forward diagnostic through December 10, the any-draw daily Brier
score was 0.108 for the challenger versus 0.142 for the weekday baseline across 344 days and 70 draw days; PNP scores were
0.032 versus 0.045 across 23 PNP days. These are exploratory retrospective results, not a locked holdout, an assurance of
calibration, or evidence that probabilities for sparse categories are reliable.

This tests only missed-draw timing. A future daily timing model must also detect new and revised draws, snapshots, verified
policy changes, input freshness, and model errors; it must retain source timestamps and assumptions and must not automatically
change production forecasts. The nightly research cycle at 21:00 Toronto time is separate and runs research-only analyses.

### Research evidence change monitor

`python -m work.model_lab.source_monitor` checks a small, explicitly incomplete set of official IRCC and Statistics Canada
sources: draws and pool distributions, federal immigration news and selected rules, Ontario nominee pages, NOC classification,
candidate age, education, CRS-score and occupation CSVs plus catalog metadata, the first page of the English, French and
IRCC-filtered completed ATI request indexes, IRCC's completed-requests landing page, and selected census data.
Candidate attributes are not an active-pool census; consult the catalog and source documentation for the exact population,
vintage, rounding and suppression. Capturing the index is not a complete ATI search and does not request records.
For a single captured observation, `python -m work.model_lab.candidate_age_evidence --source-dir /path/to/capture
--age-sha256 EXPECTED_SHA256 --output /path/to/new-report.json` verifies the observation files and summarizes
reported year/category/age cells. Suppressed and missing cells are not imputed; numeric sums are not national
totals. The year represented is not proof of when that particular data vintage was available; prospective
evaluations must not use later revisions as if they were known earlier. The summary is research-only and
does not change model inputs or authorize promotion.
`python -m work.model_lab.candidate_attribute_evidence --source-dir /path/to/capture --source-id SOURCE_ID
--sha256 EXPECTED_SHA256 --output /path/to/new-report.json` similarly summarizes a single captured education,
score or program-specific occupation CSV. Each group lists its reported regions, numeric and suppressed cell
counts, numeric-only sum and bounds for reported cells; missing regions are not treated as zeros. Bounds
incorporate suppression and nearest-five integer rounding, not uncertainty from missing rows. Source IDs
are listed by `--help`; use the recorded capture hash as `EXPECTED_SHA256`. No shares or calibration inputs
are inferred, and different groups' regions may not be comparable.
The research cycle now runs the age, education, score and occupation summaries directly against the verified
content-addressed captures. Its `candidate_attributes.json` records each source's analysis artifact and hash,
or an explicit unavailable/blocked status, and is included with the cycle report. Missing sources make this
stage degraded; malformed captures or failed analyses fail it. These summaries remain research-only and are
not consumed by the production machine.
The category method registry currently labels and evaluates the existing hard-coded forecast routes; changing a
registry entry alone does not switch the forecasting implementation. The site exporter rejects registry changes
that do not match those routes. A real category promotion and rollback mechanism still requires an implemented
switching path and independently verified evaluation.
It records UTC retrieval times, SHA-256 hashes and content-addressed copies of successful responses in
`source_monitor/`. On later runs it flags byte-level changes, which may be unrelated to substantive policy or data changes.
The first successful retrieval is a baseline, not evidence that a source is current or complete. No model or forecast is
updated automatically. For the rounds feed, the report also lists added, removed and revised round records, changed
field names, and the latest reported draw and snapshot dates. This is a comparison of feed records, not independent
verification that the feed is complete.

Failed, malformed, oversized, or unavailable responses are reported as unavailable and do not replace the last successful
hash. The command exits nonzero if any check fails; a failed check never proves that no draw, policy change, or other event
occurred. Reports list major coverage gaps, including provincial and territorial sources and many federal rules. Census
tables describe census populations, not the current Express Entry pool. Inspect the saved responses and original sources
before interpreting changes; publication and effective dates are not automatically extracted or validated. The optional
`--state-dir` selects a different output directory. No scheduler is installed by this command.

The initial check in this environment could not retrieve any of the original seven sources, so no successful baseline or newly
verified facts were obtained. The latest report records the individual errors. The Ontario 2026 updates URL is year-specific
and will need review for a new year; it is not automatically replaced.

### Additional public-source leads, December 12

The unofficial [Canada Immigration Tracker](https://github.com/imran-ahmed377/ca-immigration-dashboard) reports successful
fetches at 03:29 UTC on December 12 from IRCC's rounds feed, federal news, and three federal/Ontario pages. Its
[scheduled run](https://github.com/imran-ahmed377/ca-immigration-dashboard/actions/runs/48925367447) completed successfully;
the published [metadata](https://github.com/imran-ahmed377/ca-immigration-dashboard/blob/750a58f3b770d2e82087451248962c5bcff1a901/site/data/meta.json),
[rounds](https://github.com/imran-ahmed377/ca-immigration-dashboard/blob/750a58f3b770d2e82087451248962c5bcff1a901/site/data/draws.json),
[news](https://github.com/imran-ahmed377/ca-immigration-dashboard/blob/750a58f3b770d2e82087451248962c5bcff1a901/site/data/news.json),
and [page watches](https://github.com/imran-ahmed377/ca-immigration-dashboard/blob/750a58f3b770d2e82087451248962c5bcff1a901/site/data/watches.json)
are pinned to commit `750a58f3b770d2e82087451248962c5bcff1a901`. Its reported latest round is 458 on December 9, and local
rounds 451–458 agree on date, name, invitations and cutoff. This is a later third-party report of the same upstream IRCC feed,
not independent verification of IRCC or a guarantee of completeness after 03:29 UTC.

The news mirror includes an October 16 IRCC news item announcing proposed changes effective November 3 concerning high-wage
occupations and job offers. The Ontario page snippets mention a workforce priority stream. These are leads for reviewing the
full official text, dates, eligibility and implementation, not verified justification for applying the sandbox's existing
November policy assumptions. The tracker reports its three watched pages unchanged in that run; this does not establish
that broader federal or provincial policy was unchanged.

A [second independent news archive](https://github.com/Zoeypish/iran-canada-immigration/blob/98fa1d49cb92d92f758e15e266c4784fbe7317b1/data/news/ircc.json)
reports fetching the same IRCC news feed at 04:24 UTC and contains the same October 16 item's English summary. This is another
copy of the same upstream item, not independent confirmation of the underlying rules. An
[unofficial calculator](https://github.com/stevenleung2018/crs_calculator/blob/9efb4d5cc76a338f75a6847f51018ab87df0b871/src/crs_calculator/app/policy.md)
describes the November factor as the higher of eligible experience plus occupation points or qualifying offer points; it
cites official CRS pages but does not itself verify their present content. The sandbox assigns synthetic incremental offer
points and should not be assumed to implement that candidate-level rule exactly. This potential discrepancy and its pool
impact remain unquantified pending a full official-rule audit; existing reconstructed individual scores are scenario outputs,
not validated official CRS calculations.

A separate public [candidate-data dictionary](https://github.com/NovaHB/ircc-immigration-pipeline/blob/main/PhaseA_Candidates_Data_Dictionary.md)
describes IRCC workbooks by program and occupation, intended province, and invitation score through May 2026. Its reported
population is candidates who were invited **and subsequently applied**, not everyone invited or everyone in the pool. It
reports annual and partial-year counts with suppression and rounding. Those original workbooks were not retrieved or
independently audited, so the dictionary is a data lead, not a basis for synthetic pool proportions.

### Research scoring correction

The November labour-market scoring needs a choice between qualifying Canadian work (work-length points plus a qualifying
occupation component) and a qualifying high-wage offer; both alternatives should not simply be added. An
[archived third-party reading of IRCC's CRS page](https://github.com/expat-ready/xpatready/blob/55d3215e11bdf21c5468e8bedc6a3ac1589ce733/ai-workers/problem-1-pathway-setup-and-form-filling/product/screens/AS-1c/sources-2026-12-04.md)
records the work-or-offer rule. Separate unofficial calculator transcriptions describe selecting the higher alternative.
The [official CRS page](https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/check-score/crs-criteria.html)
could not be accessed directly here, and the archive itself notes ambiguity in the excerpt. Treat the precise interpretation
as a source-backed research challenger, pending direct official verification.

The legacy sandbox samples fixed **incremental** offer points for in-Canada profiles, which can remain added even when their
work points change. The challenger samples a full synthetic offer value and recalculates the larger work-or-offer alternative
on each score. Its domestic offer values use the sandbox's existing abroad-offer distribution as an explicit *scenario prior*,
not observed offer data. NOC 2011 occupation mappings, occupation eligibility, job offers, and all individual profiles
remain estimates; this is not an official individual CRS calculator. Existing legacy results are preserved.

The challenger also caps additional factors at 600 when a synthetic candidate has a nomination; it updates the simulator's
nomination-dependent relabeling and cutoff-reconciliation calculations to use the actual incremental nomination gain.
The cap is enabled in the production replay defaults as a scoring correction. The explicitly named legacy
reconstruction still disables it for comparison with the earlier scenario. The simulator's November
labour-market and offer assumptions remain unverified and are not corrected by this cap.

Run the retrospective corrected-scoring scenario separately with:
`python -m work.model_lab.reconstruct_pool --seed 7 --end 2026-12-12 --lmi-challenger --output-dir work/model_lab/reconstruction_lmi_capped`.
Its saved individual records distinguish the synthetic full offer value from the credited incremental offer points. Like the
legacy reconstruction, it forces published aggregate bands, uses retrospective information, and is not an independent
forecast or validation of individual scores. Scenario comparison is not a controlled causal estimate: scoring changes can
also change random trajectories and subsequent reconciliation.

The earlier seed-7 **uncapped** challenger reconstruction in `reconstruction_lmi/` contains 235,802 synthetic profiles at the December 6
reconciled snapshot and 231,644 in the December 12 projection. All 15 published bands match after the December 6 forced
correction; before correction, mean absolute band error was 176.8 versus 180.1 for the legacy run. On November 22 it was
420.1 versus 357.3. The retrospective implied PNP cutoff for round 457 was 805 versus the published 688 (legacy: 761);
this single scenario does not establish improved predictive accuracy. Both exports were checked for internal arithmetic
and for choosing the larger simulated work-or-offer value. These checks do not verify hidden personal attributes,
occupation tiers, eligibility, or the official rule interpretation.

In that earlier uncapped scenario, seeds 3, 7 and 11 produced December 12 projections of 231,653, 231,644 and 231,593 respectively; all three were forced to
the published December 6 total. Their pre-correction December 6 mean absolute band errors were 203.2, 176.8 and 183.3.
Round 457's retrospective implied PNP cutoffs were 781, 805 and 796 against 688, reinforcing that PNP remains unreliable.
All six December 6/12 exports were checked for internal score and work-or-offer arithmetic, not factual accuracy.

The legacy CRS implementation adds 600 nomination points on top of Canadian education, French and sibling additional points,
rather than respecting the 600-point additional-factor cap. The production replay now applies that cap for
nominees' modeled education, French and sibling additional points. IRCC describes a maximum of
[600 additional points](https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/eligibility/criteria-comprehensive-ranking-system/.html).
This correction does not validate the modeled November policy or hidden profile attributes. The earlier uncapped challenger does not fix that defect: in its
December 6 seed-7 export, 365 of 608 synthetic nominees have another positive additional factor. Use the separately
generated capped challenger for analyses involving nominees; neither scenario makes the synthetic attributes factual.

Snapshot reconciliation now selects people by their actual simulated score when reducing the 601+ band,
and only nominates lower-band people who would move into it when increasing that band. This avoids
assuming that everyone scoring 601+ is nominated. Reconciliation imposes published aggregate counts;
it does not establish individual scores or eligibility, and can still fail if suitable candidates are unavailable.

The capped challenger in `reconstruction_lmi_capped/` produces December 12 synthetic populations of 231,544, 231,498 and
231,645 for seeds 3, 7 and 11. All three are forced to the December 6 published total of 235,802; their pre-correction mean
absolute band errors are 177.7, 200.5 and 191.9. Their retrospective implied PNP cutoffs for round 457 are 764, 800 and 737
against 688, so these changes do not resolve PNP prediction error. All six December 6/12 exports were independently checked
for internal score arithmetic, simulated work-or-offer selection and the 600-point additional-factor cap; other assumptions
and data limitations remain.

### Cutoff and invitation-size comparison

`python -m work.model_lab.backtest_reconstruction` compares the eight local rounds 451–458 with the three capped-challenger
replays and saves `reconstruction_lmi_capped/backtest.json`. For cutoffs, it computes each round's average absolute error
across seeds, then averages across rounds. The retrospective replay's overall cutoff MAE is 39.8 CRS points; the previous
same-type cutoff baseline is 30.3. For the three PNP rounds, those values are 99.0 and 38.0 respectively. These replay
scores use the actual draw size, later-tuned settings and snapshots applied before publication: they are **not a valid
out-of-sample cutoff backtest**. The baseline uses the last strictly earlier same-type round and does not adjust for size.

The pool replay does not predict invitation counts: the actual count is supplied to `pool.predict`. A separately tested
past-only baseline predicts each draw's size as the preceding same-type round's size; its MAE is 1,384.9 invitations across
the same eight rounds (PNP 843 across three). These are baseline errors, not the pool model's draw-size accuracy. Draw type
is supplied from the observed outcome, so this is conditional on knowing the category, not an end-to-end forecast. Eight
rounds are too few to establish accuracy or uncertainty, and same-day prior draws are conservatively excluded. The inputs
are the locally checked-in history, whose current completeness has not been independently verified.

### Walk-forward draw-size and cutoff benchmarks

`python -m work.model_lab.walk_forward_draws` writes `walk_forward_draws.json`, including every evaluated round, input hash,
predictions, errors, method choice, interval, exclusions and yearly/category summaries. For each realized draw type, the
benchmark predicts size and cutoff using only strictly earlier same-type rounds. It compares last value, median of the last
three or five, and mean of the last three. The adaptive method selects among these using the previous ten same-type
out-of-sample absolute errors, defaulting to last value until five comparisons exist. Cutoff predictions do **not** use
the target draw's actual invitation count. Types with no earlier same-type round are excluded; multiple same-type draws on
the same day fail closed because their publication order is unknown.

For 2026 through the locally recorded December 9 round, 67 of 70 rounds were eligible; first-ever Physicians,
SeniorManagers and Military draws were excluded. The last-value baseline's cutoff MAE is 19.0 points and draw-size MAE
690 invitations; the adaptive method's values are 19.2 points and 714.6 invitations. Across 23 PNP rounds, adaptive
cutoff MAE is 33.9 versus 32.1 for last value, while adaptive size MAE is 170.7 versus 221.6. Category-specific comparisons
have small and unequal samples, and no method is demonstrated best on future rounds. Looking at 2026 results to select a
method would contaminate that evaluation; keep both benchmarks in research.

The adaptive benchmark also emits 80%-nominal empirical intervals when at least ten past same-type adaptive errors are
available. In 2026, 53 of 58 size intervals and 52 of 58 cutoff intervals covered their outcomes, with mean widths 3,191
invitations and 88.6 CRS points. These are historical observed coverages, not guarantees; residuals may not be exchangeable
under changing policy, and many rare types have no intervals. This benchmark assumes the realized category is known, but
does not predict whether, when or which draw occurs. It does not evaluate the synthetic pool: that model's fixed parameters
and inputs incorporate later observations. Historical revisions and exact release timestamps are not independently archived,
and IRCC could not be contacted directly. A third-party tracker reported its latest feed refresh at 03:29 UTC December 12,
with round 458 latest; it does not establish completeness after that time.

### Research expert committee and CEC pool challenger

`python -m work.model_lab.expert_meeting` writes a shared, per-draw ledger of history-based cutoff
experts. Their weights are derived from prior same-type forecast errors, not the target outcome;
the realized category and date are assumed, and the previous same-type invitation count is used
instead of the target size. For 67 eligible 2026 rounds, cutoff MAE was 17.39 versus 19.01 for
the previous-cutoff baseline. This exploratory result is not evidence of a stable future advantage.

An older CEC pool backtest guessed that snapshots were published on the first subsequent draw date.
That guess makes its two April 14 and May 27 inputs unsafe: those snapshots first appear in local
round records on the respective target dates, not on the previously guessed dates. Their actual
release dates have not been independently established, so this is a timing risk, not proof of
their exact publication time. Other historical pool scripts also use guessed dates and their results
should not be presented as clean point-in-time evaluations.

`python -m work.model_lab.rebuild_pool_walkforward` rebuilds temporary pool inputs from the first
local round associated with each snapshot and only permits that snapshot for targets on a strictly
later date. It checks band totals and saves the legacy CEC pool's scenario predictions separately
in `cec_pool_walkforward.json`. This gate does not prove availability or vintage: the local file
may include retrospective revisions, and even includes an out-of-scope 2022 record whose snapshot
as-of date is after its round date. Exact release times and original archived data remain unverified.
The benchmark's realized-size `pool_known` is diagnostic only; `pool_blind` uses the previous
same-type size.

`python -m work.model_lab.cec_expert_committee` adds `pool_blind` to a research-only shared ledger,
checks matching outcomes and assumed sizes, gates snapshot dates, and updates weights using earlier
CEC errors only. `cec_expert_committee.json` records per-expert forecasts, weights, a matched-warmup
no-pool ablation and source hashes. Across all 19 locally recorded CEC draws in 2026, MAE was 3.63
for last cutoff, 4.95 for the pool alone, 3.01 for the matched history-only committee, and 3.23
with the pool expert. After five prior CEC comparisons (14 draws), those figures were 4.36, 5.93,
3.52 and 3.81 respectively. The pool did not improve this matched comparison and is not promoted.
The legacy pool's constants and expert designs were developed retrospectively, and the pool does
not implement a verified November 2026 CRS rescore. Neither this model nor the reconstructed
individual pool is independently validated by these results.

These are manually run experiments, not continuously communicating production models. There is no
active background automation; outcome-conditioned tests do not forecast draw occurrence or
category. None of the observed errors or empirical intervals guarantees future accuracy.

### All-category collaboration and aggregate pool evaluation

`python -m work.model_lab.collaborative_walk_forward` produces a research ledger for every draw
type with earlier same-type history. Size experts select a prediction using earlier same-type
errors; cutoff experts then use that prediction rather than the realized invitation count.
The output compares that shared-size committee against the identical committee using the previous
size, and against another committee that also includes a pool-band challenger. Each committee
learns weights from its own prior same-type forecast errors. Outcomes from the target day are
withheld until all of that day's predictions are made.

An additional committee incorporates the separately rebuilt blind CEC pool forecast when available;
that expert uses the previous CEC size rather than the shared-size forecast, and abstains for other
categories and dates without a CEC replay. Its report must match the input history, simulator-script
hash, actual outcome and previous-size assumption, and its snapshot must be associated with an
earlier round. Regenerate `cec_pool_walkforward.json` first if its inputs change. The experimental
shared-all committee had 17.37 cutoff MAE across the same 67 rounds, worse than shared-size alone.

The pool challenger learns a shrinkage-limited relationship between the change in the aggregate
CRS band containing the previous cutoff and prior same-type cutoff changes. Its signal is not a
category-specific pool, and its coefficient, clipping and training thresholds are research
assumptions. Only snapshots whose first associated local round precedes the target are used; this
is a conservative proxy, not verified historical publication or vintage. The synthetic individual
pool is not fitted or corrected by this experiment. A first-ever category has no same-type
baseline and is explicitly excluded.

On 67 eligible 2026 rounds, mean absolute cutoff error was 19.01 CRS points for repeating the last
cutoff, 17.39 for the last-size committee, 16.56 when sharing the selected size prediction, and
17.33 when also adding the pool-band expert. Size MAE was 690 invitations for previous size versus
715 for the selected size expert. PNP's shared-size cutoff MAE was 28.95 versus 30.95 for the
last-size committee, while the pool-enhanced committee's was 30.61. Other category results, expert
predictions, weights and first-of-type exclusions are in `collaborative_walk_forward.json`.
Healthcare had only three evaluated draws, and three first-of-type 2026 draws were excluded.
These are exploratory, category-conditional results, not evidence that an automatically selected
production method will outperform.

`python -m work.model_lab.pool_band_walk_forward` separately predicts all 15 observed aggregate
pool bands, without reconciling predictions to the target snapshot. It compares repeating the last
available snapshot against a linear trend and a per-band selector trained on earlier available
errors. The target as-of date is supplied retrospectively; only snapshots whose first associated
round precedes that as-of date can be inputs. On 23 snapshots in 2026, mean absolute error per
band was 465 candidates for the last snapshot and 468 for the selector; total-pool MAE was 2,301
and 2,241 respectively. The selector's small total improvement did not improve band accuracy and
does not validate synthetic individuals, hidden categories, future data revisions or future
accuracy. Neither this experiment nor the category committee updates production automatically.

### Research-cycle coordinator

`python -m work.model_lab.research_cycle` runs official source checks, draw-size and cutoff
benchmarks, the history-expert meeting, aggregate pool-band tests, the isolated CEC pool replay,
and the all-category collaboration in sequence. Each run writes an independent directory under
`work/model_lab/cycles/`, including logs, input hashes, generated ledgers, a status report and
review findings. Source state and content hashes are preserved in `source_monitor/`; the
coordinator serializes its own source checks, but other direct source-monitor invocations do not
participate in that lock. A failed stage is recorded; its dependent collaboration is blocked.
The history file and research code are hashed before and after the cycle; changed inputs fail the run.

Use `--reconstruct-as-of YYYY-MM-DD` to add one retrospective synthetic-pool reconstruction
(default seed 7; override with `--seed` or repeat `--extra-seed` for additional sequential runs).
This is not a forecast and assimilates snapshots on their as-of dates.
Use `--confirmed-through YYYY-MM-DD --evidence "source and retrieval time"` to add the
timing experiment only when there is separate evidence that the draw history is complete through
that date. Completeness is a supplied assertion, not automatically verified. `--offline` skips
official checks and records that evidence gap.

The coordinator exits 0 for a fully completed cycle, 2 when checks or optional stages were skipped
or official sources unavailable, and 1 when a required stage fails or is blocked. In particular,
the default cycle is incomplete without separately supplied timing evidence and a requested
reconstruction. Source changes, category regressions and pool tradeoffs become review findings,
not automatic code or model updates. It does not retrieve every relevant source, ingest updated
draws, autonomously develop new models, or start a scheduler. Production changes require review.

Source checks preserve timestamped observation reports alongside content-hashed source bytes.
The `snapshot_vintage` stage checks whether each pool-band forecast input matches a captured
official feed before midnight UTC on the target date. Missing evidence degrades the cycle; it is
not proof that the data was unavailable. The observation time relies on the local clock, is not
a signed timestamp or proof of first publication, and only checks input bands, not all training
data vintages. Inputs are classified by whether the latest prior capture matches, differs, was
captured only later, or was not observed. Later prior revisions and conflicting simultaneous
captures prevent an earlier matching version from being treated as verified. In the Dec 15
audit, no target had all inputs verified: 107 input instances matched only the later capture.
Future checks can collect evidence prospectively.
The pool-band report also breaks down unreconciled MAE and signed bias by score band.

For a separate secondary comparison, clone `https://github.com/amithkk/express-entry-flat.git`
without running its code and pass the clone to `research_cycle.py --third-party-archive /path/to/clone`,
or run `python -m work.model_lab.third_party_vintage_audit --archive /path/to/clone --pool-report /path/to/pool_bands.json --output /path/to/report.json`.
The audit chooses the most recent commit strictly before midnight UTC on each target date,
verifies each Git blob and records its SHA-256, then compares local input bands against that version.
The mirror's workflow extracts the `rounds` array from the attributed IRCC feed, so these are
transformed third-party copies, not raw official responses. Commit times are unsigned claims;
the comparison does not establish IRCC publication time or verify training outcomes. It never
satisfies the separate official-vintage gate.

On the December 12 research cycle, the audit read 51 distinct versions and matched all 105
input-snapshot references across 53 targets; each version had one invalid historical feed row
excluded. This is corroboration of those input counts, not proof of full point-in-time validity.
GitHub availability, repository history and the local clone can change; retain report hashes.

`.github/workflows/research-source-check.yml` is a **manual-only**, read-only GitHub Actions
capture on a network-enabled runner. It checks both the earlier rounds URL and the alternate
`ee_rounds_123_en.json` URL already used by the production machine. Each run uploads the raw
bytes and observation reports even if a source fails; the run remains failed when any check fails.
It runs only when manually dispatched and does not enable continuous monitoring or change production.
The monitor uses the production feed's declared user agent and retries a transient network failure once;
it does not retry or bypass an HTTP access denial. These changes do not guarantee reachability.
If GitHub's runner cannot reach IRCC, run the same monitor from an authorized network or a properly
configured self-hosted runner, and import the captured bytes and reports using the same procedure.
Never substitute a third-party mirror for an official capture or work around access controls.
GitHub artifact retention is finite;
download and preserve captures before expiry. After downloading an artifact directory, run
`python -m work.model_lab.source_evidence_import --input-dir /path/to/download --state-dir work/model_lab/source_monitor`
to verify and merge its reports and hashed bytes without overwriting existing evidence.
Add `--restore-monitor-state` to use the newest imported captures as change-detection baselines
for subsequent source checks in that state directory; older imports cannot replace newer baselines.
Each standalone runner capture starts fresh, so cross-run change detection requires retaining and
restoring the earlier state or comparing imported observations.
These hashes and local timestamps detect inconsistencies but do not independently authenticate
who supplied the files or prove when IRCC first published the data.

The production machine can also preserve the exact official feed bytes from its existing direct fetch,
avoiding a second request. The research cycle runs nightly at 21:00 Toronto time and can also be manually dispatched;
it does not alter production forecasts or promote models. The separate source-check workflow remains manually dispatched.
Both workflows archive verified source observations and bytes to a configured private S3-compatible bucket,
with a download-and-hash check after upload. Artifacts remain a short-lived backup; bucket credentials,
versioning and retention must be configured separately. An absent direct response or an access denial
is still an evidence gap, not an official capture.

`python -m work.model_lab.scenario_comparison --scenario earlier=work/model_lab/reconstruction
--scenario challenger=work/model_lab/reconstruction_lmi_capped --baseline earlier --output /path/to/report.json`
compares paired synthetic candidates by score band and category proxy, checking candidate exports and recording
input, policy and code hashes. It reports modeled scenario differences rather than observed pool counts,
probability intervals, or bounds on total missing-data uncertainty. Different scenarios can also differ in
code and other assumptions; one matched seed does not measure reliability.

The `integration_audit` stage checks that the independently produced draw, expert, collaboration
and advancement ledgers agree on their samples, actual outcomes, assumed sizes and shared
predictions. It verifies source hashes, aggregate snapshot inputs and reconciliation arithmetic.
For each requested reconstruction, it also checks every exported synthetic candidate's CRS band,
nomination cap and modeled work-or-offer arithmetic. These checks are internal consistency checks,
not independent validation of synthetic individuals, factual policy interpretations or accuracy.

The `category_reliability` stage evaluates cutoff and invitation-count intervals separately for
each category around the guarded selector's predictions. It uses only earlier same-category
selected-forecast errors, withholding every target-day outcome. Its 90% empirical residual rank
requires at least nine earlier errors; otherwise it abstains. The report includes category-level
point error, interval count, observed coverage and width. It is not a guaranteed 90% interval:
draw policies and residual distributions can change, and saved expert predictions have not been
independently verified against historical publication vintages.

On the existing 2026 walk-forward sample, 58 of 67 eligible draws had intervals; cutoff coverage
was 58/58 and invitation-count coverage 54/58. Their average widths were approximately 145 CRS
points and 4,996 invitations, respectively. PNP invitation-count coverage was 20/23. These wide,
retrospective intervals and small category samples do not demonstrate useful future calibration.
The stage evaluates uncertainty around existing point forecasts; it does not claim to improve their
accuracy or resolve the shared-size regression.

The research-only `size_challenger` corrects the shared draw-size forecast by the median of earlier
same-category residuals, and selects it only when its earlier category errors beat the previous
draw-size baseline. On the same 67 eligible 2026 draws, the selector's size MAE was 679 versus
690 invitations for the baseline; it selected the correction on ten PNP draws, with PNP MAE 189
versus 222. The unselected corrected candidate had overall MAE 787. This retrospective comparison
is not an independent holdout, does not establish a reliable improvement, and is not paired with
a validated cutoff forecast. No production model is changed.

### Research references and guarded advancement

The cycle also tracks selected primary analytics and engineering references using the GitHub CLI.
`research_references.json` records immutable commit links, verified Git blob hashes, SHA-256
content hashes, retrieval status and simple text anchors. The tracker covers only a small curated
set, not all relevant research; anchors and changed bytes are review signals, not proof of
scientific validity. It does not execute retrieved material or automatically change models.

The reviewed references include scikit-learn's guidance on [time-aware validation](https://github.com/scikit-learn/scikit-learn/blob/2d0dd6b213cb19e1174b40f0040b27089bd3f763/doc/modules/cross_validation.rst)
and [forecast scoring](https://github.com/scikit-learn/scikit-learn/blob/42244dab1d3480d0a1684979ed53a571f20b6e06/doc/modules/model_evaluation.rst),
NumPy's [random-stream compatibility requirements](https://github.com/numpy/numpy/blob/a58a546d1202c6042ba97b0ddfced95a85222c8e/doc/source/reference/random/compatibility.rst)
and Python's [failure-testing tools](https://github.com/python/cpython/blob/22d79d9840a275ed6ed36cd590dc74edc61765fb/Doc/library/unittest.mock.rst).
Draw dates are irregular, so the existing event-date walk-forward is not equivalent to applying
fixed-interval `TimeSeriesSplit` blindly. Reproducing a simulation requires more than the seed:
the generator, dependency builds, call sequence and environment also matter.

`research_advancement.py` tests a new, research-only selector for every category with a prior
draw. It selects the shared-size cutoff committee and corresponding size only after at least five
prior same-category comparisons show over 10% lower cutoff error without worse size error;
otherwise it uses the previous-size committee. Its fixed thresholds are exploratory, not proof of
optimality. It validates saved outcomes and previous draws against history, and perturbs outcomes
on and after every target date to audit the selector (not the already saved expert forecasts).
It reports mean, 90th-percentile and maximum absolute errors on common samples, with category
breakdowns and exclusion lists. In 2026 its guard never selected the challenger on 67 eligible
draws; it therefore matched the 17.39-point committee cutoff MAE and 690-invitation previous-size
MAE, not an improvement. The thresholds and experts were developed retrospectively, publication
vintages are unverified, and a genuine later holdout remains necessary before considering review.

### Expanding research and distinguishing facts from synthetic attributes

The research-reference tracker accepts `--catalog` containing a JSON array of additional public
GitHub references, with `id`, `repo`, `path`, `topic` and nonempty `anchors` fields. IDs must be
unique. Repeat `--discover "search terms"` to find public repository leads; results are unverified,
are never executed, and GitHub's search API imposes a 1,000-result retrieval limit per query. Narrow
queries when that provider limit is reached. The cycle forwards these as `--research-catalog` and
repeatable `--research-query`. There is no fixed catalog-size or query-count cap in the tracker.
These facilities do not remove source verification or production review, and do not imply that
every relevant source is discoverable through GitHub.

`synthetic_evidence.py` compares each seed's pre- and post-reconciliation bands with the local
recorded snapshot and documents the provenance of each type of modeled attribute. On December 6,
the three earlier seeds' mean absolute band errors before reconciliation were approximately
178–200 people; their zero errors afterward were imposed by reconciliation. The local October 19
28-group occupation derivative and historical invitee margins inform the model, but the original
workbook, joint candidate-level occupation/demographic data and exact historical publication
vintages are unavailable. Invitee distributions are not automatically pool distributions.
Consequently, a synthetic candidate's profile is an estimate, even when aggregate constraints match.
The October 19 table is evidence about that date only, not a definitive or privileged view of the
current pool. Other dated official observations matter too; the simulator cannot automatically
replace its occupation prior with later evidence unless that evidence is obtained and modeled.

`simulation_ensemble.py` adds independent-seed scenarios sequentially until a user-specified
Monte Carlo standard-error target is met, without a built-in maximum number of seeds. For example,
`python -m work.model_lab.simulation_ensemble --end 2026-12-12 --output-dir work/model_lab/ensembles/example --absolute-mcse 50 --relative-mcse 0.005 --min-seeds 5`
uses the larger of the absolute and relative tolerances for each nonzero score band and category
proxy. Existing compatible cycle seeds can be supplied with `--bootstrap-from`; output records
per-metric mean, sample deviation and MCSE. Zero-observed groups are flagged, not proven absent.
If any metric is zero in every seed, the run stops once nonzero metrics meet the target but reports
`sampled_mcse_target_met_with_unresolved_zeros`, not an unqualified precision success.
If all metrics are zero it records `all_metrics_unobserved` and fails rather than reporting precision success.
The targets are computational stopping criteria, not accuracy guarantees. Seed variation covers
only random sampling under one set of model assumptions; it cannot measure uncertainty from
missing data, incorrect policy interpretations, or model misspecification. Repeated MCSE checks do
not provide a guaranteed sequential confidence interval, and a run may take arbitrarily long or
exhaust practical resources.

`category_ensemble.py` applies an independently chosen absolute MCSE target to each feasible historical
category replay cutoff. For example, `python -m work.model_lab.category_ensemble --output-dir
/tmp/drawsight-category-study --absolute-mcse 5` starts with seed 0 and continues without a built-in seed
maximum. The output directory must be outside the repository. Compatible interrupted runs resume from
recorded, checksummed seed files; changed source, inputs, environment or stopping settings fail closed.
The program records rounds excluded because at least one seed lacked sufficient eligible candidates,
and flags categories without any remaining rounds. Exclusion can bias the subset; the replays also use
realized draw sizes and later-tuned settings. This is a research diagnostic, not adaptive production
allocation or evidence of predictive accuracy. A process or resource limit can interrupt the study.

The December 12 diagnostic used seeds 2, 3, 4, 5, 6, 7 and 11, with the three earlier
reconstructions bootstrapped from a cycle with matching recorded Python, package versions,
selected code and input hashes. All 27 reported metrics met the illustrative absolute 50 or
relative 0.5% MCSE criterion at seven seeds; no reported metric was zero in every seed. The
simulated total averaged 231,547 with a seed standard deviation of 70 and estimated MCSE of
27 people. This is a retrospective scenario estimate, not the actual live pool or a confidence
interval for it. Across these seeds, the December 6 pre-reconciliation band MAE ranged from
178 to 204 people; the post-reconciliation error was zero because those counts were imposed.

`candidate_age_evidence.py` can also derive research-only conditional age-share bounds with
`--forecast-at TIMESTAMP --target-year YEAR` (repeat the year option). The captured file's
observation time must precede the time-zone-aware forecast time, and selected years must have
ended before that forecast year. For each category it requires the same reported regions for
all three 19–64 age groups, and lists exclusions. Bounds retain 0–5 suppression and nearest-five
rounding uncertainty; they describe only those ages and reported regions, not national totals
or the active pool. The source population and annual completeness remain uncertain. Capture
timestamps and hashes alone do not independently prove availability, and these targets neither
change production calibration nor authorize a promotion.

### Sandbox calibration vintage audit (December 12, 2026)

The ignored local `ODP-EE_Candidates-AgeGroup.pkl` was compared with the captured official CSV
using static pickle-opcode inspection; the pickle was not deserialized. The six bilingual
province/category/age columns and both year arrays matched across all 1,371 rows. The pickle's
numeric `T` array is exactly the numeric parsing of its `TOTAL` strings, with all
328 suppressed cells represented as NaN. Against the captured CSV, `T` matched 1,303 rows; the
other 68 were all for 2026 (23 CEC, 23 FSW, 22 PNP): 65 reported values differ and three cells
changed from suppressed to 5. All 2025 values matched.
The local pickle SHA-256 is
`4b34196ae25be5b31d0086e9b3fe79af914610e1e4a73c11b885b9b6ec076f34`; the captured official
CSV SHA-256 is
`a6d3e129c21e39f57fcf2e7fcaffb71c5124d3c178c3fe71b580131997f2572c`. The pickle's local
December 11 mtime is not evidence of when IRCC published that vintage. Keep the files distinct;
do not replace historical inputs with the later capture or claim that the pickle is identical
to the official CSV.

The sandbox is not a strictly time-safe historical replay. `work/sandbox/src/tables.py` builds
the occupation mix from 2025 and 2026 invitee rows, and `engine.py` loads that single mix for
replay dates beginning in 2025. Category membership is date-aware, but the occupation prior is
not vintage-specific. Also, `calib_lib.py` pools 2025 and 2026 age/education targets; its
suppression coercion followed by grouped sums omits suppressed values rather than bounding them.
The standard `final_bt.py` configuration does not pass `lib_w` to `run.py`, so its reported
walk-forward scores do not establish the performance of those fitted age/education weights;
they still use the fixed 2025–2026 occupation mix. Treat those historical scores as retrospective
conditional results, not a clean out-of-sample evaluation. Re-evaluate only with dated inputs
whose availability is independently established for each forecast date. These invitee marginals
remain distinct from the active pool and must not be interpreted as its joint attribute
distribution. No calibration input or production route was changed by this audit.

The other local candidate-table pickles were also compared with the captured official CSVs by
static opcode inspection; none was deserialized. Rows were matched by year and English-language
dimensions, then their reported `TOTAL` values compared. These are row-level comparisons, not
candidate-level records:

| Table | Cached rows | Captured rows | Capture-only / pickle-only keys | Changed totals among matching keys |
|---|---:|---:|---:|---:|
| Canadian education | 2,439 | 2,440 | 1 / 0 | 135 |
| Foreign education | 2,830 | 2,830 | 2 / 2 | 172 |
| CRS score | 1,938 | 1,939 | 1 / 0 | 73 |
| CEC occupation | 15,066 | 15,095 | 29 / 0 | 227 |
| FSW occupation | 12,749 | 12,778 | 29 / 0 | 222 |
| FST occupation | 568 | 568 | 0 / 0 | 0 |
| PNP occupation | 12,597 | 12,616 | 19 / 0 | 63 |

Most changed totals were in 2026, but the Canadian-education table also differs in every year
from 2015 through 2025, foreign education differs across 2015–2026, and the PNP occupation table
has one changed 2023 total. The exact publication times and vintage represented by each local
pickle are unknown, so these discrepancies cannot be dated or attributed to a particular IRCC
revision. The official CSVs remain the authoritative captured observation; do not substitute
them into historical replays as though their values were available then. All tables are rounded
invitee marginals with suppressed cells, not exact counts or an active-pool/joint distribution.
The verified capture came from workflow run `49026627910`; the imported capture's
`latest_report.json` records the content hashes.

The captured FST occupation table has no 2025–2026 rows (its latest rows are from 2024). The
fixed-mix diagnostic now reports and skips that empty stream instead of printing undefined
`0 / 0` shares. This does not change model inputs: `engine.py` builds occupation priors only
from CEC and FSW. No older FST rows are carried forward into the 2025–2026 mix.

For the engine-relevant 4-digit occupation rows, the cached and captured CSVs agree exactly
for 2025 in all three usable streams (CEC: 1,395 cells; FSW: 1,448; PNP: 1,205), including
the number of suppressed cells. For 2026 they differ: CEC has 1,553 cached versus 1,582
captured rows and 53,235 versus 55,675 numeric invitees; FSW has 1,538 versus 1,567 rows
and 28,015 versus 29,900 numeric invitees; PNP has 1,088 versus 1,106 rows and 6,825 versus
7,195 numeric invitees. These are table margin sums across reported regions, not national
round totals. Suppressed cells are treated as zero for the following comparison, matching
the legacy `noc_mix()` conversion: the total-variation distance between cached and captured
normalized code/title mixes over 2025–2026 is 0.80% for CEC, 0.69% for FSW and 1.13% for PNP.
The same distance for 2026 alone is 1.45%, 1.32% and 2.42%, respectively. These distances
measure changed rounded invitee marginals, not forecast error or active-pool composition.
The captured catalog covers 2026 only through September 30; that partial year and its later
revisions must not be treated as data available to earlier forecasts. This comparison does
not rebuild the sandbox mix or calibrate the pool.

The captured age/education tables were also reduced using the exact attribute buckets in
`calib_lib.py`, pooling 2025 and 2026 as that experiment does. Against the cached pickle-derived
targets, total-variation shifts are 0.09% (CEC age), 0.18% (CEC Canadian education) and 0.22%
(FSW foreign education). Captured numeric-only target shares are, respectively, `[0.598, 0.369,
0.033]`, `[0.191, 0.502, 0.308]` and `[0.048, 0.371, 0.538, 0.044]`; the dimensions follow the
bucket order in `calib_lib.py`. Nearest-five rounding and 0–5 suppression bounds for those
reported-cell shares are `[0.597–0.599, 0.368–0.369, 0.033–0.034]`,
`[0.190–0.192, 0.500–0.503, 0.306–0.309]` and
`[0.046–0.051, 0.368–0.372, 0.534–0.540, 0.043–0.045]`. Suppressed cells in the cached
targets were omitted, as in the existing fitter. These narrow numeric shifts do not validate
the template weights: bounds omit unreported rows, invitee marginals are not the active pool,
the age-19 floor and template constraints are assumptions, and historical source vintages are
not established. Do not rebuild `library_w1.npz` or use the capture in historical scoring on
this evidence alone.

### Independently reviewed prospective protocol

`prospective_preregistration.py` verifies one category's fixed, at-least-365-day evaluation
window against a protocol JSON stored under `docs/model-evaluations/`. The protocol must be
merged into this repository before the window, with a final-commit approval from a human other
than the PR author; the verifier retrieves the merged bytes and reviews from GitHub and checks
their SHA-256 against the local file. It pins the production source revision and all candidate
code fingerprints, plus the exact scorer and gate source hashes at a pinned repository revision.
An earlier approval does not count if the same reviewer's latest decisive pre-merge review requests
changes or is dismissed; equally timed conflicting reviews fail closed.
The scorer also rejects a category whose archived baseline revision changes. Because the archived revision is the
entire repository commit, routine machine data commits can change it even when model code is unchanged; such runs cannot
currently be combined under one frozen baseline protocol. Do not treat this limitation as evidence of a model change or
relax the identity check without a separately verified model-and-configuration identity.
The protocol records `evaluation_id`, `category`, inclusive `window_start`/`window_end`,
`baseline` (`id` and `revision`), `candidate` (`model_id` and `code_sha256`), `evaluation_code`
(`revision`, `scorer_sha256`, and `gate_sha256`), and the four threshold fields below.
The protocol thresholds cannot be weaker than 30 paired rounds, 90% paired-round rate, 5% lower
MAE, and no more than a two-point loss in interval coverage. Thresholds, model identities and
the evaluation window must be fixed in the reviewed protocol before its start. Scoring is blocked
until an official source observation after the window's final day confirms it has closed.

Run from the repository root after the evaluation window closes:

`python -m work.model_lab.prospective_preregistration --protocol docs/model-evaluations/<protocol>.json --pull-request <merged-pr-number> --score-report <score-report.json> --output <evaluation.json>`

The output can only mark a result `eligible_for_independent_review`; `promotion_status` remains
blocked. It is not a significance test, and GitHub's review history is an external timestamp
anchor rather than proof of scientific validity or data availability. This protocol verifier
does not switch production models, operate rollback, or turn a local file into independently
reviewed evidence by itself. The score JSON remains an input requiring audit against archived
rounds, forecasts and candidate reports. A future protocol must be reviewed and merged before
collecting its evaluation outcomes.
