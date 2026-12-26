# Instructions for the scheduled agent run

This repo is driven by three scheduled Claude Code tasks: a **weekly full screen**, a
**daily light-touch refresh**, and a **daily SQA pass**. The first two follow the
methodology in `docs/METHODOLOGY.md` — read that first if anything below is ambiguous.

## Daily SQA pass (bug detection only)

A separate scheduled task whose only job is to find bugs -- never fix them, never add
features, never touch anything but `data/qa_log/`. Run `python3 scripts/sqa_check.py`
for deterministic checks (JSON validity, script syntax, data consistency between
`candidates.json`/`kmi_full_ranking_dataset.json`/`latest_top5.json`, chart-export
consistency, embedded-JSON validity in both dashboards' HTML, staleness, and a
credential-leak scan). Then add what the script can't do itself: scrape both live
dashboards (**exact case**: `Shariat-compliant-stocks-tracker`, not lowercase --
see git history for why this matters) via Firecrawl with `maxAge: 0` and confirm
real content, not a 404; check `gh api repos/daniyalasadch/shariat-compliant-stocks-tracker/actions/runs`
for the latest run's conclusion. Write one dated report to
`data/qa_log/<ISO-date>.md` (bug count, warning count, one line per finding, or "no
issues found"), commit+push only that file, and reply with a short summary. If it
finds nothing, say so plainly -- don't manufacture findings to seem useful.

**Hard rule: never place trades, never connect to a brokerage, never give this as
financial advice framed as an instruction to buy/sell. This is research and ranking
only.** Universe is restricted to PSX's KMI All Shares "Compliant" list — never
recommend a name that isn't on it. The per-candidate **Signal** (Favorable/Mixed/
Unfavorable/Pending, `scripts/score.py`'s `signal_for_candidate()`) is a condensed
label for research already on the page -- composite score + sector policy direction
+ valuation vs. peers -- never reframe it or its wording as literal buy/sell advice;
every surface showing it also carries a "not financial advice" disclaimer.

**Two live dashboards, both built from the same `data/` files, both static (no live
queries, no API keys — everything is baked in at build time):**
- **v1**: https://daniyalasadch.github.io/Shariat-compliant-stocks-tracker/ — built by
  `scripts/build_static_dashboard.py` → `docs/index.html`.
- **v2**: https://daniyalasadch.github.io/Shariat-compliant-stocks-tracker/v2/ — built
  by `scripts/build_static_dashboard_v2.py` → `docs/v2/index.html`. Adds volume on the
  candlestick chart, style tags, P/E-vs-sector-peers, group/concentration warnings,
  weekly sector policy notes, a macro snapshot, the backtest log, (full ranking
  table) Price/Volume/P-B columns plus client-side filters by style, valuation, signal
  and P/E, and the Signal line on each top-5 rationale card. v1 also shows Signal (top
  5 rationale + full ranking column) but has no filter bar. **Rebuild both every
  run** — they share the same underlying data, just render differently.

(There is also an older Claude Artifact "Data"-type dashboard from the very first run,
slug/URL in `data/dashboard_artifact.json`. It's no longer the priority — the user
asked for the static pages instead — so don't spend time on it unless asked.)

## Weekly run (full two-stage screen)

1. If `data/kmi_all_shares.json`'s `fetched_at` is more than ~4 months old, refresh it:
   fetch PSX's latest KMI All Shares recomposition notice (search/scrape via Firecrawl)
   and overwrite the file, keeping only "Compliant" names.
2. Scrape scstrade's "Shariah Compliant Stocks" market-valuations page via
   `firecrawl_scrape` (and PSX market watch at dps.psx.com.pk if more coverage is
   needed) — this one page gives price, P/E, ROE/ROA, dividend yield, and avg 52-week
   volume for most of the universe in a single call. Run
   `python3 scripts/parse_market_snapshot.py <saved raw markdown>` to turn it into
   `data/market_snapshot.json`. This session's own network cannot reach PSX directly —
   Firecrawl's fetch is the only path, never a raw HTTP request or a Python package
   that hits PSX's site itself.
3. Run `python3 scripts/stage1_filter.py` on `data/market_snapshot.json` →
   `data/candidates.json` (`MAX_CANDIDATES = 150`, the liquidity floor usually leaves
   ~159 names so this is close to "every liquid-enough name," not a tight cut). Any
   universe ticker missing from the snapshot is skipped, not guessed.
4. Deep-screen candidates in **two phases**, in this priority order, because charts
   should cover as much of the 150 as credits allow even when fundamentals can't:
   - **Phase A — prices (do this first, for every candidate that lacks
     `data/price_cache/<ticker>.json`):** fetch `prices/eod` via Firecrawl Alexandria
     (`eodhd` provider, `period: "d"`, `from` a few months back), save to
     `data/price_cache/<ticker>.json`, then run
     `python3 scripts/compute_technicals.py <ticker>`. A candidate with price +
     technicals gets a chart on the dashboard even with no fundamentals yet — charts
     and composite scoring are independent.
   - **Phase B — fundamentals (whatever credit budget remains, in Stage 1 liquidity
     order, most liquid first):** fetch `fundamentals/company` (ticker `SYMBOL.KAR`,
     `filter: "General,Highlights,Financials"`), save to
     `data/fundamentals_cache/<ticker>.json`. This is what actually drives the
     composite score — a candidate without it stays "Pending" in the ranking table.
   - If Firecrawl returns `insufficient_credits` partway through either phase, stop
     that phase, keep whatever was fetched, and say so plainly in the commit message
     and to the user — don't retry in a loop. Coverage builds up incrementally across
     runs (a candidate already in `price_cache`/`fundamentals_cache` doesn't need
     refetching next week unless it's one of the top 5, which the daily job refreshes
     anyway).
   - EODHD does **not** cover PSX insider/institutional-holder data or
     earnings-calendar dates (confirmed by direct test) — don't try to fetch these,
     and don't fabricate them.
5. Run `python3 scripts/score.py` → ranks candidates (now including valuation-vs-peers
   from `data/market_snapshot.json`'s P/E and style tags), applies the sector cap and
   the group-concentration check (`data/group_affiliations.json`), writes
   `data/top5_history/<ISO-date>.json` and `data/latest_top5.json`. Then run
   `python3 scripts/build_full_ranking.py` to rebuild
   `data/kmi_full_ranking_dataset.json` for all 150 candidates (both scripts share
   the same `score_all_candidates()` function in `scripts/score.py`, so they can't
   drift apart).
6. Run `python3 scripts/log_backtest.py` to append this week's picks + price-at-pick
   to `data/backtest_log/<date>.json` (silently skips if today's file already exists).
7. For the new top 5, pull same-day news via Firecrawl search (one query per company)
   and write `data/daily/<ISO-date>.json` (same shape the daily job produces).
8. Refresh `data/sector_policy_notes.json`: one Firecrawl search per sector actually
   represented among the current candidates (see the file's existing `sectors` keys
   for the pattern), looking for recent tax/subsidy/regulatory news. Keep each note
   short, cite a source URL, and tag a rough `direction`.
9. Refresh `data/macro_snapshot.json` if its `fetched_at` is more than ~2-4 weeks old:
   SBP policy rate, CPI inflation, PKR/USD, IMF program status (one or two Firecrawl
   searches). This is slower-moving than the sector notes — don't re-fetch every week
   if nothing's likely to have changed.
10. `data/group_affiliations.json` only needs touching when a new candidate enters the
    list that might belong to a known conglomerate (Fauji Foundation, Engro, Attock,
    Bibojee/Ghandhara, Nishat, Yunus Brothers, Atlas, etc.) — it's hand-researched,
    not re-fetched every run. Check new candidates against it; add a sourced entry if
    you find a real, citable group tie.
11. Run `python3 scripts/build_static_dashboard.py` and
    `python3 scripts/build_static_dashboard_v2.py` to rebuild both dashboards (and
    their per-ticker `docs/prices/`, `docs/technicals/`, `docs/v2/prices/`,
    `docs/v2/technicals/` chart data).
12. Commit and push everything changed under `data/` and `docs/` with a short message
    (e.g. `weekly screen YYYY-MM-DD`). GitHub Pages rebuilds both dashboards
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
5. Run `python3 scripts/build_static_dashboard.py` and
   `python3 scripts/build_static_dashboard_v2.py` to rebuild both dashboards with the
   refreshed prices/technicals/news (the top 5 list itself does not change between
   weekly runs, so skip steps 8-10 above on a daily run).
6. Commit and push `data/daily/<ISO-date>.json`, `data/price_cache/` changes, and
   both `docs/index.html` and `docs/v2/index.html` (plus their chart-data folders).

## Conventions

- All dates are ISO (`YYYY-MM-DD`). All PKR amounts stay in PKR (don't convert).
- Scripts never make network calls themselves — this environment's network policy
  blocks direct requests to PSX's own site, and scripts have no API keys of their
  own. Every fetch (scrape, search, or Alexandria/eodhd) is done by the agent
  directly with its Firecrawl MCP tools; scripts only read/write local JSON and do
  the math (filtering, scoring, technical indicators).
- Missing/null data in a company's fundamentals: skip that sub-score, don't fail the
  whole run, and note the gap in that company's rationale text.
- `data/group_affiliations.json`, `data/sector_policy_notes.json`, and
  `data/macro_snapshot.json` are all best-effort research, not authoritative sources —
  every entry should carry a source URL, and none of it should be presented as fact
  beyond what the source actually says.
