# Instructions for coding agents working on DrawSight

DrawSight (expressentrydrawsight.com) is a public, self-updating Express Entry forecast site with a
`machine` workflow that detects IRCC draws, rebuilds forecasts and posts to social media.

Start every task by reading `docs/BUILD_PLAN.md` and `docs/DECISIONS.md`. Work on the next unticked item, and tick it in the same
commit as the work. Keep the plan's log line current.

## Rules

- Zero errors: every factual statement must come from an official source (IRCC / Government of Canada
  first), with its link and the date it was checked. Never invent or estimate facts; read numbers from
  the source. If a source cannot be reached, stop and say so; do not guess.
- Do not bias forecasts or wording toward any preferred outcome.
- Change a model, timing rule or format only if it beats the current one on held-out data.
  Policy news never changes forecasts or model weights automatically.
- General information only. Never write advice about one person's case, never offer paid help, never
  help anyone put false information on an IRCC profile. Keep the line "DrawSight is independent: not
  IRCC, not the Government of Canada, and not immigration advice." on posts.
- No Government of Canada symbols; no screenshots or recordings of canada.ca or real IRCC accounts.
- No engagement bait, bought engagement, duplicate accounts, reposted third-party content or
  mass-produced pages.
- The repository is public: never commit secrets, private IRCC data or anyone's personal details.
  Secrets live in GitHub Actions secrets and are referenced by name only.
- No access workarounds for IRCC or any site (no relays, headless browsers, robots.txt or login
  circumvention, no Wayback Machine).
- Every new rule, parser or branch gets a test in `tests/`. Run `python -m unittest discover -s tests -p '*_test.py'`
  (and the JS tests the `tests.yml` workflow runs) before pushing.
- Do not push while a `machine` workflow run is in progress. No force-push or history rewrite.
- Smallest complete change: reuse existing helpers (`work/model_lab/source_monitor.py` for fetching
  official sources, `tools/facebook_post.py` for Meta Graph calls, cards and comment classification).
- Commit messages say what changed and why in plain words.
