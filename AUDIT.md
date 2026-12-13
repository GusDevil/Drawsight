# What the site and its machine include, checked against everything built since the start (Dec 9, 2026)

Status: IN = running on the site and in the machine; PART = included with a limit; OUT = not included, with the reason.

## Data
| Item | Status | Notes |
|---|---|---|
| IRCC rounds feed (every round since 2015, sizes, cutoffs, 18 score bands) | IN | Fetched hourly on weekdays; band sums checked before use (guard G1, tested with a corrupted record). |
| IRCC Oct 19, 2026 occupation × program × score table (custom request) | IN | Drives the simulation's whole-pool reset (28 groups, all categories). Refreshing it needs a new IRCC release: manual by nature. |
| IRCC Sep 8 table, open data (invitees by score, program, age, education) | IN | Used in the simulation's calibration files (template weights, nominations, French ability by stream). |
| 2026 category occupation lists, high-wage list, CRS grid, language charts | IN | Checked on canada.ca Dec 9, 2026; calculator tested on 3,000 random profiles + 24 hand checks. |

## Main model (ee_model)
| Item | Status | Notes |
|---|---|---|
| ingest.py, score.py (every source scored, pre-registered log) | IN | Automatic after each round; side-by-side forecast vs actual with miss on the site. |
| calibrate.py (ranges widen/narrow from misses, shrunk) | IN | Automatic. |
| learn_cec.py (Nov 3 rule-effect scale from CEC rounds) | IN | Learned 1.06 from #458; size extrapolation rule changed and logged. |
| next_round.py (pool model + adaptive ensemble, CEC/French/PNP/others) | IN | Its numbers feed French (averaged with the simulation) and the statistical columns. |
| week_call.py (chance of each round type per draw week) | IN | Plus a new in-week update from the weekday pattern of past rounds. |
| hc_model.py (healthcare equation + rule effect + size odds + 4 weeks ahead) | IN | Refits on every new healthcare round. |
| Weekly self-improvement (bt3: level, size, timing re-tests) | IN | Saturday job; flags a challenger that beats the method in use on both scores; never switches by itself. |
| Weekly method invention (innovate.py) | IN | Generates and tests new methods (learned blends, bias fixes, recency means) with nested walk-forward; flags winners. |
| Independent review before method changes | PART | The machine switches methods by itself (`work/pipeline/method_selector.py`): PNP and small categories (`mean_last3` / `last_size_adj`), CEC, French, Trades and Healthcare (`simulation` / `ensemble` / `avg_sim_ens`), and generated methods for CEC, French, Healthcare and PNP (stricter 15% bar, 4-round trial) after a 10% bar overall and per year, a 3-round live trial and probation with automatic rollback; each switch is logged and opens an issue. |
| p491 log (chance a 491 is invited, by date) | PART | Shown on the healthcare forecasts page and kept in the record data; the site's general chances use each visitor's own score instead. |
| CEC flow-anchored model (main flows, 552 on #458) | OUT | Only one post-rule round to test it on. The simulation (best CEC method, 30 rounds) is used. Can be added as a second CEC model once tested. |
| Hourly watcher and Saturday self-improvement tasks in your Claude account | PART | Still run in your account; the GitHub machine now does the same job for the site. Keep or retire them later. |

## Pool simulation (sandbox)
| Item | Status | Notes |
|---|---|---|
| Every candidate simulated with exact CRS templates; replay of every round; data assimilation at each IRCC snapshot | IN | Runs after each new round (4 setups, 24 runs). |
| Whole-pool reset to IRCC's Oct 19 table, inverse solve (10-point split), job-offer wave, physicians fix (0.25), +1 bias correction | IN | Standing settings AF9/BF9 + worst/best corners. Re-fitting the inverse solve needs a new IRCC table (manual). |
| Automatic round calendar (French every ~24 days, 14-day draw grid, physicians before healthcare) | IN | Tested identical to the hand-checked calendar. |
| Pile assumptions A/B and worst/best corners | IN | Shown on the healthcare page (best to worst). |
| Simulation's expected cutoffs for CEC, French, PNP and every small category | IN | Recorded in each forecast run; shown beside the chosen method. |
| validate_mirror.py (all mirror checks in one replay) | IN | Weekly (Saturday self-review); flags a clear deterioration. First run Dec 9: CEC 1.3, healthcare 3.0, French 8.7 average miss; snapshots within 1.1%. |
| Analysis tools (gainers, band studies, flows, Nov 22 fingerprints, prereg tests) | OUT | One-off investigations; their conclusions are already in the settings. |

## Combination and testing
| Item | Status | Notes |
|---|---|---|
| Two models side by side for healthcare (average), worst/best cases | IN | Weights learned from post-rule rounds (50/50 until scored); automatic. |
| Walk-forward test of every method on every round type | IN (new) | CEC: simulation; French and healthcare: two-model average; PNP: mean of last 3; trades: simulation; small categories: pooled best (last cutoff moved for size, ±28). |
| Margins of error from real misses | IN | Simulation-based margins never narrower than the strictly tested ensemble's. |
| Walk-forward backtests 2025–26 (bt25) | IN | Track record and look-back pages. |

## Website features from the brainstorm
| Item | Status | Notes |
|---|---|---|
| This week: confirmed rounds + forecasts with chances and margins | IN | Home page. |
| Forecast vs actual side by side, miss calculated after each draw | IN | Home page and track record. |
| "How we got this" with the formulas and numbers | IN | Under every forecast. |
| Round-size explorer | IN | Every forecast with more than one size. |
| Look back at any past week (wayback) + full forecast log | IN | Look back page. |
| CRS calculator mirroring IRCC's grid, future score, what-if planner, eligibility (programs + categories), your chances | IN | Calculator page; score bar at the top of the home page. |
| Pool explorer and your place in the pool | IN | The pool page. |
| Every program and category | IN | Forecasts page (Researchers: no round yet). |
| Ads (AdSense, consent first, never inside forecasts), privacy, terms, about | IN | Ads switch on with one setting after approval. |
| Self-learning machine with guardrails and alerts | IN | GitHub Actions; issues email you. |
| Email alerts to visitors, accounts, paid tiers, selling to advisors | OUT | You chose ads only for now. |
| French-language version of the site | OUT | Not requested yet; a natural next step for the French category audience. |

## Launch settings
| Item | Status | Notes |
|---|---|---|
| Domain and contact | IN | expressentrydrawsight.com, contact@expressentrydrawsight.com (Cloudflare Email Routing). tools/set_domain.py changes both in one command. |
| AdSense | WAITING | Needs the live domain, your application and Google's approval; then your publisher ID goes into app.js and ads.txt. |
