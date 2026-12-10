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
