#!/usr/bin/env python3
"""Build a fully self-contained static dashboard (docs/index.html) from
data/latest_top5.json and data/kmi_full_ranking_dataset.json, for GitHub
Pages. No live queries, no API keys, no network calls at page-view time:
the data is embedded directly in the HTML at build time. Re-run this
after every weekly/daily screen, then commit+push docs/index.html.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KMI Stock Tracker — Top 5</title>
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
  .signal-badge {{ display: inline-block; font-size: 11.5px; font-weight: 600; padding: 2px 9px; border-radius: 10px; border: 1px solid; cursor: default; }}
  .signal-favorable {{ color: #4ade80; border-color: #4ade8055; background: #4ade8014; }}
  .signal-mixed {{ color: #facc15; border-color: #facc1555; background: #facc1514; }}
  .signal-unfavorable {{ color: #f87171; border-color: #f8717155; background: #f8717114; }}
  .signal-pending {{ color: var(--fg-muted); border-color: var(--border); background: var(--panel); }}
  .signal-line {{ margin: 8px 0; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }}
  .entry-ref {{ background: #15181c; border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; margin: 10px 0; font-size: 13px; }}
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
    <nav class="topnav"><a href="index.html">Dashboard</a><a href="faq.html">FAQ — what do these terms mean?</a><a href="v2/index.html">Try v2 (volume, valuation, policy &amp; macro context)</a></nav>
    <h1>KMI Stock Tracker — Top 5</h1>
    <p class="subtitle" id="subtitle"></p>
  </header>

  <div class="caveat">
    <strong>Provisional first run ({generated_at}).</strong> Firecrawl credits ran out after {screened_count} of {candidate_count} Stage&#8209;1 candidates were fundamentally deep-screened. The remaining {pending_count} ({pending_list}) are pending and may change this ranking once screened. This is research and ranking only &mdash; it never places trades, and it is not financial advice.
  </div>

  <div class="cards">
    <div class="card"><div class="label">Candidates (Stage 1, liquidity-filtered)</div><div class="value">{candidate_count}</div></div>
    <div class="card"><div class="label">Deep-screened so far</div><div class="value">{screened_count}</div></div>
    <div class="card"><div class="label">Top 5 avg composite score</div><div class="value">{avg_composite}</div></div>
  </div>

  <section>
    <h2>Top 5</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Ticker</th><th>Name</th><th>Sector</th><th class="num">Price (PKR)</th><th class="num">Support</th><th class="num">Resistance</th><th class="num">Composite</th><th class="num">Fundamental</th><th class="num">Technical</th></tr>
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
    <div class="table-wrap scroll420">
      <table>
        <thead>
          <tr><th>Ticker</th><th>Name</th><th>Sector</th><th title="This tool's own research synthesis -- not financial advice or an instruction to buy/sell. See FAQ.">Signal&nbsp;&#9432;</th><th class="num">Composite</th><th>Deep-screened?</th></tr>
        </thead>
        <tbody id="ranking-rows"></tbody>
      </table>
    </div>
  </section>

  <details>
    <summary>Methodology</summary>
    <p>Universe: PSX KMI All Shares Islamic Index (Shariah-compliant, official PSX notice). Stage 1 is a cheap liquidity/momentum filter over the whole universe; Stage 2 deep-screens only the survivors on 12 quarters of fundamentals plus daily/weekly technicals (support, resistance, RSI, MACD, moving averages). Composite = 0.6 &times; fundamental + 0.4 &times; technical, max 2 picks per sector. Full detail in <a href="https://github.com/daniyalasadch/shariat-compliant-stocks-tracker/blob/main/docs/METHODOLOGY.md">docs/METHODOLOGY.md</a>.</p>
  </details>

  <footer>
    Generated {generated_at} from <a href="https://github.com/daniyalasadch/shariat-compliant-stocks-tracker">daniyalasadch/shariat-compliant-stocks-tracker</a>. Static page, no live data, no API keys. Research and ranking only &mdash; never trading advice, never places trades.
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

document.getElementById('subtitle').textContent =
  "This run's top pick is " + (TOP5[0] ? TOP5[0].ticker : '—') +
  " at a composite score of " + (TOP5[0] ? fmtNum(TOP5[0].composite_score, 1) : '—') +
  ", out of " + FULL_RANKING.length + " candidates screened.";

const top5Body = document.getElementById('top5-rows');
for (const d of TOP5) {{
  const tr = document.createElement('tr');
  tr.innerHTML =
    '<td>' + d.ticker + '</td>' +
    '<td>' + d.name + '</td>' +
    '<td>' + (d.sector || '—') + '</td>' +
    '<td class="num">' + fmtNum(d.price, 2) + '</td>' +
    '<td class="num">' + (d.entry_reference ? fmtNum(d.entry_reference.near_term_support, 2) : '—') + '</td>' +
    '<td class="num">' + (d.entry_reference ? fmtNum(d.entry_reference.near_term_resistance, 2) : '—') + '</td>' +
    '<td class="num">' + fmtNum(d.composite_score, 1) + '</td>' +
    '<td class="num">' + fmtNum(d.fundamental_score, 1) + '</td>' +
    '<td class="num">' + fmtNum(d.technical_score, 1) + '</td>';
  top5Body.appendChild(tr);
}}

function signalHtml(d) {{
  if (!d.signal) return '—';
  return '<span class="signal-badge signal-' + d.signal.toLowerCase() + '" title="' + (d.signal_reason || '').replace(/"/g, '&quot;') + '">' + d.signal + '</span>';
}}

const rankBody = document.getElementById('ranking-rows');
for (const d of FULL_RANKING) {{
  const tr = document.createElement('tr');
  tr.innerHTML =
    '<td>' + d.ticker + '</td>' +
    '<td>' + d.name + '</td>' +
    '<td>' + (d.sector || '—') + '</td>' +
    '<td>' + signalHtml(d) + '</td>' +
    '<td class="num">' + fmtNum(d.composite_score, 1) + '</td>' +
    '<td>' + (d.screened ? 'Yes' : 'Pending') + '</td>';
  rankBody.appendChild(tr);
}}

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
  const signalLineHtml = d.signal
    ? '<div class="signal-line"><span class="signal-badge signal-' + d.signal.toLowerCase() + '">' + d.signal + '</span>' +
      '<span class="notes">' + (d.signal_reason || '') + '</span></div>'
    : '';
  div.innerHTML =
    '<div class="head"><span class="ticker">' + d.ticker + ' — ' + d.name + '</span>' +
    '<span class="score">composite ' + fmtNum(d.composite_score, 1) +
    ' (fundamental ' + fmtNum(d.fundamental_score, 1) + ', technical ' + fmtNum(d.technical_score, 1) + ')</span></div>' +
    signalLineHtml +
    entryHtml +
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
        byWeek.set(key, {{ date: key, open: r.open, high: r.high, low: r.low, close: r.close }});
      }} else {{
        const w = byWeek.get(key);
        w.high = Math.max(w.high, r.high);
        w.low = Math.min(w.low, r.low);
        w.close = r.close;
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
    const height = 320;
    const margin = {{ top: 16, right: 50, bottom: 32, left: 10 }};
    const innerW = width - margin.left - margin.right;
    const innerH = height - margin.top - margin.bottom;

    svg.attr('viewBox', '0 0 ' + width + ' ' + height).attr('height', height);
    svg.selectAll('*').remove();
    const g = svg.append('g').attr('transform', 'translate(' + margin.left + ',' + margin.top + ')');

    const x = d3.scaleBand().domain(rows.map(d => d.date)).range([0, innerW]).padding(0.25);
    let lo = d3.min(rows, d => d.low);
    let hi = d3.max(rows, d => d.high);
    if (support) lo = Math.min(lo, support);
    if (resistance) hi = Math.max(hi, resistance);
    const pad = (hi - lo) * 0.08 || 1;
    const y = d3.scaleLinear().domain([lo - pad, hi + pad]).range([innerH, 0]);

    g.append('g').attr('color', '#2d2f33')
      .call(d3.axisLeft(y).ticks(5).tickSize(-innerW).tickFormat(''))
      .call(sel => sel.select('.domain').remove());

    g.append('g').attr('transform', 'translate(' + innerW + ',0)')
      .call(d3.axisRight(y).ticks(5).tickFormat(d => fmtNum(d, 0)))
      .call(sel => sel.select('.domain').remove());

    const everyNth = Math.ceil(rows.length / 8);
    g.append('g').attr('transform', 'translate(0,' + innerH + ')')
      .call(d3.axisBottom(x).tickValues(rows.map(d => d.date).filter((_, i) => i % everyNth === 0)).tickSize(0));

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


def main():
    top5_doc = json.loads((DATA / "latest_top5.json").read_text())
    full_doc = json.loads((DATA / "kmi_full_ranking_dataset.json").read_text())
    top5 = top5_doc["top5"]
    full_ranking = full_doc["rows"]

    chart_tickers = export_chart_data(full_ranking)

    screened_count = sum(1 for r in full_ranking if r.get("screened"))
    pending_tickers = [r["ticker"] for r in full_ranking if not r.get("screened")]
    avg_composite = round(sum(d["composite_score"] for d in top5) / len(top5), 1) if top5 else "—"

    html_out = TEMPLATE.format(
        generated_at=html.escape(top5_doc.get("generated_at", "")),
        candidate_count=len(full_ranking),
        screened_count=screened_count,
        pending_count=len(pending_tickers),
        pending_list=", ".join(pending_tickers) if pending_tickers else "none",
        avg_composite=avg_composite,
        top5_json=json.dumps(top5),
        full_ranking_json=json.dumps(full_ranking),
        chart_tickers_json=json.dumps(chart_tickers),
    )

    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "index.html").write_text(html_out)
    print(f"Wrote {DOCS / 'index.html'} ({len(html_out)} bytes)")


if __name__ == "__main__":
    main()
