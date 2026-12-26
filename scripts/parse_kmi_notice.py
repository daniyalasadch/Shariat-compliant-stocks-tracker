#!/usr/bin/env python3
"""Parse a PSX "KMI All Share Islamic Index" recomposition notice (scraped to
markdown by Firecrawl and saved under data/raw/) into data/kmi_all_shares.json
— the cached universe of currently-Compliant tickers.

This runs roughly twice a year, whenever PSX publishes a new recomposition
notice (see docs/METHODOLOGY.md). No network calls; the notice markdown must
already be saved locally.

Usage: python3 parse_kmi_notice.py RAW_MARKDOWN_FILE EFFECTIVE_DATE
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*([A-Z0-9]+)\s*\|\s*(.+?)\s*\|")


def is_compliant(status_field):
    status_field = status_field.strip()
    return status_field.startswith("Compliant") and "Non-Compliant" not in status_field


# ETFs are funds, not operating companies — fundamentals screening doesn't
# apply to them, so they're excluded from the stock universe.
ETF_SUFFIX = "ETF"
# Rows the scraped PDF table garbled into a bogus duplicate (manually verified
# against the source notice): PANM is an OCR duplicate of FANM (First Al Noor
# Modaraba) under the wrong ticker/name.
KNOWN_BAD_TICKERS = {"PANM"}


def parse(markdown):
    companies = {}
    for line in markdown.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        m = ROW_RE.match(line)
        if not m:
            continue
        ticker = m.group(2)
        if ticker.endswith(ETF_SUFFIX) or ticker in KNOWN_BAD_TICKERS:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        name = cells[2]
        # Status is usually the second-to-last or third-to-last non-empty cell
        # containing the word "Compliant"; scan from the right since table
        # shape varies slightly between the main list, REITs, and ETFs.
        status = None
        for cell in reversed(cells):
            if "Compliant" in cell:
                status = cell
                break
        if status is None:
            continue
        compliant = is_compliant(status)
        existing = companies.get(ticker)
        if existing is None or (compliant and not existing["compliant"]):
            companies[ticker] = {
                "ticker": ticker,
                "name": name,
                "status": "Compliant" if compliant else "Non-Compliant",
                "compliant": compliant,
            }
    return companies


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: parse_kmi_notice.py RAW_MARKDOWN_FILE EFFECTIVE_DATE")
    raw_path, effective_date = Path(sys.argv[1]), sys.argv[2]
    markdown = raw_path.read_text()
    companies = parse(markdown)

    compliant = [c for c in companies.values() if c["compliant"]]
    compliant.sort(key=lambda c: c["ticker"])

    out = {
        "fetched_at": effective_date,
        "source": "PSX KMI All Share Islamic Index recomposition notice",
        "total_rows_seen": len(companies),
        "compliant_count": len(compliant),
        "companies": [
            {"ticker": c["ticker"], "name": c["name"], "sector": None,
             "status": "Compliant"}
            for c in compliant
        ],
    }
    (DATA / "kmi_all_shares.json").write_text(json.dumps(out, indent=2))
    print(f"{len(compliant)} compliant companies (of {len(companies)} rows seen) "
          f"written to data/kmi_all_shares.json")


if __name__ == "__main__":
    main()
