#!/usr/bin/env python3
"""Build the v2 static dashboard (docs/v2/index.html), live at
https://daniyalasadch.github.io/Shariat-compliant-stocks-tracker/v2/ --
separate from v1 at the repo root. Adds: volume on candlesticks, style
tags, valuation-vs-peers, group/concentration warnings, sector policy
notes, a macro snapshot, and a backtest-log placeholder. Same no-live-
queries, no-API-keys design as v1: everything is embedded at build time.
Re-run after every weekly/daily screen, then commit+push docs/v2/.
"""
import datetime as dt
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs" / "v2"

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KMI Stock Tracker v2 — Top 5</title>
<style>
  :root {{
    --fg: #e8e8e8; --fg-muted: #9a9a9a; --bg: #111214; --panel: #1b1c1f;
    --border: #2d2f33; --warn: #d9a441; --accent: #5ba8ff;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--fg); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
  .wrap {{ max-width: 1100px; margin: 0 auto; padding: 32px 20px 64px; display: flex; flex-direction: column; gap: 28px; }}
  h1 {{ font-weight: 500; font-size: 28px; margin: 0; }}
  .subtitle {{ color: var(--fg-muted); font-size: 15px; margin: 6px 0 0; }}
  .caveat {{ background: var(--panel); border: 1px solid var(--border); border-left: 3px solid var(--warn); border-radius: 8px; padding: 14px 16px; font-size: 13px; color: var(--fg-muted); line-height: 1.5; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 18px; }}
  .card .label {{ font-size: 12px; color: var(--fg-muted); }}
  .card .value {{ font-size: 26px; font-variant-numeric: tabular-nums; margin-top: 4px; }}
  h2 {{ font-size: 18px; font-weight: 500; margin: 0 0 10px; }}
  .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 14px; white-space: nowrap; }}
  thead th {{ color: var(--fg-muted); font-weight: 500; border-bottom: 1px solid var(--border); font-size: 12px; }}
  tbody tr:not(:last-child) td {{ border-bottom: 1px solid var(--border); }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .chart-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 18px; }}
  .bar-tooltip {{ position: absolute; pointer-events: none; background: #26282c; border: 1px solid var(--border); color: #ccc; border-radius: 6px; padding: 4px 8px; font-size: 12px; opacity: 0; transition: opacity 120ms; }}
  .rationale-list {{ display: flex; flex-direction: column; gap: 12px; }}
  .rationale-item {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 14px 16px; }}
  .rationale-item .head {{ display: flex; justify-content: space-between; gap: 10px; }}
  .rationale-item .ticker {{ font-weight: 500; }}
  .rationale-item .score {{ color: var(--fg-muted); font-variant-numeric: tabular-nums; }}
  .rationale-item .notes {{ font-size: 12.5px; color: var(--fg-muted); margin-top: 6px; }}
  .rationale-item .notes-heading {{ font-size: 12px; color: var(--fg); font-weight: 600; margin-top: 10px; }}
  .rationale-item .notes-list {{ margin: 4px 0 0; padding-left: 18px; font-size: 13px; line-height: 1.5; }}
  .rationale-item .notes-list li {{ margin-bottom: 3px; }}
  .entry-ref {{ background: #15181c; border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; margin: 10px 0; font-size: 13px; }}
  .updated-at {{ color: var(--fg-muted); font-size: 12.5px; margin: 4px 0 0; }}
  .filter-bar {{ display: flex; flex-wrap: wrap; align-items: flex-end; gap: 14px; margin: 10px 0 14px; }}
  .filter-bar label {{ display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--fg-muted); }}
  .filter-bar select, .filter-bar input {{ background: var(--panel); border: 1px solid var(--border); border-radius: 6px; color: var(--fg); padding: 6px 8px; font-size: 13px; }}
  .filter-bar input[type="number"] {{ width: 80px; }}
  .filter-bar button {{ background: var(--panel); border: 1px solid var(--border); border-radius: 6px; color: var(--fg); padding: 7px 12px; font-size: 13px; cursor: pointer; }}
  .filter-bar button:hover {{ border-color: var(--fg-muted); }}
  .filter-count {{ font-size: 12.5px; color: var(--fg-muted); }}
  .signal-badge {{ display: inline-block; font-size: 11.5px; font-weight: 600; padding: 2px 9px; border-radius: 10px; border: 1px solid; cursor: default; }}
  .signal-favorable {{ color: #4ade80; border-color: #4ade8055; background: #4ade8014; }}
  .signal-mixed {{ color: #facc15; border-color: #facc1555; background: #facc1514; }}
  .signal-unfavorable {{ color: #f87171; border-color: #f8717155; background: #f8717114; }}
  .signal-pending {{ color: var(--fg-muted); border-color: var(--border); background: var(--panel); }}
  .signal-line {{ margin: 8px 0; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }}
  .context-tag {{ font-size: 11px; font-weight: 400; color: var(--fg-muted); background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 2px 9px; margin-left: 8px; vertical-align: middle; }}
  .macro-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }}
  .macro-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 14px 16px; }}
  .macro-card .label {{ font-size: 12px; color: var(--fg-muted); }}
  .macro-card .value {{ font-size: 20px; margin-top: 4px; font-variant-numeric: tabular-nums; }}
  .macro-card .asof {{ font-size: 11px; color: var(--fg-muted); margin-top: 4px; }}
  .policy-list {{ display: flex; flex-direction: column; gap: 10px; }}
  .policy-item {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px; font-size: 13.5px; }}
  .policy-item .head {{ display: flex; justify-content: space-between; gap: 10px; font-weight: 600; margin-bottom: 4px; }}
  .policy-item .dir-tag {{ font-size: 11px; font-weight: 500; padding: 2px 8px; border-radius: 10px; }}
  .dir-negative {{ background: #3a1f1f; color: #f0a8a8; }}
  .dir-positive_if_implemented, .dir-positive {{ background: #1f3a24; color: #a8e0b4; }}
  .dir-mixed, .dir-mixed_improving, .dir-negative_pressure_pending {{ background: #3a331f; color: #e0c98a; }}
  .concentration-warning {{ background: #2a1414; border: 1px solid #5a2a2a; border-left: 3px solid var(--down, #e5534b); border-radius: 8px; padding: 12px 16px; font-size: 13.5px; color: #f0bcbc; margin: -8px 0 0; }}
  .style-tag {{ display: inline-block; font-size: 11px; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 1px 8px; margin: 1px 2px 1px 0; }}
  .val-cheap {{ color: #3fb950; }}
  .val-expensive {{ color: #e5534b; }}
  .val-in_line {{ color: var(--fg-muted); }}
  .group-note {{ font-size: 12px; color: #e0c98a; margin-top: 4px; }}
  nav.topnav {{ font-size: 13px; }}
  nav.topnav a {{ margin-right: 14px; }}
  .chart-controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 16px; margin-bottom: 14px; }}
  .chart-controls label {{ font-size: 13px; color: var(--fg-muted); display: flex; align-items: center; gap: 8px; }}
  .chart-controls select {{ background: var(--bg); color: var(--fg); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; font-size: 13px; }}
  .toggle-group {{ display: inline-flex; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; }}
  .toggle-btn {{ background: var(--bg); color: var(--fg-muted); border: none; padding: 6px 14px; font-size: 13px; cursor: pointer; }}
  .toggle-btn[aria-pressed="true"] {{ background: var(--accent); color: #0b0c0e; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 16px; margin-top: 10px; font-size: 12px; color: var(--fg-muted); }}
  .legend span {{ display: flex; align-items: center; gap: 6px; }}
  .swatch {{ display: inline-block; width: 12px; height: 12px; border-radius: 2px; }}
  .swatch.up {{ background: #3fb950; }}
  .swatch.down {{ background: #e5534b; }}
  .swatch.line {{ width: 16px; height: 0; border-top: 2px dashed; border-radius: 0; }}
  .swatch.line.support {{ border-color: #3fb950; }}
  .swatch.line.resistance {{ border-color: #e5534b; }}
  .scroll420 {{ max-height: 420px; overflow-y: auto; }}
  details {{ font-size: 13px; color: var(--fg-muted); }}
  a {{ color: var(--accent); }}
  footer {{ color: var(--fg-muted); font-size: 12px; border-top: 1px solid var(--border); padding-top: 14px; }}
  .bar {{ fill: var(--accent); }}
  .tick text {{ fill: var(--fg-muted); font-size: 11px; }}
  .domain {{ stroke: var(--border); }}
</style>
</head>
<body>
<div class="wrap">

  <header>
    <nav class="topnav"><a href="index.html">Dashboard</a><a href="faq.html">FAQ — what do these terms mean?</a><a href="../index.html">v1 (original)</a></nav>
    <h1>KMI Stock Tracker v2 — Top 5</h1>
    <p class="subtitle" id="subtitle"></p>
    <p class="updated-at">Updated {updated_at}</p>
  </header>

  <div class="caveat">
    <strong>Provisional first run ({generated_at}).</strong> Firecrawl credits ran out after {screened_count} of {candidate_count} Stage&#8209;1 candidates were fundamentally deep-screened. The remaining {pending_count} ({pending_list}) are pending and may change this ranking once screened. This is research and ranking only &mdash; it never places trades, and it is not financial advice.
  </div>

  {concentration_banner_html}

  <div class="cards">
    <div class="card"><div class="label">Candidates (Stage 1, liquidity-filtered)</div><div class="value">{candidate_count}</div></div>
    <div class="card"><div class="label">Deep-screened so far</div><div class="value">{screened_count}</div></div>
    <div class="card"><div class="label">Top 5 avg composite score</div><div class="value">{avg_composite}</div></div>
  </div>

  <section>
    <h2>Macro snapshot <span class="context-tag">context, not scored</span></h2>
    <div class="macro-grid">
      <div class="macro-card"><div class="label">SBP policy rate</div><div class="value">{macro_policy_rate}%</div><div class="asof">as of {macro_policy_rate_asof}</div></div>
      <div class="macro-card"><div class="label">Inflation (CPI)</div><div class="value">{macro_inflation}%</div><div class="asof">{macro_inflation_asof}</div></div>
      <div class="macro-card"><div class="label">PKR / USD</div><div class="value">{macro_pkr_usd}</div><div class="asof">as of {macro_pkr_usd_asof}</div></div>
      <div class="macro-card"><div class="label">IMF program</div><div class="value">{macro_imf_status}</div><div class="asof">&nbsp;</div></div>
    </div>
    <p class="notes">Macro context only &mdash; not used in the composite score. See the <a href="faq.html#macro">FAQ</a> for sources and what each figure means.</p>
  </section>

  <section>
    <h2>Sector policy watch</h2>
    <div class="policy-list">{policy_notes_html}</div>
    <p class="notes">One weekly web scan per sector represented in the current candidate pool &mdash; a best-effort news digest, not a legal or tax advisory. See the <a href="faq.html#policy">FAQ</a>.</p>
  </section>

  <section>
    <h2>Top 5</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Ticker</th><th>Name</th><th>Sector</th><th>Style</th><th class="num">Price (PKR)</th><th class="num">P/E</th><th>vs. peers</th><th class="num">Support</th><th class="num">Resistance</th><th class="num">Composite</th><th class="num">Fundamental</th><th class="num">Technical</th></tr>
        </thead>
        <tbody id="top5-rows"></tbody>
      </table>
    </div>
  </section>

  <section>
    <h2>Composite score, top 5</h2>
    <div class="chart-card">
      <div id="bar-chart-box" style="position:relative;">
        <svg id="barchart" style="width:100%; display:block;"></svg>
        <div class="bar-tooltip" id="bar-tooltip"></div>
      </div>
    </div>
  </section>

  <section>
    <h2>Why these five</h2>
    <div class="rationale-list" id="rationale"></div>
  </section>

  <section>
    <h2>Price chart with support &amp; resistance</h2>
    <div class="chart-card">
      <div class="chart-controls">
        <label>Company
          <select id="chart-ticker-select"></select>
        </label>
        <div class="toggle-group" role="group" aria-label="Candle timeframe">
          <button type="button" class="toggle-btn" data-timeframe="daily" aria-pressed="true">Daily</button>
          <button type="button" class="toggle-btn" data-timeframe="weekly" aria-pressed="false">Weekly</button>
        </div>
      </div>
      <div id="candle-status" class="notes" style="margin-bottom:8px;"></div>
      <div id="candle-chart-box" style="position:relative;">
        <svg id="candlechart" style="width:100%; display:block;"></svg>
        <div class="bar-tooltip" id="candle-tooltip"></div>
      </div>
      <div class="legend">
        <span><i class="swatch up"></i> Up day/week</span>
        <span><i class="swatch down"></i> Down day/week</span>
        <span><i class="swatch line support"></i> Support</span>
        <span><i class="swatch line resistance"></i> Resistance</span>
      </div>
      <p class="notes" style="margin-top:10px;">Support and resistance here are recent price levels (last 60 trading days for the daily view, last 26 weeks for the weekly view) where the price has previously turned — not predictions and not buy/sell signals. See the <a href="faq.html#support-resistance">FAQ</a> for what these terms mean.</p>
    </div>
  </section>

  <section>
    <h2>All {candidate_count} Stage-1 candidates, ranked</h2>
    <p class="notes">Price, volume, P/B and a Signal added, plus filters by style, valuation, P/E and signal &mdash; see the <a href="faq.html#price-volume-pb">FAQ</a> and <a href="faq.html#signal">what Signal means</a>.</p>
    <div class="filter-bar">
      <label>Style
        <select id="filter-style">
          <option value="">All</option>
          <option value="Growth">Growth</option>
          <option value="Value">Value</option>
          <option value="Dividend">Dividend</option>
          <option value="Momentum">Momentum</option>
          <option value="Balanced">Balanced</option>
        </select>
      </label>
      <label>vs. peers
        <select id="filter-valuation">
          <option value="">All</option>
          <option value="cheap">Cheap</option>
          <option value="in_line">In line</option>
          <option value="expensive">Expensive</option>
        </select>
      </label>
      <label>Signal
        <select id="filter-signal">
          <option value="">All</option>
          <option value="Favorable">Favorable</option>
          <option value="Mixed">Mixed</option>
          <option value="Unfavorable">Unfavorable</option>
          <option value="Pending">Pending</option>
        </select>
      </label>
      <label>P/E min
        <input type="number" id="filter-pe-min" step="0.1" placeholder="any">
      </label>
      <label>P/E max
        <input type="number" id="filter-pe-max" step="0.1" placeholder="any">
      </label>
      <button type="button" id="filter-reset">Reset</button>
      <span class="filter-count" id="filter-count"></span>
    </div>
    <div class="table-wrap scroll420">
      <table>
        <thead>
          <tr><th>Ticker</th><th>Name</th><th>Sector</th><th>Style</th><th class="num">Price</th><th class="num">Volume</th><th class="num">P/E</th><th class="num">P/B</th><th>vs. peers</th><th title="This tool's own research synthesis -- not financial advice or an instruction to buy/sell. See FAQ.">Signal&nbsp;&#9432;</th><th class="num">Composite</th><th>Deep-screened?</th></tr>
        </thead>
        <tbody id="ranking-rows"></tbody>
      </table>
    </div>
  </section>

  <section>
    <h2>Track record <span class="context-tag">started {backtest_start}</span></h2>
    <div class="card">
      <p class="notes">Every weekly screen logs its top-5 picks and the price at the time, starting {backtest_start}. {backtest_weeks_note} Once there's enough history, realized returns vs. just holding the KSE-100 will show up here &mdash; this methodology hasn't been proven out yet, and this log is how we'll find out.</p>
    </div>
  </section>

  <details>
    <summary>Methodology</summary>
    <p>Universe: PSX KMI All Shares Islamic Index (Shariah-compliant, official PSX notice). Stage 1 is a cheap liquidity/momentum filter over the whole universe; Stage 2 deep-screens only the survivors on 12 quarters of fundamentals plus daily/weekly technicals (support, resistance, RSI, MACD, moving averages). Composite = 0.6 &times; fundamental + 0.4 &times; technical, max 2 picks per sector. v2 adds: style tags, P/E-vs-sector-peers, known group/related-party tagging with a concentration warning, a weekly sector policy scan, a macro context snapshot, and a running backtest log. Full detail in <a href="https://github.com/daniyalasadch/shariat-compliant-stocks-tracker/blob/main/docs/METHODOLOGY.md">docs/METHODOLOGY.md</a>.</p>
  </details>

  <footer>
    Generated {generated_at} from <a href="https://github.com/daniyalasadch/shariat-compliant-stocks-tracker">daniyalasadch/shariat-compliant-stocks-tracker</a>. Static page, no live data, no API keys. Research and ranking only &mdash; never trading advice, never places trades. Last updated {updated_at}.
  </footer>

</div>

<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<script>
const TOP5 = {top5_json};
const FULL_RANKING = {full_ranking_json};
const CHART_TICKERS = {chart_tickers_json};

function fmtNum(n, digits) {{
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return Number(n).toLocaleString('en-US', {{ minimumFractionDigits: digits, maximumFractionDigits: digits }});
}}

function fmtVolume(d) {{
  const v = d.last_volume;
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  const n = Number(v);
  const compact = n >= 1e6 ? (n / 1e6).toFixed(2) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(0) + 'K' : String(Math.round(n));
  return d.last_volume_is_daily ? compact : compact + ' (avg)';
}}

document.getElementById('subtitle').textContent =
  "This run's top pick is " + (TOP5[0] ? TOP5[0].ticker : '—') +
  " at a composite score of " + (TOP5[0] ? fmtNum(TOP5[0].composite_score, 1) : '—') +
  ", out of " + FULL_RANKING.length + " candidates screened.";

function styleTagsHtml(tags) {{
  if (!tags || !tags.length) return '—';
  return tags.map(t => '<span class="style-tag">' + t + '</span>').join('');
}}

function valuationHtml(d) {{
  if (!d.valuation_read) return '—';
  const label = {{cheap: 'Cheap', expensive: 'Expensive', in_line: 'In line'}}[d.valuation_read] || d.valuation_read;
  return '<span class="val-' + d.valuation_read + '">' + label + '</span>';
}}

const top5Body = document.getElementById('top5-rows');
for (const d of TOP5) {{
  const tr = document.createElement('tr');
  tr.innerHTML =
    '<td>' + d.ticker + '</td>' +
    '<td>' + d.name + '</td>' +
    '<td>' + (d.sector || '—') + '</td>' +
    '<td>' + styleTagsHtml(d.style_tags) + '</td>' +
    '<td class="num">' + fmtNum(d.price, 2) + '</td>' +
    '<td class="num">' + (d.pe_ratio ? fmtNum(d.pe_ratio, 1) : '—') + '</td>' +
    '<td>' + valuationHtml(d) + '</td>' +
    '<td class="num">' + (d.entry_reference ? fmtNum(d.entry_reference.near_term_support, 2) : '—') + '</td>' +
    '<td class="num">' + (d.entry_reference ? fmtNum(d.entry_reference.near_term_resistance, 2) : '—') + '</td>' +
    '<td class="num">' + fmtNum(d.composite_score, 1) + '</td>' +
    '<td class="num">' + fmtNum(d.fundamental_score, 1) + '</td>' +
    '<td class="num">' + fmtNum(d.technical_score, 1) + '</td>';
  top5Body.appendChild(tr);
}}

const rankBody = document.getElementById('ranking-rows');
const filterCount = document.getElementById('filter-count');
const styleSel = document.getElementById('filter-style');
const valSel = document.getElementById('filter-valuation');
const signalSel = document.getElementById('filter-signal');
const peMinInput = document.getElementById('filter-pe-min');
const peMaxInput = document.getElementById('filter-pe-max');
const filterResetBtn = document.getElementById('filter-reset');

function signalHtml(d) {{
  if (!d.signal) return '—';
  return '<span class="signal-badge signal-' + d.signal.toLowerCase() + '" title="' + (d.signal_reason || '').replace(/"/g, '&quot;') + '">' + d.signal + '</span>';
}}

function renderRankingRows(rows) {{
  rankBody.innerHTML = '';
  for (const d of rows) {{
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + d.ticker + '</td>' +
      '<td>' + d.name + '</td>' +
      '<td>' + (d.sector || '—') + '</td>' +
      '<td>' + styleTagsHtml(d.style_tags) + '</td>' +
      '<td class="num">' + fmtNum(d.last_close, 2) + '</td>' +
      '<td class="num">' + fmtVolume(d) + '</td>' +
      '<td class="num">' + (d.pe_ratio ? fmtNum(d.pe_ratio, 1) : '—') + '</td>' +
      '<td class="num">' + (d.price_to_book ? fmtNum(d.price_to_book, 2) : '—') + '</td>' +
      '<td>' + valuationHtml(d) + '</td>' +
      '<td>' + signalHtml(d) + '</td>' +
      '<td class="num">' + fmtNum(d.composite_score, 1) + '</td>' +
      '<td>' + (d.screened ? 'Yes' : 'Pending') + '</td>';
    rankBody.appendChild(tr);
  }}
  filterCount.textContent = rows.length === FULL_RANKING.length
    ? ''
    : 'Showing ' + rows.length + ' of ' + FULL_RANKING.length;
}}

function applyFilters() {{
  const style = styleSel.value;
  const valuation = valSel.value;
  const peMin = peMinInput.value === '' ? null : Number(peMinInput.value);
  const peMax = peMaxInput.value === '' ? null : Number(peMaxInput.value);
  const signal = signalSel.value;
  const filtered = FULL_RANKING.filter(d => {{
    if (style && !(d.style_tags || []).includes(style)) return false;
    if (valuation && d.valuation_read !== valuation) return false;
    if (signal && d.signal !== signal) return false;
    if (peMin !== null && (d.pe_ratio === null || d.pe_ratio === undefined || d.pe_ratio < peMin)) return false;
    if (peMax !== null && (d.pe_ratio === null || d.pe_ratio === undefined || d.pe_ratio > peMax)) return false;
    return true;
  }});
  renderRankingRows(filtered);
}}

[styleSel, valSel, signalSel, peMinInput, peMaxInput].forEach(el => el.addEventListener('input', applyFilters));
filterResetBtn.addEventListener('click', () => {{
  styleSel.value = '';
  valSel.value = '';
  signalSel.value = '';
  peMinInput.value = '';
  peMaxInput.value = '';
  applyFilters();
}});

renderRankingRows(FULL_RANKING);

function bulletList(items) {{
  if (!items || !items.length) return '<span class="notes">—</span>';
  return '<ul class="notes-list">' + items.map(t => '<li>' + t + '</li>').join('') + '</ul>';
}}

const rationale = document.getElementById('rationale');
for (const d of TOP5) {{
  const div = document.createElement('div');
  div.className = 'rationale-item';
  const entry = d.entry_reference;
  const entryHtml = entry
    ? '<div class="entry-ref"><strong>Reference range:</strong> current PKR ' + fmtNum(entry.current_price, 2) +
      ' &nbsp;|&nbsp; support ~PKR ' + fmtNum(entry.near_term_support, 2) +
      ' &nbsp;|&nbsp; resistance ~PKR ' + fmtNum(entry.near_term_resistance, 2) +
      '<div class="notes" style="margin-top:4px;">' + entry.note + '</div></div>'
    : '';
  const groupHtml = (d.groups && d.groups.length)
    ? '<div class="group-note">Group: ' + d.groups.map(g => g.group_name).join(', ') + '</div>'
    : '';
  const valHtml = d.valuation_note ? '<div class="notes" style="margin-top:6px;">' + d.valuation_note + '</div>' : '';
  const signalHtml = d.signal
    ? '<div class="signal-line"><span class="signal-badge signal-' + d.signal.toLowerCase() + '">' + d.signal + '</span>' +
      '<span class="notes">' + (d.signal_reason || '') + '</span></div>'
    : '';
  div.innerHTML =
    '<div class="head"><span class="ticker">' + d.ticker + ' — ' + d.name + ' ' + styleTagsHtml(d.style_tags) + '</span>' +
    '<span class="score">composite ' + fmtNum(d.composite_score, 1) +
    ' (fundamental ' + fmtNum(d.fundamental_score, 1) + ', technical ' + fmtNum(d.technical_score, 1) + ')</span></div>' +
    signalHtml +
    groupHtml +
    entryHtml +
    valHtml +
    '<div class="notes-heading">Fundamentals</div>' + bulletList(d.fundamental_notes) +
    '<div class="notes-heading">Technicals</div>' + bulletList(d.technical_notes);
  rationale.appendChild(div);
}}

(function drawChart() {{
  const box = document.getElementById('bar-chart-box');
  const tooltip = document.getElementById('bar-tooltip');
  const svg = d3.select('#barchart');
  const rows = TOP5.slice().sort((a, b) => b.composite_score - a.composite_score);

  function render() {{
    const width = box.clientWidth || 600;
    const height = 260;
    const margin = {{ top: 16, right: 16, bottom: 32, left: 40 }};
    const innerW = width - margin.left - margin.right;
    const innerH = height - margin.top - margin.bottom;

    svg.attr('viewBox', '0 0 ' + width + ' ' + height).attr('height', height);
    svg.selectAll('*').remove();
    const g = svg.append('g').attr('transform', 'translate(' + margin.left + ',' + margin.top + ')');

    const x = d3.scaleBand().domain(rows.map(d => d.ticker)).range([0, innerW]).padding(0.35);
    const y = d3.scaleLinear().domain([0, 100]).range([innerH, 0]);

    g.append('g').attr('class', 'grid').attr('color', '#2d2f33')
      .call(d3.axisLeft(y).ticks(4).tickSize(-innerW).tickFormat(''))
      .call(sel => sel.select('.domain').remove());

    g.append('g').attr('class', 'xaxis').attr('transform', 'translate(0,' + innerH + ')')
      .call(d3.axisBottom(x).tickSize(0));

    g.append('g').attr('class', 'yaxis').call(d3.axisLeft(y).ticks(4))
      .call(sel => sel.select('.domain').remove());

    g.selectAll('rect.bar').data(rows).enter().append('rect').attr('class', 'bar')
      .attr('x', d => x(d.ticker))
      .attr('width', x.bandwidth())
      .attr('y', d => y(d.composite_score))
      .attr('height', d => innerH - y(d.composite_score))
      .on('mouseenter', (event, d) => {{
        tooltip.textContent = d.ticker + ': ' + fmtNum(d.composite_score, 1);
        tooltip.style.opacity = 1;
      }})
      .on('mousemove', (event) => {{
        const rect = box.getBoundingClientRect();
        tooltip.style.left = (event.clientX - rect.left + 8) + 'px';
        tooltip.style.top = (event.clientY - rect.top + 8) + 'px';
      }})
      .on('mouseleave', () => {{ tooltip.style.opacity = 0; }});
  }}

  render();
  window.addEventListener('resize', render);
}})();

(function candleChart() {{
  const select = document.getElementById('chart-ticker-select');
  const statusEl = document.getElementById('candle-status');
  const box = document.getElementById('candle-chart-box');
  const tooltip = document.getElementById('candle-tooltip');
  const svg = d3.select('#candlechart');
  const toggleBtns = Array.from(document.querySelectorAll('.toggle-btn'));

  if (!CHART_TICKERS.length) {{
    statusEl.textContent = 'No deep-screened candidates with price history yet.';
    return;
  }}

  for (const t of CHART_TICKERS.slice().sort((a, b) => a.ticker.localeCompare(b.ticker))) {{
    const opt = document.createElement('option');
    opt.value = t.ticker;
    opt.textContent = t.ticker + ' — ' + t.name;
    select.appendChild(opt);
  }}
  const top5Tickers = new Set(TOP5.map(d => d.ticker));
  const defaultTicker = CHART_TICKERS.find(t => top5Tickers.has(t.ticker)) || CHART_TICKERS[0];
  select.value = defaultTicker.ticker;

  let timeframe = 'daily';
  const cache = {{}};

  function toWeekKey(dateStr) {{
    const d = new Date(dateStr + 'T00:00:00Z');
    const day = d.getUTCDay();
    const diff = (day === 0 ? -6 : 1) - day; // back to Monday
    d.setUTCDate(d.getUTCDate() + diff);
    return d.toISOString().slice(0, 10);
  }}

  function aggregateWeekly(rows) {{
    const byWeek = new Map();
    for (const r of rows) {{
      const key = toWeekKey(r.date);
      if (!byWeek.has(key)) {{
        byWeek.set(key, {{ date: key, open: r.open, high: r.high, low: r.low, close: r.close, volume: r.volume || 0 }});
      }} else {{
        const w = byWeek.get(key);
        w.high = Math.max(w.high, r.high);
        w.low = Math.min(w.low, r.low);
        w.close = r.close;
        w.volume += r.volume || 0;
      }}
    }}
    return Array.from(byWeek.values()).sort((a, b) => a.date.localeCompare(b.date));
  }}

  async function loadTicker(ticker) {{
    if (cache[ticker]) return cache[ticker];
    statusEl.textContent = 'Loading ' + ticker + '…';
    const [priceRes, techRes] = await Promise.all([
      fetch('prices/' + ticker + '.json'),
      fetch('technicals/' + ticker + '.json'),
    ]);
    const prices = await priceRes.json();
    const technicals = await techRes.json();
    const data = {{ prices, technicals }};
    cache[ticker] = data;
    return data;
  }}

  function render(data) {{
    const rows = timeframe === 'weekly'
      ? aggregateWeekly(data.prices).slice(-52)
      : data.prices.slice(-120);
    const support = timeframe === 'weekly'
      ? data.technicals.support_weekly_26w
      : data.technicals.support_daily_60d;
    const resistance = timeframe === 'weekly'
      ? data.technicals.resistance_weekly_26w
      : data.technicals.resistance_daily_60d;

    statusEl.textContent = rows.length + ' ' + timeframe + ' candles'
      + (support && resistance
          ? ' — support ~PKR ' + fmtNum(support, 2) + ', resistance ~PKR ' + fmtNum(resistance, 2)
          : '');

    const width = box.clientWidth || 700;
    const priceH = 280;
    const volH = 90;
    const gap = 14;
    const height = priceH + gap + volH + 32;
    const margin = {{ top: 16, right: 50, bottom: 32, left: 10 }};
    const innerW = width - margin.left - margin.right;
    const innerH = priceH - margin.top;
    const volTop = priceH + gap;
    const volInnerH = volH;

    svg.attr('viewBox', '0 0 ' + width + ' ' + height).attr('height', height);
    svg.selectAll('*').remove();
    const g = svg.append('g').attr('transform', 'translate(' + margin.left + ',' + margin.top + ')');
    const gv = svg.append('g').attr('transform', 'translate(' + margin.left + ',' + volTop + ')');

    const x = d3.scaleBand().domain(rows.map(d => d.date)).range([0, innerW]).padding(0.25);
    let lo = d3.min(rows, d => d.low);
    let hi = d3.max(rows, d => d.high);
    if (support) lo = Math.min(lo, support);
    if (resistance) hi = Math.max(hi, resistance);
    const pad = (hi - lo) * 0.08 || 1;
    const y = d3.scaleLinear().domain([lo - pad, hi + pad]).range([innerH, 0]);
    const maxVol = d3.max(rows, d => d.volume || 0) || 1;
    const yVol = d3.scaleLinear().domain([0, maxVol]).range([volInnerH, 0]);

    g.append('g').attr('color', '#2d2f33')
      .call(d3.axisLeft(y).ticks(5).tickSize(-innerW).tickFormat(''))
      .call(sel => sel.select('.domain').remove());

    g.append('g').attr('transform', 'translate(' + innerW + ',0)')
      .call(d3.axisRight(y).ticks(5).tickFormat(d => fmtNum(d, 0)))
      .call(sel => sel.select('.domain').remove());

    const everyNth = Math.ceil(rows.length / 8);
    gv.append('g').attr('transform', 'translate(0,' + volInnerH + ')')
      .call(d3.axisBottom(x).tickValues(rows.map(d => d.date).filter((_, i) => i % everyNth === 0)).tickSize(0));

    gv.append('g').attr('color', '#2d2f33')
      .call(d3.axisLeft(yVol).ticks(3).tickSize(-innerW).tickFormat(''))
      .call(sel => sel.select('.domain').remove());
    gv.append('g').attr('transform', 'translate(' + innerW + ',0)')
      .call(d3.axisRight(yVol).ticks(3).tickFormat(d3.format('.2s')))
      .call(sel => sel.select('.domain').remove());

    gv.append('text').attr('x', 0).attr('y', -4).attr('fill', 'var(--fg-muted)').attr('font-size', 11).text('Volume');

    gv.selectAll('rect.vol').data(rows).enter().append('rect').attr('class', 'vol')
      .attr('x', d => x(d.date)).attr('width', x.bandwidth())
      .attr('y', d => yVol(d.volume || 0))
      .attr('height', d => volInnerH - yVol(d.volume || 0))
      .attr('fill', d => d.close >= d.open ? '#3fb950' : '#e5534b')
      .attr('opacity', 0.55);

    if (support) {{
      g.append('line').attr('x1', 0).attr('x2', innerW).attr('y1', y(support)).attr('y2', y(support))
        .attr('stroke', '#3fb950').attr('stroke-dasharray', '4,3');
    }}
    if (resistance) {{
      g.append('line').attr('x1', 0).attr('x2', innerW).attr('y1', y(resistance)).attr('y2', y(resistance))
        .attr('stroke', '#e5534b').attr('stroke-dasharray', '4,3');
    }}

    const candle = g.selectAll('g.candle').data(rows).enter().append('g').attr('class', 'candle')
      .attr('transform', d => 'translate(' + x(d.date) + ',0)');

    candle.append('line')
      .attr('x1', x.bandwidth() / 2).attr('x2', x.bandwidth() / 2)
      .attr('y1', d => y(d.high)).attr('y2', d => y(d.low))
      .attr('stroke', d => d.close >= d.open ? '#3fb950' : '#e5534b');

    candle.append('rect')
      .attr('x', 0).attr('width', x.bandwidth())
      .attr('y', d => y(Math.max(d.open, d.close)))
      .attr('height', d => Math.max(1, Math.abs(y(d.open) - y(d.close))))
      .attr('fill', d => d.close >= d.open ? '#3fb950' : '#e5534b')
      .on('mouseenter', (event, d) => {{
        tooltip.innerHTML = d.date + '<br>O ' + fmtNum(d.open, 2) + ' H ' + fmtNum(d.high, 2)
          + ' L ' + fmtNum(d.low, 2) + ' C ' + fmtNum(d.close, 2);
        tooltip.style.opacity = 1;
      }})
      .on('mousemove', (event) => {{
        const rect = box.getBoundingClientRect();
        tooltip.style.left = (event.clientX - rect.left + 8) + 'px';
        tooltip.style.top = (event.clientY - rect.top + 8) + 'px';
      }})
      .on('mouseleave', () => {{ tooltip.style.opacity = 0; }});
  }}

  async function refresh() {{
    const data = await loadTicker(select.value);
    render(data);
  }}

  select.addEventListener('change', refresh);
  for (const btn of toggleBtns) {{
    btn.addEventListener('click', () => {{
      timeframe = btn.dataset.timeframe;
      for (const b of toggleBtns) b.setAttribute('aria-pressed', String(b === btn));
      refresh();
    }});
  }}
  window.addEventListener('resize', () => {{ if (cache[select.value]) render(cache[select.value]); }});

  refresh();
}})();
</script>
</body>
</html>
"""


def export_chart_data(full_ranking):
    """Copy OHLCV + technicals for every screened ticker into docs/prices/ and
    docs/technicals/, fetched on demand by the candlestick chart. Keeps the
    main page light instead of embedding ~1MB+ of price history inline."""
    prices_dir = DOCS / "prices"
    technicals_dir = DOCS / "technicals"
    prices_dir.mkdir(parents=True, exist_ok=True)
    technicals_dir.mkdir(parents=True, exist_ok=True)

    exported = []
    for row in full_ranking:
        # Charts only need price history + technicals, not fundamentals -- a
        # candidate can have a chart without a composite score yet.
        ticker = row["ticker"]
        price_src = DATA / "price_cache" / f"{ticker}.json"
        tech_src = DATA / "technicals_cache" / f"{ticker}.json"
        if not price_src.exists() or not tech_src.exists():
            continue
        (prices_dir / f"{ticker}.json").write_text(price_src.read_text())
        (technicals_dir / f"{ticker}.json").write_text(tech_src.read_text())
        exported.append({"ticker": ticker, "name": row.get("name"), "sector": row.get("sector")})
    return exported


def build_concentration_banner_html(concentration_warnings):
    if not concentration_warnings:
        return ""
    items = "".join(f"<li>{html.escape(w)}</li>" for w in concentration_warnings)
    return (
        '<div class="concentration-warning"><strong>Concentration warning:</strong> '
        f'<ul style="margin:6px 0 0; padding-left:18px;">{items}</ul></div>'
    )


def build_policy_notes_html(policy_doc, full_ranking):
    if not policy_doc:
        return "<p class=\"notes\">No policy notes available this run.</p>"
    present_tickers = {r["ticker"] for r in full_ranking}
    dir_labels = {
        "negative": "Negative", "positive": "Positive",
        "positive_if_implemented": "Positive, pending", "mixed": "Mixed",
        "mixed_improving": "Mixed, improving", "negative_pressure_pending": "Negative pressure, pending",
    }
    parts = []
    for sector_id, sector in policy_doc.get("sectors", {}).items():
        relevant = [t for t in sector.get("tickers", []) if t in present_tickers]
        if not relevant:
            continue
        direction = sector.get("direction", "")
        label = dir_labels.get(direction, direction or "—")
        name = sector_id.replace("_", " ").title()
        parts.append(
            '<div class="policy-item"><div class="head"><span>' + html.escape(name) +
            ' <span style="font-weight:400;color:var(--fg-muted);">(' + ", ".join(relevant) + ')</span></span>'
            f'<span class="dir-tag dir-{direction}">{html.escape(label)}</span></div>'
            f'<div>{html.escape(sector.get("note", ""))}</div></div>'
        )
    return "".join(parts) if parts else "<p class=\"notes\">No policy notes relevant to current candidates this run.</p>"


def main():
    top5_doc = json.loads((DATA / "latest_top5.json").read_text())
    full_doc = json.loads((DATA / "kmi_full_ranking_dataset.json").read_text())
    top5 = top5_doc["top5"]
    full_ranking = full_doc["rows"]
    concentration_warnings = top5_doc.get("concentration_warnings", [])

    macro_path = DATA / "macro_snapshot.json"
    macro = json.loads(macro_path.read_text()) if macro_path.exists() else {}
    policy_path = DATA / "sector_policy_notes.json"
    policy_doc = json.loads(policy_path.read_text()) if policy_path.exists() else None

    backtest_dir = DATA / "backtest_log"
    backtest_files = sorted(backtest_dir.glob("*.json")) if backtest_dir.exists() else []
    backtest_start = backtest_files[0].stem if backtest_files else top5_doc.get("generated_at", "—")
    n_weeks = len(backtest_files)
    backtest_weeks_note = (
        f"{n_weeks} week{'s' if n_weeks != 1 else ''} logged so far."
        if n_weeks else "This is the first week logged."
    )

    chart_tickers = export_chart_data(full_ranking)

    screened_count = sum(1 for r in full_ranking if r.get("screened"))
    pending_tickers = [r["ticker"] for r in full_ranking if not r.get("screened")]
    avg_composite = round(sum(d["composite_score"] for d in top5) / len(top5), 1) if top5 else "—"

    updated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    policy_rate = macro.get("policy_rate", {})
    inflation = macro.get("inflation_cpi", {})
    pkr_usd = macro.get("pkr_usd", {})
    imf = macro.get("imf_program", {})

    html_out = TEMPLATE.format(
        generated_at=html.escape(top5_doc.get("generated_at", "")),
        updated_at=updated_at,
        candidate_count=len(full_ranking),
        screened_count=screened_count,
        pending_count=len(pending_tickers),
        pending_list=", ".join(pending_tickers) if pending_tickers else "none",
        avg_composite=avg_composite,
        concentration_banner_html=build_concentration_banner_html(concentration_warnings),
        policy_notes_html=build_policy_notes_html(policy_doc, full_ranking),
        macro_policy_rate=policy_rate.get("value_pct", "—"),
        macro_policy_rate_asof=policy_rate.get("as_of", "—"),
        macro_inflation=inflation.get("value_pct", "—"),
        macro_inflation_asof=inflation.get("as_of", "—"),
        macro_pkr_usd=pkr_usd.get("value", "—"),
        macro_pkr_usd_asof=pkr_usd.get("as_of", "—"),
        macro_imf_status=html.escape(imf.get("status", "—")).title(),
        backtest_start=backtest_start,
        backtest_weeks_note=backtest_weeks_note,
        top5_json=json.dumps(top5),
        full_ranking_json=json.dumps(full_ranking),
        chart_tickers_json=json.dumps(chart_tickers),
    )

    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "index.html").write_text(html_out)
    print(f"Wrote {DOCS / 'index.html'} ({len(html_out)} bytes)")


if __name__ == "__main__":
    main()
