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

Output: `data/candidates.json`, ~40-60 names, each with basic price/volume/momentum
stats. This is the only step that runs across the *entire* universe.

## Stage 2 — fundamental + technical deep-dive (weekly, candidates only)

For each Stage 1 candidate (not the full universe — this is the expensive step):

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
