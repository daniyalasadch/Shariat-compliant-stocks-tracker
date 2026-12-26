#!/usr/bin/env python3
"""Stage 1: narrow the KMI All Shares universe to ~40-60 liquid candidates.

Reads data/kmi_all_shares.json (the Shariah-compliant universe) and
data/market_snapshot.json (price/volume scraped cheaply for many companies at
once), and writes data/candidates.json. Does no network calls itself.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

MAX_CANDIDATES = 150
MIN_TRADED_VALUE_PKR = 5_000_000  # price * volume floor, drops illiquid names


def load(name):
    path = DATA / name
    if not path.exists():
        sys.exit(f"missing {path} — run the data-fetch step first")
    return json.loads(path.read_text())


def main():
    universe = {row["ticker"]: row for row in load("kmi_all_shares.json")["companies"]}
    snapshot = {row["ticker"]: row for row in load("market_snapshot.json")["rows"]}

    candidates = []
    skipped_no_snapshot = []
    for ticker, info in universe.items():
        if info.get("status") != "Compliant":
            continue
        row = snapshot.get(ticker)
        if row is None:
            skipped_no_snapshot.append(ticker)
            continue
        price = row.get("price")
        volume = row.get("volume")
        if not price or not volume:
            continue
        traded_value = price * volume
        if traded_value < MIN_TRADED_VALUE_PKR:
            continue
        candidates.append({
            "ticker": ticker,
            "name": info.get("name"),
            "sector": info.get("sector"),
            "price": price,
            "volume": volume,
            "traded_value": traded_value,
            "change_pct": row.get("change_pct"),
        })

    candidates.sort(key=lambda c: c["traded_value"], reverse=True)
    candidates = candidates[:MAX_CANDIDATES]

    out = {
        "generated_at": load("kmi_all_shares.json").get("fetched_at"),
        "universe_size": len(universe),
        "snapshot_coverage": len(snapshot),
        "skipped_no_snapshot": skipped_no_snapshot,
        "candidate_count": len(candidates),
        "candidates": candidates,
    }
    (DATA / "candidates.json").write_text(json.dumps(out, indent=2))
    print(f"{len(candidates)} candidates written to data/candidates.json "
          f"({len(skipped_no_snapshot)} tickers had no snapshot row)")


if __name__ == "__main__":
    main()
