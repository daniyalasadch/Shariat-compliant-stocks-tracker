#!/usr/bin/env python3
"""Parse a scstrade.com "Shariah Compliant Stocks" market-valuations page
(scraped to markdown by Firecrawl and saved under data/raw/) into
data/market_snapshot.json — the cheap price/volume snapshot Stage 1 filters
on. No network calls; the page markdown must already be saved locally.

This page's own compliance annotations are not trusted — stage1_filter.py
checks compliance against data/kmi_all_shares.json (the official PSX notice)
instead, so a ticker tagged "(NON-COMPLIANT)" here but absent from that list
is simply skipped there.

Usage: python3 parse_market_snapshot.py RAW_MARKDOWN_FILE
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

ROW_RE = re.compile(r"^\|\s*\[([A-Z0-9]+)\]\([^)]*\)\s*\|\s*(.+?)\s*\|(.+)\|$")


def to_float(cell):
    cell = cell.strip().replace(",", "").rstrip("%").strip()
    if cell in ("", "-", "N/A"):
        return None
    try:
        return float(cell)
    except ValueError:
        return None


def parse(markdown):
    rows = {}
    for line in markdown.splitlines():
        line = line.strip()
        m = ROW_RE.match(line)
        if not m:
            continue
        ticker, name, rest = m.group(1), m.group(2), m.group(3)
        cells = [c.strip() for c in rest.strip("|").split("|")]
        # Symbol | Name | Price | EPS Annual | EPS Latest | P/E | Exp P/E |
        # Price to BV | ROE | ROA | Dividend Yield | Avg 52 Weeks Vol
        if len(cells) < 9:
            continue
        price = to_float(cells[0])
        pe_ratio = to_float(cells[3]) if len(cells) > 3 else None
        price_to_bv = to_float(cells[5]) if len(cells) > 5 else None
        roe = to_float(cells[6]) if len(cells) > 6 else None
        roa = to_float(cells[7]) if len(cells) > 7 else None
        div_yield = to_float(cells[8]) if len(cells) > 8 else None
        avg_vol = to_float(cells[9]) if len(cells) > 9 else None
        if price is None or avg_vol is None:
            continue
        rows[ticker] = {
            "ticker": ticker,
            "name": name,
            "price": price,
            "volume": avg_vol,  # avg 52-week volume, used as the liquidity proxy
            "pe_ratio": pe_ratio if pe_ratio and pe_ratio > 0 else None,
            "price_to_book": price_to_bv,
            "roe_snapshot": roe,
            "roa_snapshot": roa,
            "dividend_yield_snapshot": div_yield,
        }
    return rows


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: parse_market_snapshot.py RAW_MARKDOWN_FILE")
    markdown = Path(sys.argv[1]).read_text()
    rows = parse(markdown)
    out = {
        "fetched_at": None,  # filled in by the caller/agent before saving
        "source": "scstrade.com Shariah Compliant Stocks market valuations page",
        "note": "volume is avg 52-week volume (liquidity proxy), not a single day's",
        "rows": list(rows.values()),
    }
    (DATA / "market_snapshot.json").write_text(json.dumps(out, indent=2))
    print(f"{len(rows)} rows written to data/market_snapshot.json")


if __name__ == "__main__":
    main()
