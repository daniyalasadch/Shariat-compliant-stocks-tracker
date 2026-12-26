#!/usr/bin/env python3
"""Score every Stage 1 candidate (not just the top 5) and write
data/kmi_full_ranking_dataset.json, which both dashboards render as the "all
candidates, ranked" table. No network calls.
"""
import json
from pathlib import Path

from score import (
    load_group_affiliations,
    load_json,
    load_sector_policy_notes,
    score_all_candidates,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main():
    candidates = load_json(DATA / "candidates.json")
    if not candidates:
        raise SystemExit("missing data/candidates.json — run stage1_filter.py first")

    market_snapshot = load_json(DATA / "market_snapshot.json") or {"rows": []}
    market_by_ticker = {r["ticker"]: r for r in market_snapshot["rows"]}
    ticker_to_groups = load_group_affiliations()
    ticker_to_policy = load_sector_policy_notes()

    rows = score_all_candidates(candidates, market_by_ticker, ticker_to_groups, ticker_to_policy)
    screened_count = sum(1 for r in rows if r["screened"])

    out = {
        "rows": rows,
        "meta": [
            {
                "label": "note",
                "value": (
                    f"All {len(rows)} Stage-1 candidates; {screened_count} have been "
                    f"fundamentally deep-screened so far (screened=true), "
                    f"{len(rows) - screened_count} are pending (screened=false, shown "
                    "with default neutral-low scores -- they still have a chart if "
                    "price history has been fetched)."
                ),
            }
        ],
    }
    (DATA / "kmi_full_ranking_dataset.json").write_text(json.dumps(out, indent=2))
    print(f"Wrote {len(rows)} rows ({screened_count} screened) to "
          f"data/kmi_full_ranking_dataset.json")


if __name__ == "__main__":
    main()
