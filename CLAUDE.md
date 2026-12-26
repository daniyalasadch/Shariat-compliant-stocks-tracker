# Instructions for the scheduled agent run

This repo is driven by two scheduled Claude Code tasks: a **weekly full screen** and a
**daily light-touch refresh**. Both follow the methodology in `docs/METHODOLOGY.md` —
read that first if anything below is ambiguous.

**Hard rule: never place trades, never connect to a brokerage, never give this as
financial advice framed as an instruction to buy/sell. This is research and ranking
only.** Universe is restricted to PSX's KMI All Shares "Compliant" list — never
recommend a name that isn't on it.

**Primary dashboard**: the public static page at
https://daniyalasadch.github.io/shariat-compliant-stocks-tracker/ — built by
`scripts/build_static_dashboard.py` from `docs/index.html`, served by GitHub Pages
from this repo's `main` branch `/docs` folder. No live queries, no API keys; data
is baked in at build time, so it must be rebuilt (and committed+pushed) every run.

There is also a Claude Artifact "Data" type dashboard (slug/URL in
`data/dashboard_artifact.json`) from the very first run. It had loader bugs that
were fixed, but it's secondary to the static page above — update it too if you have
time (`db_write` on its `datasets/top5` and `datasets/full_ranking`, re-uploading
fresh blobs via `upload_asset`), but never block the weekly/daily run on it.

## Weekly run (full two-stage screen)

1. If `data/kmi_all_shares.json`'s `fetched_at` is more than ~4 months old, refresh it:
   fetch PSX's latest KMI All Shares recomposition notice (search/scrape via Firecrawl)
   and overwrite the file, keeping only "Compliant" names.
2. Scrape 2-3 aggregator pages via Firecrawl (`firecrawl_scrape`) that list many
   companies' price/volume at once — PSX market watch (dps.psx.com.pk) and scstrade's
   Shariah-compliant sector pages — to get current price/volume for as much of the
   universe as they cover in a handful of calls. Save as `data/market_snapshot.json`.
   This session's own network cannot reach PSX directly — Firecrawl's fetch is the
   only path, so always go through `firecrawl_scrape`/`firecrawl_search`, never a raw
   HTTP request or a Python package that hits PSX's site itself.
3. Run `python3 scripts/stage1_filter.py` on `data/market_snapshot.json` →
   `data/candidates.json` (~40-60 names). Any universe ticker missing from the
   snapshot is skipped, not guessed.
4. For each candidate, fetch fundamentals **and** a price history via Firecrawl
   Alexandria (`eodhd` provider: `fundamentals/company` with ticker `SYMBOL.KAR` and
   `filter: "Highlights,Financials"`; `prices/eod` with `period: "d"` and a `from`
   a few months back for technicals). Save raw responses to
   `data/fundamentals_cache/<ticker>.json` (the `{Highlights, Financials}` object)
   and `data/price_cache/<ticker>.json` (the `prices/eod` row list). This is the one
   step that costs real Firecrawl credits per company — it only runs on Stage 1's
   ~40-60 survivors, never the full universe.
5. Run `python3 scripts/score.py` → ranks candidates, applies the sector cap, writes
   `data/top5_history/<ISO-date>.json` and `data/latest_top5.json`. Also rebuilds
   `data/kmi_full_ranking_dataset.json` the same way (see the one-off script used
   the first run, now worth turning into a proper `scripts/build_full_ranking.py`
   if you're touching this step anyway).
6. For the new top 5, pull same-day news via Firecrawl search (one query per company)
   and write `data/daily/<ISO-date>.json` (same shape the daily job produces).
7. Run `python3 scripts/build_static_dashboard.py` to rebuild `docs/index.html` (the
   public GitHub Pages dashboard at
   https://daniyalasadch.github.io/shariat-compliant-stocks-tracker/) with the new
   top 5, their support/resistance entry reference, rationale, and news.
8. Commit and push everything changed under `data/` and `docs/index.html` with a
   short message (e.g. `weekly screen YYYY-MM-DD`). GitHub Pages rebuilds
   automatically from the pushed `docs/` folder.

## Daily run (light touch, weekdays)

1. Read `data/latest_top5.json` for the current 5 tickers. If it doesn't exist yet,
   stop and say the weekly screen hasn't run — don't invent a top 5.
2. For each of the 5, fetch fresh price history via Firecrawl Alexandria
   (`eodhd`, `prices/eod`) and overwrite `data/price_cache/<ticker>.json`, then run
   `python3 scripts/compute_technicals.py <ticker>` to refresh its support/resistance,
   RSI, MACD, SMA figures.
3. One Firecrawl news search per ticker for same-day coverage.
4. Write `data/daily/<ISO-date>.json`.
5. Run `python3 scripts/build_static_dashboard.py` to rebuild `docs/index.html` with
   the refreshed prices/technicals/news (the top 5 list itself does not change
   between weekly runs).
6. Commit and push `data/daily/<ISO-date>.json`, `data/price_cache/` changes, and
   `docs/index.html`.

## Conventions

- All dates are ISO (`YYYY-MM-DD`). All PKR amounts stay in PKR (don't convert).
- Scripts never make network calls themselves — this environment's network policy
  blocks direct requests to PSX's own site, and scripts have no API keys of their
  own. Every fetch (scrape, search, or Alexandria/eodhd) is done by the agent
  directly with its Firecrawl MCP tools; scripts only read/write local JSON and do
  the math (filtering, scoring, technical indicators).
- Missing/null data in a company's fundamentals: skip that sub-score, don't fail the
  whole run, and note the gap in that company's rationale text.
