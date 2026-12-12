# DrawSight: Express Entry draw forecasts with a self-learning machine

- `site/`: the website. Plain HTML, CSS and JavaScript, no build step. `site/data/*.json` is written by the machine.
- `work/`: the models and the machine.
  - `work/pipeline/run_pipeline.py`: one machine run (check IRCC, score, learn, re-forecast, publish, guardrails).
  - `work/ee_model/live/`: the main (equation and statistical) models and their learning steps: `score.py`, `learn_cec.py`,
    `calibrate.py`, `next_round.py`, `week_call.py`, `hc_model.py`. Every forecast is logged in `forecast_history.jsonl` before its round.
  - `work/sandbox/src/`: the pool simulation (`engine.py`, `run.py`, `forecast.py`, `run_fc.py`) and the two-model combiner (`combine_auto.py`).
  - `work/bt*`, `work/hist`: backtests and the adaptive ensemble used by the statistical models.
- `.github/workflows/machine.yml`: runs the machine on GitHub's servers (hourly on weekdays, nightly refresh).
- `HOSTING-GUIDE.md`: how to put it online, AdSense, taxes, upkeep.
- `tools/set_domain.py`: change the domain and contact email everywhere in one command.
- Domain: expressentrydrawsight.com (contact@expressentrydrawsight.com).

Run locally (Linux or Mac with Python 3.13): `pip install -r requirements.txt && bash setup_paths.sh && python3 work/pipeline/run_pipeline.py --refresh`
then serve `site/` with any static server (`python3 -m http.server -d site`).
Calculator tests: `node tests/crs_test.js` (kept outside `site/` so they are not published).

The manually triggered Research source check preserves verified observation reports and captured
official-source bytes in a private S3-compatible bucket as well as an expiring Actions artifact.
Configure repository Actions secrets `SOURCE_ARCHIVE_BUCKET`, `SOURCE_ARCHIVE_ENDPOINT` (HTTPS),
`SOURCE_ARCHIVE_REGION`, `SOURCE_ARCHIVE_ACCESS_KEY_ID`, and `SOURCE_ARCHIVE_SECRET_ACCESS_KEY`.
For Cloudflare R2, use the bucket's S3 API endpoint, region `auto`, and an R2 token scoped to
Object Read & Write on the evidence bucket. Keep the bucket private. The workflow uploads validated
files and verifies each by downloading and hashing it. Missing credentials or archive failures fail
the archive step; an incomplete source check remains failed even if its available evidence is saved.
Storage and operations may incur provider charges. Bucket retention is not configured by this code.

The production machine also captures the exact IRCC response used for ingestion, checks its approved
URL, size and content, then retains it as an Actions artifact and archives it under
`official-source-evidence/machine/<run-id>-<attempt>/`. A capture failure marks the machine run for
review and prevents forecast pre-registration. The archive step runs before GitHub publishes machine
results; if archiving captured evidence fails, the workflow does not push those results.

To restore a run, download its `official-source-evidence/<research-or-machine>/<run-id>-<attempt>/` prefix using
an S3 client, then run `python -m work.model_lab.source_evidence_import --input-dir /path/to/download
--state-dir /path/to/state --restore-monitor-state`. Source identities, hashes and formats are checked
before import. Capture timestamps and hashes do not independently prove when a source was published.

The source monitor also checks metadata for Statistics Canada tables 98-10-0316 and 98-10-0449 via
the official Web Data Service (WDS), as an alternative to HTML pages that may deny automated requests.
The WDS table metadata endpoint is POSTed to the approved Statistics Canada host and its response
must report `SUCCESS`. A probe of the full-table CSV download returned more than the configured
100 MB limit, so that large export is deliberately not downloaded. Metadata availability does not
mean table values were captured; the direct HTML pages remain separately reported and the source
coverage gap stays open.
