# DrawSight: Express Entry draw forecasts with a self-learning machine

- `site/`: the website. Plain HTML, CSS and JavaScript, no build step. `site/data/*.json` is written by the machine.
  The calculator's “What could change my score” panel recomputes independent profile changes through `site/assets/crs.js`,
  including zero gains and next-birthday age points. Profiles stay in browser storage (`drawsight_profile_v1`), with migration
  from `ds_profile`; “Clear my answers” removes both keys. Run `node tests/boosters_test.js` for worked profiles and edge cases.
- `work/`: the models and the machine.
  - `work/pipeline/run_pipeline.py`: one machine run (check IRCC, score, learn, re-forecast, publish, guardrails).
  - `work/ee_model/live/`: the main (equation and statistical) models and their learning steps: `score.py`, `learn_cec.py`,
    `calibrate.py`, `next_round.py`, `week_call.py`, `hc_model.py`. Every forecast is logged in `forecast_history.jsonl` before its round.
  - `work/sandbox/src/`: the pool simulation (`engine.py`, `run.py`, `forecast.py`, `run_fc.py`) and the two-model combiner (`combine_auto.py`).
  - `work/bt*`, `work/hist`: backtests and the adaptive ensemble used by the statistical models.
- `.github/workflows/machine.yml`: runs the machine on GitHub's servers (every 30 minutes on weekdays, nightly refresh).
  Successful direct-feed checks score completed weeks, including weeks without draws, after Sunday ends in Toronto.
  Watcher-only or supplied-round inputs do not establish that a week was empty. When later rounds change an outcome,
  scores are recalculated using the previously saved probabilities. Ordinary no-change checks refresh the week
  view, scorecard and completed-week archive without replacing the forecast export.
  When a new Toronto week begins, the first check rebuilds the pool simulations with a schedule starting
  no earlier than the current day; existing standing simulations are retained if the rebuild fails.
  Forward simulation workers omit unsupported CEC and French comparison sizes and fail if a
  scheduled draw or healthcare scenario exceeds their simulated eligible pool. The machine retains
  the previous standing runs and marks a failed rebuild for review.
  Pool simulations use a fixed set of five seeds and a 50-minute simulation budget. They publish only if
  every required cutoff and healthcare-at-491 probability meets its configured sampled-MCSE target.
  The full machine may exceed an hour, and a fixed batch may not meet the targets. Incomplete runs may
  resume across machine invocations. After a date change, pending seeds are reused
  only if both CEC and no-CEC schedules, other input identities, and recorded runtime versions match;
  changed schedules, inputs or runtime versions
  start a fresh batch. The precision record is bound to the exact
  simulation output hashes. An incomplete batch's precision diagnostics are saved separately in
  `work/pipeline/simulation_precision_pending.json` when available. Insufficient precision retains the previous
  standing forecasts. This controls random-seed noise, not predictive accuracy or model uncertainty.
  A fixed batch that misses its precision target is not rerun automatically for identical inputs;
  its diagnostics and review status remain visible. Explicit refresh or changed inputs retry it.
  Failed machine steps save unfinished simulation checkpoints to the configured private archive;
  restore still requires matching simulation inputs and replay validation before publication.
  Abrupt cancellation or a runner loss may prevent the failure-handling step from saving a checkpoint.
  Healthcare combinations require recorded eligible counts for every configured run and size;
  legacy or incomplete runs trigger a rebuild and are not published as verified combinations.
  The calendar conditions chances on the day, not measured intraday publication times. Completed weeks include
  weeks with a pre-week call even when no round is recorded; late data can change the displayed outcomes.
  Each Toronto week's forecasts are locked once at the first check of the week (`work/pipeline/live_proof.py`, files in
  `work/ee_model/live/locks/`, hashed, never replaced; a later edit to the saved history is flagged). Locks for weeks before the
  first run are marked backfilled. The same step scores live rounds from the lock at IRCC's actual size against repeat-last,
  scores round size on its own and flags round types with no method (`work/pipeline/live_proof_latest.json`). Snapshot dates are as-of dates,
  not independently verified publication times, and a forecast made after a draw cannot be scored against that draw.
  The look-back accuracy explorer filters saved calls by category, source and year. Its summary excludes calls
  saved at a different invitation size; it counts forecasts rather than distinct rounds and excludes backtests.
- `.github/workflows/machine-fallback.yml`: after the scheduled research cycle actually runs, dispatches one
  additional machine check. This is a GitHub Actions event-driven fallback, not an independent scheduler or an uptime guarantee.
- `.github/workflows/production-smoke-check.yml`: daily and manual read-only checks of the public site, published forecast health,
  selected static assets against the checked-out commit, and representative encoded and normalized paths for internal
  data and filtered forecast, week, history, scorecard, and metadata files. The HTML comparison permits a recognized Cloudflare challenge
  script inserted before `</body>`; a match does not establish the running Worker version.
  Published machine and last successful direct-feed timestamps must both be within 36 hours, with no reported feed failures.
  This GitHub-hosted check is separate from the machine job, but it is not an independent external uptime monitor.
- `HOSTING-GUIDE.md`: how to put it online, AdSense, taxes, upkeep.
- `tools/set_domain.py`: change the domain and contact email everywhere in one command.
- `tools/set_social.py`: set the Telegram, Facebook and Instagram follow links (one place; empty shows no link). Email signups
  are stored privately by the Worker's `/subscribe` route; see HOSTING-GUIDE.md, "Follow links and the email list".
- Domain: expressentrydrawsight.com (contact@expressentrydrawsight.com).

Run locally (Linux or Mac with Python 3.13): `pip install -r requirements.txt && bash setup_paths.sh && python3 work/pipeline/run_pipeline.py --refresh`
then serve `site/` with any static server (`python3 -m http.server -d site`).
Calculator tests: `node tests/crs_test.js` (kept outside `site/` so they are not published).
The draw explorer compares confirmed rounds by category and year; its cutoff average is unweighted.
Run its summary tests with `node tests/draw_explorer_test.js`.

Everything in `site/`, including JavaScript and JSON, is public. Do not put credentials, private
source captures, unpublished research or trade secrets there; client-side code cannot keep them secret.
The repository and private evidence bucket must have their own access and retention controls.

After a new round, and in the weekly method review, the machine checks every category with an active method in
`work/pipeline/category_methods.json`. It compares each challenger on its paired rounds, reports comparisons
with too little history for the review rule, and records categories without comparable forecasts. These
retrospective tests use the actual round size and do not provide prospective promotion evidence. Flags prompt
review, not automatic promotion. The registry records the configured method IDs; editing it does not switch
the forecasting implementation. The new-round report is `work/pipeline/category_review_latest.json`.
Failed review steps fail the workflow rather than being reported as a successful comparison.

Live range calibration, recent-error bias adjustments and healthcare weight proposals use only
forecasts at the actual invitation size (or recorded as size-independent). Scenario-specific
forecasts selected after observing subsequent events are excluded. Calibration is source-specific:
several forecasts for the same round are not pooled as independent evidence, and healthcare does
not borrow a calibration factor from other sources. Recent-error adjustments use the same
`next_round` source rather than combining errors from different primary models. These filters do not establish prospective
accuracy or authorize automatic model changes.
The public record labels scenario results selected using later events and excludes them, and
records with unknown scenario status, from matched summaries and live model rankings.
French sandbox and statistical forecasts are averaged only when their forecast dates match.
The French headline falls back to the statistical model if its size grid lacks a complete
sandbox comparison. A sandbox size is shown only when every standing run supplies it and
records a sufficient eligible count. Older runs without eligible counts are omitted, with a warning.
Simulation-dependent headlines are not extrapolated to sizes missing from the supported grid.
Category replay comparisons omit a simulated cutoff if any configured seed has fewer eligible
candidates than the realized draw size; that realized-size diagnostic subset can be biased.
Legacy category replays without eligibility counts trigger a rebuild.
If the replay or comparison fails, the machine fails the run without publishing new forecasts.
CEC and Trades statistical comparisons are likewise omitted when their dates differ from the
sandbox forecast; Trades can still show its size-adjusted historical baseline.

The manually triggered Research source check preserves verified observation reports and captured
official-source bytes in a private S3-compatible bucket as well as an expiring Actions artifact.
Configure repository Actions secrets `SOURCE_ARCHIVE_BUCKET`, `SOURCE_ARCHIVE_ENDPOINT` (HTTPS),
`SOURCE_ARCHIVE_REGION`, `SOURCE_ARCHIVE_ACCESS_KEY_ID`, and `SOURCE_ARCHIVE_SECRET_ACCESS_KEY`.
For Cloudflare R2, use the bucket's S3 API endpoint, region `auto`, and an R2 token scoped to
Object Read & Write on the evidence bucket. Keep the bucket private. The workflow uploads validated
files and verifies each by downloading and hashing it. Missing credentials or archive failures fail
the archive step; an incomplete source check remains failed even if its available evidence is saved.
Storage and operations may incur provider charges. Bucket retention is not configured by this code.
New source archives use create-only writes and finish with a read-back-verified manifest of file hashes;
this avoids accidental replacement by this archiver, but does not prevent other authorized bucket writes.

The production machine also captures the exact IRCC response used for ingestion, checks its approved
URL, size and content, then retains it as an Actions artifact and archives it under
`official-source-evidence/machine/<run-id>-<attempt>/`. A capture failure marks the machine run for
review and prevents forecast pre-registration. The archive step runs before GitHub publishes machine
results; if archiving captured evidence fails, the workflow does not push those results.
Detailed machine output is not streamed to public GitHub Actions logs. On pipeline failure or review,
the raw nonhealthy run log is uploaded with a SHA-256 read-back check under `machine-failure-logs/<run-id>-<attempt>.log`
in the same private bucket. Keep the bucket private and set its retention policy separately; prior
public logs and artifacts cannot be recalled.

When a healthy run pre-registers forecasts, it also archives the forecast history, current proposal,
approved weights, selected model inputs and published forecasts under
`prospective-forecast-evidence/machine/<run-id>-<attempt>/`. Each upload uses a create-only condition and is read
back for SHA-256 verification; `manifest.json` is written last and records the source revision,
hashes, the matching official-evidence prefix and, when available, that archive's manifest hash.
The latest successful archive receipt is included
in the normal machine commit; earlier receipts remain in Git history. If this separate archive fails, the workflow fails
and alerts after attempting the normal site update. Retain the manifest and verify the hashes when
retrieving the files. Runner timestamps and private bucket objects are not independently signed
proof that a forecast preceded a draw, and the archive does not promote or validate a model.
It is not a complete archive of every historical model input, policy vintage or simulation setting.
To restore, use `python -m work.model_lab.frozen_forecast_archive --run-id RUN --attempt ATTEMPT
--restore-dir /path/to/new-directory --manifest-sha256 HASH`, with the same bucket environment
variables and the manifest hash from the corresponding machine commit or run log. Restoration verifies the manifest
and every file before creating the destination; this hash is not an independent signed timestamp.
Before preparing a research challenger, the machine also restores and verifies both the frozen forecast
and its linked official-source archive from private storage; restoration failure is reported by the workflow.

For a new machine archive, use the `official_evidence_manifest_sha256` from its verified forecast manifest
to restore source evidence: `python -m work.model_lab.s3_evidence_archive --kind machine --run-id RUN
--attempt ATTEMPT --restore-dir /path/to/new-directory --manifest-sha256 HASH`. It verifies the manifest,
file hashes, source identities and formats before creating the destination. Archives made before this
manifest was introduced do not have that hash; download their prefix with an S3 client and use
`python -m work.model_lab.source_evidence_import --input-dir /path/to/download --state-dir /path/to/state
--restore-monitor-state`. Capture timestamps and hashes do not independently prove when a source was published.

The source monitor checks metadata and one bounded latest-period aggregate for Statistics Canada
tables 98-10-0316 and 98-10-0449 via the official Web Data Service (WDS). The metadata and coordinate
endpoints are POSTed to the approved Statistics Canada host and their responses must report `SUCCESS`.
The full-table archives are 1.23 GB and 1.84 GB, exceed the configured 100 MB capture limit, and are
deliberately not downloaded. Bounded WDS observations are not a substitute for the complete tables;
the remaining coverage gap is explicit.
