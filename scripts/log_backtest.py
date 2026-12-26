#!/usr/bin/env python3
"""Append this week's top-5 picks (with price-at-pick) to the backtest log.
Run once per weekly screen, after scripts/score.py. Pure record-keeping --
no scoring logic, no network calls. In a few months, data/backtest_log/*.json
lets us compute realized returns vs. just holding the index, to check whether
this methodology actually works.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main():
    top5_doc = json.loads((DATA / "latest_top5.json").read_text())
    date = top5_doc["generated_at"]

    entry = {
        "date": date,
        "picks": [
            {
                "ticker": s["ticker"],
                "price_at_pick": s["price"],
                "composite_score": s["composite_score"],
            }
            for s in top5_doc["top5"]
        ],
    }

    log_dir = DATA / "backtest_log"
    log_dir.mkdir(parents=True, exist_ok=True)
    out_path = log_dir / f"{date}.json"
    if out_path.exists():
        print(f"{out_path} already exists, not overwriting (one entry per day)")
        return
    out_path.write_text(json.dumps(entry, indent=2))
    print(f"Logged {len(entry['picks'])} picks for {date} to {out_path}")


if __name__ == "__main__":
    main()
