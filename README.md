# Shariat-compliant-stocks-tracker

A research agent that screens the **KMI All Shares Index** (PSX's full Shariah-compliant
universe, ~300+ companies) and tracks a daily-refreshed **top 5** shortlist for
investing — fundamentals, trend, and technicals. It never places trades.

## How it works

1. **Weekly screen** (`scripts/stage1_filter.py` → `scripts/score.py`): a cheap free-data
   filter narrows the ~300+ company universe to ~40-60 liquid, non-distressed candidates;
   each candidate then gets a 12-quarter fundamental deep-dive and a technical read,
   combined into a composite score. Top 5 is re-ranked.
2. **Daily refresh**: the current top 5 only get fresh price, support/resistance,
   and same-day news — cheap, runs every day.
3. **Dashboard**: a static, self-contained GitHub Pages site (no live queries, no
   API keys — data is baked in at build time) shows the top 5, candlestick charts,
   rationale, and the full ranked candidate list.
   - **v1**: https://daniyalasadch.github.io/shariat-compliant-stocks-tracker/
   - **v2**: https://daniyalasadch.github.io/shariat-compliant-stocks-tracker/v2/ —
     adds volume on the charts, style tags (Growth/Value/Dividend/Momentum),
     valuation vs. sector peers, group/related-party concentration warnings, weekly
     sector policy notes, a macro snapshot, and a running backtest log.

See `docs/METHODOLOGY.md` for exact scoring rules and data sources, and `CLAUDE.md`
for the step-by-step procedure the scheduled agent run follows.

## Compliance

- Universe is restricted to names on PSX's official KMI All Shares "Compliant" list.
- This repo and its scheduled runs only research and rank. **They never place trades.**

## Layout

```
docs/METHODOLOGY.md      scoring methodology, data sources
CLAUDE.md                 exact weekly/daily procedure for the scheduled agent run
scripts/                  helper scripts (free price data, filtering, scoring)
data/                     cached universe list, candidates, fundamentals, history
```
