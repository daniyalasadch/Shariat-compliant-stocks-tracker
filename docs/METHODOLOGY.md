# Methodology

## Universe

The investable universe is PSX's **KMI All Shares Index** — every company PSX/Al Meezan
rate "Compliant" on their semi-annual Shariah screen (debt ratio, investment ratio,
income ratio, illiquid-assets ratio, net-liquid-assets-vs-price). We never add a name
that isn't on that list. The list changes roughly twice a year (around June and
December); `data/kmi_all_shares.json` caches it with a `fetched_at` date — refresh it
from the latest PSX recomposition notice (psx.com.pk) when that date is more than
~4 months old.

## Stage 1 — cheap liquidity/momentum filter (weekly)

Input: `data/kmi_all_shares.json`. The cloud environment this runs in cannot reach
PSX's site directly (network policy), so this stage uses a handful of Firecrawl
**scrapes** of aggregator pages that each list many companies' price/volume at once
(PSX market watch, scstrade's Shariah-compliant sector pages) — a few scrape credits
total for the whole ~300+ universe, not one paid call per company. This is the cheap
step; per-ticker EODHD calls are reserved for Stage 2 candidates only.

Filters out:
- Average daily traded value (last 3 months) below a liquidity floor (illiquid/thin
  names are hard to actually buy or sell at a fair price).
- Suspended, newly-listed with <6 months of price history, or missing price data.

Soft tilt (does not hard-exclude, just scores):
- Price above its 200-day SMA is scored higher (trend confirmation) than price deep
  below it.

Output: `data/candidates.json`, up to 150 names (close to every name that clears the
liquidity floor), each with basic price/volume/momentum stats. This is the only step
that runs across the *entire* universe.

## Stage 2 — fundamental + technical deep-dive (weekly, candidates only)

For each Stage 1 candidate (not the full universe — this is the expensive step), in
two independent phases:

- **Phase A, prices/charts**: fetched for every candidate, since a chart only needs
  price history + technicals, not fundamentals. This is what makes a candidate's
  candlestick chart appear on the dashboard, whether or not it has a composite score
  yet.
- **Phase B, fundamentals/scoring**: fetched for as many candidates as the Firecrawl
  credit budget allows in a given run, most-liquid-first. A candidate without
  fundamentals yet keeps a neutral placeholder score and shows "Pending" in the full
  ranking table — it still has a chart, it just isn't eligible for the top 5 until
  scored.

Coverage of both phases builds up incrementally across weekly runs rather than
needing to complete in one run.

**Fundamentals (60% of composite score)** — EODHD via Firecrawl Alexandria
(`fundamentals/company`), last 12 quarters minimum:
- Revenue trend: consistency and CAGR over 12 quarters.
- Net margin trend: improving vs. deteriorating.
- ROE trend.
- Debt trend (debt/assets or similar; lower and stable scores better).
- Dividend consistency (bonus, not required).

Score each 0-100 and average (equal-weighted unless a name has a glaring red flag,
e.g. consistently negative net income, in which case cap its fundamental score low
regardless of the average).

**Technicals (40% of composite score)** — daily and weekly price series:
- Trend: price vs. 50-day and 200-day SMA.
- RSI(14): penalize extreme overbought (>70) and deep distress oversold (<20) unless
  there's a clear fundamental turnaround case.
- Support/resistance: favor names trading near a recent support level with meaningful
  room to the next resistance (better risk/reward), penalize names right under
  resistance with no room.
- Volume trend: rising volume on advances is a plus.

**Composite score** = `0.6 * fundamental_score + 0.4 * technical_score`.

**Diversification cap**: no more than 2 of the final top 5 from the same sector, to
avoid concentration (e.g. not 3 fertilizer names at once).

Output: `data/top5_history/<ISO-date>.json` (full rationale per pick) and
`data/latest_top5.json` (just the current 5, for the daily job to read).

## Daily refresh (light touch, top 5 only)

For the current 5 tickers in `data/latest_top5.json`:
- Fresh price, daily & weekly support/resistance, RSI/MACD.
- Same-day news (Firecrawl search) on each company.
- Republish the dashboard artifact with the update.

No re-screening of the wider universe happens daily — that's the weekly job's role.

## What this does *not* do

- Does not place trades, size positions, or give a buy/sell signal as financial advice.
- Does not claim Shariah-compliance beyond "is on PSX's official KMI All Shares list
  as of the cached date" — always defer to PSX/Al Meezan's own published status for
  anything time-sensitive.

## v2 additions

v2 (`docs/v2/`) layers five things on top of the same weekly/daily pipeline, without
changing the composite score formula itself:

- **Volume**: a volume subplot under the candlestick chart, same daily/weekly toggle.
- **Style tags** (`scripts/score.py::style_tags`): Growth / Value / Dividend / Momentum
  / Balanced, derived from the existing fundamental/technical scores plus the
  valuation read below. See `docs/v2/faq.html#style-tags`.
- **Valuation vs. peers** (`scripts/score.py::sector_pe_medians`,
  `valuation_note`): each candidate's trailing P/E (from the free scstrade snapshot,
  `data/market_snapshot.json`) compared to the median P/E of other screened
  candidates in the same sector. Peer-relative only — not a comparison to the
  stock's own long-run valuation, which would need years of historical P/E this
  tracker doesn't pull.
- **Group/related-party tagging + concentration warning**
  (`data/group_affiliations.json`, hand-researched and sourced): flags known
  conglomerate ties (Fauji Foundation, Engro, Attock Group, Bibojee/Ghandhara,
  Nishat/Mansha family, Yunus Brothers, Atlas Group) and warns if 2+ of the current
  top 5 share a group — a risk the sector cap alone doesn't catch, since group ties
  cut across GICS sectors.
- **Sector policy notes** (`data/sector_policy_notes.json`) and a **macro snapshot**
  (`data/macro_snapshot.json`): a weekly best-effort news scan per represented
  sector, and a periodic SBP-rate/inflation/PKR-USD/IMF-program snapshot. Both are
  context, not scored inputs, and both are explicitly not legal/tax/investment
  advice.
- **Price/Volume/P-B + filters**: the full ranking table shows current price, the
  actual latest trading day's volume for a deep-screened candidate (a 52-week
  average, marked `(avg)`, for one still pending), and price-to-book, plus
  client-side filters by style, valuation-vs-peers, signal, and a P/E range.
- **Signal** (`scripts/score.py::signal_for_candidate`): Favorable / Mixed /
  Unfavorable / Pending, a condensed synthesis of the composite score, the
  candidate's sector policy direction (if tracked), and its valuation vs. peers.
  Deliberately not "Buy: Yes/No" wording -- same hard rule as everywhere else in
  this project, just a label for research already shown on the page, not an
  instruction. A candidate without fundamentals yet is always "Pending," never a
  signal derived from the neutral placeholder score. Per-company news sentiment
  is not folded in (only fetched for the current top 5); macro context is shown
  separately since it doesn't differ by company.
- **Backtest log** (`data/backtest_log/<date>.json`, written by
  `scripts/log_backtest.py`): every week's top-5 picks and price-at-pick, starting
  2026-12-26. No realized-return reporting yet — there isn't enough history. This
  is how the methodology eventually gets checked against reality instead of assumed
  to work.

Explicitly tried and found unavailable (EODHD has no PSX coverage, confirmed by
direct test, not just assumed): insider-transaction/institutional-holder data, and
an earnings/reporting-date calendar. Not faked; just absent from both dashboards.
