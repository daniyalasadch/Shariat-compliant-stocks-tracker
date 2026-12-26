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
  .entry-ref {{ background: #15181c; border: 1px solid var(--border); border-radius: 6px; padding: 10px 12px; margin: 10px 0; font-size: 13px; }}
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
    <h2>All {candidate_count} Stage-1 candidates, ranked</h2>
    <div class="table-wrap scroll420">
      <table>
        <thead>
          <tr><th>Ticker</th><th>Name</th><th>Sector</th><th class="num">Composite</th><th>Deep-screened?</th></tr>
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

const rankBody = document.getElementById('ranking-rows');
for (const d of FULL_RANKING) {{
  const tr = document.createElement('tr');
  tr.innerHTML =
    '<td>' + d.ticker + '</td>' +
    '<td>' + d.name + '</td>' +
    '<td>' + (d.sector || '—') + '</td>' +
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
  div.innerHTML =
    '<div class="head"><span class="ticker">' + d.ticker + ' — ' + d.name + '</span>' +
    '<span class="score">composite ' + fmtNum(d.composite_score, 1) +
    ' (fundamental ' + fmtNum(d.fundamental_score, 1) + ', technical ' + fmtNum(d.technical_score, 1) + ')</span></div>' +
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
</script>
</body>
</html>
"""


def main():
    top5_doc = json.loads((DATA / "latest_top5.json").read_text())
    full_doc = json.loads((DATA / "kmi_full_ranking_dataset.json").read_text())
    top5 = top5_doc["top5"]
    full_ranking = full_doc["rows"]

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
    )

    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "index.html").write_text(html_out)
    print(f"Wrote {DOCS / 'index.html'} ({len(html_out)} bytes)")


if __name__ == "__main__":
    main()
