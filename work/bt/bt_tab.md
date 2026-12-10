# Backtest of 2026 forecasts

For every round from Jan 1 to Oct 27, 2026 (64 rounds), I re-ran the forecast using only what was public before that round. That means earlier rounds back to January 2025, and the IRCC pool snapshots already published (19 snapshots, Dec 14, 2025 to Oct 25, 2026). Each forecast is compared with the simplest guess: repeat the last cutoff of the same round type.

## What the backtest shows

| Round type | Rounds tested | Model, size known: average miss (within ±3) | Model, size unknown: average miss | Repeat last cutoff: average miss (within ±3) |
| --- | --- | --- | --- | --- |
| CEC | 18 | 1.7 (16 of 18) | 3.6 | 2.1 (14 of 18) |
| French, simple model | 12 | 10.3 (1 of 12) | 11.6 | 16.0 (2 of 12) |
| French, pool model (from August) | 3 | 2.7 (2 of 3) | — | 30.0 (0 of 3) |
| Healthcare | 3 | 3.7 (1 of 3) | 11.0 | 5.7 (1 of 3) |
| PNP | 21 | no better than repeating | — | 30.3 (2 of 21) |
| Trades | 2 | no model | — | 14.5 |
| Senior managers | 2 | no model | — | 20.0 |
| Physicians | 2 | no model | — | 39.5 |
| Transport, military recruits | 0 | first rounds, nothing to go on | — | — |

- **CEC is the strongest part.** With the round size known, the model missed by 1.7 points on average and was within 3 points in 16 of 18 rounds. Repeating the last cutoff missed by 2.1. Its 90% ranges (about ±3) held the actual cutoff in 16 of 18 rounds, about as often as they should.
- **Round size is the biggest unknown.** Before a round, nobody knows its size. Assuming the same size as last time, the model missed by 3.6, worse than just repeating the last cutoff. IRCC seems to size CEC rounds to hold the cutoff steady; it stayed between 507 and 523 all year. After Nov 3 there's no recent cutoff to lean on. That's why the restart forecast carries a range of 549–565 rather than ±3.
- **French is the hardest.** The simple model missed by 10 points on average; repeating the last cutoff missed by 16. The French pool model missed by 2.7 over its three test rounds (Aug 19, Oct 16, Oct 27). That's a short record, and I built that model in October, so it isn't a fully blind test.
- **Healthcare** has three test rounds. With the size known, all three were within 5 points (average miss 3.7, against 5.7 for repeating). With the size unknown the average miss was 11. Most of that is the February round (4,000 invitations after a 1,000 round), where a blind guess goes wrong.
- **PNP cutoffs can't be forecast.** They swing 30–80 points depending on who the provinces nominated, and every method missed by about 30. That doesn't matter for anyone without a nomination.
- **Small categories** had no model. Repeating the last cutoff missed by 15 (trades) to 40 (physicians). The first round of each new category (physicians, senior managers, military, transport) couldn't be forecast at all.
- **Which round types run in a given week.** Using only earlier weeks, a simple rule called all 21 draw weeks, with 2 false alarms (June, when IRCC skipped a cycle). It called PNP every time and CEC 16 of 18 times. Category rounds were the weak spot: French 5 of 12, healthcare 0 of 3, and none of the smaller categories.

## CEC rounds

"Size unknown" assumes the same size as the previous CEC round. The Mar 31 forecast used the Mar 15 snapshot plus the Mar 17 round, because I couldn't find the Mar 29 snapshot.

| Date | Invitations | Pool snapshot used | Forecast, size unknown | Forecast, size known | Repeat last cutoff | Actual | Miss, size known |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Jan 7 | 8,000 | Jan 4 | 514 | 511 | 515 | **511** | 0 |
| Jan 21 | 6,000 | Jan 19 | 506 | 508 | 511 | **509** | −1 |
| Feb 17 | 6,000 | Feb 15 | 507 | 507 | 509 | **508** | −1 |
| Mar 3 | 4,000 | Mar 1 | 506 | 507 | 508 | **508** | −1 |
| Mar 17 | 4,000 | Mar 15 | 507 | 507 | 508 | **507** | 0 |
| Mar 31 | 2,250 | Mar 15 | 505 | 507 | 507 | **509** | −2 |
| Apr 14 | 2,000 | Apr 12 | 510 | 511 | 509 | **515** | −4 |
| Apr 28 | 2,000 | Apr 26 | 520 | 520 | 515 | **514** | +6 |
| May 27 | 3,000 | May 24 | 523 | 519 | 514 | **518** | +1 |
| Jun 23 | 4,000 | Jun 21 | 522 | 519 | 518 | **516** | +3 |
| Jul 7 | 2,000 | Jul 5 | 515 | 518 | 516 | **517** | +1 |
| Jul 21 | 2,000 | Jul 19 | 519 | 519 | 517 | **516** | +3 |
| Aug 5 | 3,000 | Aug 3 | 518 | 516 | 516 | **516** | 0 |
| Aug 18 | 1,000 | Aug 16 | 515 | 522 | 516 | **523** | −1 |
| Sep 1 | 2,000 | Aug 30 | 531 | 524 | 523 | **521** | +3 |
| Sep 15 | 2,000 | Sep 13 | 521 | 521 | 521 | **519** | +2 |
| Sep 29 | 2,000 | Sep 27 | 519 | 519 | 519 | **518** | +1 |
| Oct 15 | 2,500 | Oct 12 | 518 | 518 | 518 | **519** | −1 |

## French rounds

The forecast columns use the simple model: the cutoff change predicted from days since the last French round and the round size, learned from earlier French rounds. The French pool model starts in July, so it has only three test rounds.

| Date | Invitations | Days since last French round | Forecast, size unknown | Forecast, size known | French pool model | Repeat last cutoff | Actual |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Feb 6 | 8,500 | 51 | 402 | 386 | — | 399 | **400** |
| Mar 4 | 5,500 | 26 | 370 | 388 | — | 400 | **397** |
| Mar 18 | 4,000 | 14 | 376 | 385 | — | 397 | **393** |
| Apr 15 | 4,000 | 28 | 393 | 393 | — | 393 | **419** |
| Apr 29 | 4,000 | 14 | 409 | 409 | — | 419 | **400** |
| May 28 | 4,500 | 29 | 400 | 397 | — | 400 | **409** |
| Jul 9 | 5,000 | 42 | 425 | 422 | — | 409 | **420** |
| Jul 22 | 5,000 | 13 | 403 | 403 | — | 420 | **399** |
| Aug 6 | 5,000 | 15 | 384 | 384 | — | 399 | **391** |
| Aug 19 | 5,000 | 13 | 376 | 376 | 386 | 391 | **382** |
| Oct 16 | 5,000 | 58 | 417 | 417 | 432 | 382 | **435** |
| Oct 27 | 5,000 | 11 | 416 | 416 | 406 | 435 | **407** |

## Healthcare and other category rounds

Healthcare uses the simple model. The other categories had too few rounds for a model, so only the repeat guess is shown.

| Date | Category | Invitations | Forecast, size unknown | Forecast, size known | Repeat last cutoff | Actual |
| --- | --- | --- | --- | --- | --- | --- |
| Feb 19 | Physicians | 391 | — | — | new category | **169** |
| Feb 20 | Healthcare | 4,000 | 486 | 466 | 476 | **467** |
| Mar 5 | Senior managers | 250 | — | — | new category | **429** |
| Apr 2 | Trades | 3,000 | — | — | 505 | **477** |
| Jun 24 | Physicians | 271 | — | — | 169 | **223** |
| Jun 25 | Healthcare | 4,000 | 470 | 470 | 467 | **475** |
| Jul 10 | Senior managers | 500 | — | — | 429 | **392** |
| Jul 23 | Military recruits | 4 | — | — | new category | **368** |
| Aug 7 | Transport | 300 | — | — | new category | **470** |
| Sep 3 | Physicians | 229 | — | — | 223 | **198** |
| Sep 4 | Healthcare | 3,500 | 466 | 470 | 475 | **475** |
| Sep 16 | Senior managers | 250 | — | — | 392 | **389** |
| Oct 1 | Trades | 3,500 | — | — | 477 | **476** |

## PNP rounds

| Date | Invitations | Repeat last cutoff | Median of last 4 | Actual |
| --- | --- | --- | --- | --- |
| Jan 5 | 574 | 731 | 730 | **711** |
| Jan 20 | 681 | 711 | 720 | **746** |
| Feb 3 | 423 | 746 | 730 | **749** |
| Feb 16 | 279 | 749 | 738 | **789** |
| Mar 2 | 264 | 789 | 748 | **710** |
| Mar 16 | 362 | 710 | 748 | **742** |
| Mar 30 | 356 | 742 | 746 | **802** |
| Apr 13 | 324 | 802 | 766 | **786** |
| Apr 27 | 473 | 786 | 764 | **795** |
| May 11 | 380 | 795 | 790 | **798** |
| May 25 | 334 | 798 | 796 | **805** |
| Jun 22 | 955 | 805 | 796 | **730** |
| Jul 6 | 534 | 730 | 796 | **708** |
| Jul 20 | 511 | 708 | 764 | **744** |
| Aug 4 | 507 | 744 | 737 | **768** |
| Aug 17 | 442 | 768 | 737 | **760** |
| Aug 31 | 562 | 760 | 752 | **697** |
| Sep 14 | 576 | 697 | 752 | **734** |
| Sep 28 | 733 | 734 | 747 | **725** |
| Oct 13 | 752 | 725 | 730 | **772** |
| Oct 26 | 792 | 772 | 730 | **761** |

## Week-ahead calls

Each Monday, using only earlier weeks: the chance each round type runs that week. It's the chance of a draw week (from the two-week rhythm) times the share of recent draw weeks with that round type. Weeks with no rounds and nothing called are left out; 20 of 22 quiet weeks were called quiet.

| Week of | Called (50%+) | Possible (25–49%) | What ran |
| --- | --- | --- | --- |
| Jan 5 | PNP 50% | CEC 40%, French 30% | PNP, CEC |
| Jan 19 | PNP 69%, CEC 56% | French 35%, Healthcare 28% | PNP, CEC |
| Feb 2 | PNP 70%, CEC 63% | French 35%, Healthcare 28% | PNP, French |
| Feb 16 | PNP 71%, CEC 56% | French 42%, Healthcare 28% | PNP, CEC, Healthcare, Physicians |
| Mar 2 | PNP 78%, CEC 64% | French 35%, Healthcare 35% | PNP, CEC, French, Senior managers |
| Mar 16 | PNP 79%, CEC 71% | French 43%, Healthcare 29% | PNP, CEC, French |
| Mar 30 | PNP 79%, CEC 72% | French 43%, Healthcare 29% | PNP, CEC, Trades |
| Apr 13 | PNP 79%, CEC 72% | French 43% | PNP, CEC, French |
| Apr 27 | PNP 80%, CEC 73% | French 44% | PNP, CEC, French |
| May 11 | PNP 80%, CEC 73%, French 51% | — | PNP |
| May 25 | PNP 81%, CEC 66% | French 44% | PNP, CEC, French |
| Jun 8 | PNP 81%, CEC 66%, French 51% | — | no rounds |
| Jun 15 | PNP 61%, CEC 50% | French 39% | no rounds |
| Jun 22 | PNP 52% | CEC 43%, French 33% | PNP, CEC, Healthcare, Physicians |
| Jul 6 | PNP 79%, CEC 64%, French 50% | — | PNP, CEC, French, Senior managers |
| Jul 20 | PNP 79%, CEC 72%, French 50% | — | PNP, CEC, French, Military |
| Aug 3 | PNP 79%, CEC 72%, French 58% | — | PNP, CEC, French, Transport |
| Aug 17 | PNP 80%, CEC 72%, French 58% | — | PNP, CEC, French |
| Aug 31 | PNP 80%, CEC 73%, French 58% | — | PNP, CEC, Healthcare, Physicians |
| Sep 14 | PNP 80%, CEC 73%, French 58% | — | PNP, CEC, Senior managers |
| Sep 28 | PNP 80%, CEC 73%, French 51% | — | PNP, CEC, Trades |
| Oct 12 | PNP 81%, CEC 73% | French 44% | PNP, CEC, French |
| Oct 26 | PNP 81%, CEC 81%, French 52% | — | PNP, French (week still in progress) |

| Round type | Weeks it ran | Called | Missed | False alarms |
| --- | --- | --- | --- | --- |
| PNP | 21 | 21 | 0 | 2 |
| CEC | 18 | 16 | 2 | 5 |
| French | 12 | 5 | 7 | 5 |
| Healthcare | 3 | 0 | 3 | 0 |
| Trades | 2 | 0 | 2 | 0 |
| Physicians | 3 | 0 | 3 | 0 |
| Senior managers | 3 | 0 | 3 | 0 |
| Transport | 1 | 0 | 1 | 0 |
| Military | 1 | 0 | 1 | 0 |
| Education | 0 | 0 | 0 | 0 |

A second rule, based on each category's usual spacing, did worse for French (2 of 12) and also missed every healthcare week.

## What this means for the Nov 3 forecasts

- The CEC restart forecast (557 for a 3,000 round) rests on the part with the best record: in 2026 it typically missed by about 2 once the size was known. The rescore adds unknowns this test couldn't cover, such as who gains points and how many, so its range is wider.
- The size of the restart round matters as much as the rescore. In this test, not knowing the size roughly doubled the miss.
- Read the French forecast (409 for Nov 25 at 5,000) as give or take 10, not 5. I've lowered its chance of landing within ±5 in the reliability table from about 75% to about 60%.
- The healthcare forecast (486 on Dec 10 at 3,500) comes from a part tested on only three rounds. Timing and size are the bigger risks, and this test shows simple rules can't call healthcare weeks.
- Week-by-week odds for category rounds (such as "healthcare 6% this week") are judgment calls, not a tested skill.
- Nothing in 2026 resembles the Nov 3 rescore, so the points-change part of the model can't be backtested. The first rounds after the restart will be its first real test.

## How the test was run

- **Data:** 122 rounds (January 2025 to Oct 27, 2026) and 19 pool snapshots. Each forecast uses the latest snapshot IRCC had published before that round's day. For Feb 15 I found only the 501–600 and 601+ counts, so the other bands are carried from Feb 2.
- **CEC pool model:** the same method as the Nov forecasts. Before each round, weekly arrivals above the cutoff and their spread are refit on the previous 8 CEC rounds, each replayed from its own snapshot. The first two forecasts (Jan 7, Jan 21) had only 1–2 earlier cases, so they lean on a starting guess for weekly arrivals taken from the change between the two latest snapshots.
- **Simple model (French, healthcare, PNP):** cutoff change = a × days since the last round − b × invitations. a and b are fitted on up to the last 10 earlier rounds of the same type. It needs 4 earlier rounds and sensible signs; otherwise there's no forecast.
- **Fixed settings:** turnover of 4% a week and the CEC share by score band carry over from the main model and weren't tuned to this test. I chose them during this project, though, so the test isn't perfectly blind.
- **Dates:** sources disagree by a day on two December 2025 rounds. I used Dec 15 (PNP) and Dec 16 (CEC).

## Sources

- [CIC News: pool distribution, Jan 4 and Jan 19, 2026](https://www.cicnews.com/2026/01/express-entry-continues-to-see-reduced-competition-as-over-4600-top-scoring-candidates-exit-the-pool-0169230.html)
- [Immigration News Canada: pool distribution, Dec 14, 2025 and Feb 2, 2026](https://immigrationnewscanada.ca/express-entry-pool-update-2026-february/)
- [CIC News: 501–600 band, Feb 2 and Feb 15, 2026](https://www.cicnews.com/2026/02/itas-outpace-growth-in-top-scoring-express-entry-profiles-latest-data-shows-0271716.html/amp)
- [CIC News: pool distribution, Mar 1 and Mar 15, 2026](https://www.cicnews.com/2026/03/number-of-top-scoring-express-entry-profiles-dips-10-below-previous-low-0373176.html/amp)
- [CIC News: pool distribution, Apr 26 and May 24, 2026](https://www.cicnews.com/2026/05/93-of-express-entry-pool-growth-driven-by-candidates-scoring-in-the-501-600-range-0576048.html)
- [CIC News: pool distribution, Jun 21 and Jul 5, 2026](https://www.cicnews.com/2026/07/ircc-publishes-updated-distribution-of-express-entry-candidate-scores-0777657.html/amp)
- [CIC News: 2025 round list](https://www.cicnews.com/2025/12/6000-more-itas-issued-in-third-express-entry-draw-of-the-week-1263618.html)
- [Ansari Immigration: December 2025 rounds](https://www.ansariimmigration.com/post/recap-of-december-2025-express-entry-draws-and-what-to-expect-in-january-2026)
- [Fragomen: 2026 category changes](https://fragomen.com/insights/canada-updates-to-express-entry-category-based-selection-for-2026.html)
- The April and July–October snapshots are listed in the main tab's sources.
