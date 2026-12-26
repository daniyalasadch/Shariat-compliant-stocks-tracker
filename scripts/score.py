#!/usr/bin/env python3
"""Combine fundamentals + technicals for Stage 1 candidates into a composite
score, apply the sector cap, and pick the top 5. Writes
data/top5_history/<date>.json and data/latest_top5.json. No network calls.
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

FUNDAMENTAL_WEIGHT = 0.6
TECHNICAL_WEIGHT = 0.4
MAX_PER_SECTOR = 2
TOP_N = 5


def load_json(path):
    return json.loads(path.read_text()) if path.exists() else None


def quarterly_series(statement, field, max_quarters=12):
    """statement: dict keyed by date (desc or asc), each a dict of fields."""
    if not statement:
        return []
    dated = sorted(statement.items(), key=lambda kv: kv[0], reverse=True)
    out = []
    for date, row in dated:
        if len(out) >= max_quarters:
            break
        val = row.get(field)
        if val is None:
            continue
        try:
            out.append((date, float(val)))
        except (TypeError, ValueError):
            continue
    out.reverse()  # oldest -> newest
    return out


def linreg_slope_sign(values):
    n = len(values)
    if n < 3:
        return 0.0
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(values) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values))
    den = sum((x - mean_x) ** 2 for x in xs)
    if den == 0:
        return 0.0
    slope = num / den
    scale = (max(values) - min(values)) or 1
    return max(-1.0, min(1.0, slope / scale * n))


def fundamental_score(fundamentals):
    notes = []
    if not fundamentals:
        return 40.0, ["No fundamentals data available yet — scored neutral-low by default."]

    financials = fundamentals.get("Financials", {})
    income_q = (financials.get("Income_Statement") or {}).get("quarterly", {})
    balance_q = (financials.get("Balance_Sheet") or {}).get("quarterly", {})

    revenue = quarterly_series(income_q, "totalRevenue")
    net_income = quarterly_series(income_q, "netIncome")

    sub_scores = []

    if len(revenue) >= 4:
        oldest, newest = revenue[0][1], revenue[-1][1]
        periods = len(revenue) - 1
        if oldest > 0 and periods > 0:
            cagr = (newest / oldest) ** (4 / periods) - 1
            growth_score = max(0.0, min(100.0, 50 + cagr * 150))
            sub_scores.append(growth_score)
            direction = "growing" if cagr > 0 else "shrinking"
            notes.append(f"Revenue has been {direction} at roughly {cagr:+.0%} a year, "
                          f"based on the last {len(revenue)} quarters.")
    else:
        notes.append("Not enough quarters of revenue history to judge a trend yet.")

    margins = []
    for (d1, rev), (d2, ni) in zip(revenue, net_income):
        if d1 == d2 and rev:
            margins.append(ni / rev)
    if len(margins) >= 3:
        slope = linreg_slope_sign(margins)
        margin_score = 50 + slope * 50
        sub_scores.append(margin_score)
        direction = "improving" if slope > 0.1 else "worsening" if slope < -0.1 else "roughly flat"
        notes.append(f"Net profit margin is {direction}, currently about {margins[-1]:.0%} of revenue.")
    else:
        notes.append("Not enough quarters to judge the margin trend yet.")

    total_assets = quarterly_series(balance_q, "totalAssets")
    total_liab = quarterly_series(balance_q, "totalLiab")
    debt_ratios = []
    for (d1, ta), (d2, tl) in zip(total_assets, total_liab):
        if d1 == d2 and ta:
            debt_ratios.append(tl / ta)
    if len(debt_ratios) >= 3:
        slope = linreg_slope_sign(debt_ratios)
        debt_score = 50 - slope * 50  # rising debt ratio is bad
        sub_scores.append(debt_score)
        direction = "falling" if slope < -0.1 else "rising" if slope > 0.1 else "roughly stable"
        notes.append(f"Debt relative to total assets is {direction}, currently about {debt_ratios[-1]:.0%}.")
    else:
        notes.append("Not enough balance-sheet history to judge the debt trend yet.")

    dividend_yield = (fundamentals.get("Highlights") or {}).get("DividendYield")
    try:
        if dividend_yield and float(dividend_yield) > 0:
            sub_scores.append(min(100.0, 50 + float(dividend_yield) * 500))
            notes.append(f"Pays a dividend, currently yielding about {float(dividend_yield):.1%} (a plus, not required).")
    except (TypeError, ValueError):
        pass

    if net_income and any(v < 0 for _, v in net_income[-4:]):
        notes.append("Red flag: posted a net loss in at least one of the last 4 quarters — fundamental score capped low.")
        return min(35.0, sum(sub_scores) / len(sub_scores) if sub_scores else 35.0), notes

    score = sum(sub_scores) / len(sub_scores) if sub_scores else 40.0
    return round(score, 1), notes


def technical_score(technicals, price):
    notes = []
    if not technicals or technicals.get("error"):
        return 40.0, ["No technical data available yet — scored neutral-low by default."]

    sub_scores = []
    sma50, sma200 = technicals.get("sma50"), technicals.get("sma200")
    if sma50 and sma200 and price:
        if price > sma50 > sma200:
            trend_score = 90
            notes.append(f"Price (PKR {price:.2f}) is above both its 50-day (PKR {sma50:.2f}) "
                          f"and 200-day (PKR {sma200:.2f}) moving averages — an uptrend.")
        elif price > sma50 or price > sma200:
            trend_score = 60
            notes.append(f"Price (PKR {price:.2f}) is above one moving average but not both "
                         f"(50-day PKR {sma50:.2f}, 200-day PKR {sma200:.2f}) — a mixed trend.")
        else:
            trend_score = 25
            notes.append(f"Price (PKR {price:.2f}) is below both its 50-day (PKR {sma50:.2f}) "
                          f"and 200-day (PKR {sma200:.2f}) moving averages — a downtrend.")
        sub_scores.append(trend_score)

    rsi14 = technicals.get("rsi14")
    if rsi14 is not None:
        if 40 <= rsi14 <= 65:
            rsi_score = 85
            notes.append(f"RSI is {rsi14:.0f} — a healthy, neither overbought nor oversold reading.")
        elif rsi14 > 75:
            rsi_score = 30
            notes.append(f"RSI is {rsi14:.0f} — overbought, a pullback risk.")
        elif rsi14 < 20:
            rsi_score = 30
            notes.append(f"RSI is {rsi14:.0f} — deeply oversold, a possible distress signal.")
        else:
            rsi_score = 60
            notes.append(f"RSI is {rsi14:.0f} — within a normal range.")
        sub_scores.append(rsi_score)

    support = technicals.get("support_daily_60d")
    resistance = technicals.get("resistance_daily_60d")
    if support and resistance and price and resistance > support:
        room_to_resistance = (resistance - price) / (resistance - support)
        sr_score = max(0.0, min(100.0, room_to_resistance * 100))
        sub_scores.append(sr_score)
        notes.append(f"Recent 60-day range: support near PKR {support:.2f}, resistance near "
                      f"PKR {resistance:.2f} — about {room_to_resistance:.0%} of that range left "
                      f"before hitting resistance.")

    vol_trend = technicals.get("volume_trend_10d")
    if vol_trend is not None:
        vol_score = max(0.0, min(100.0, 50 + (vol_trend - 1) * 50))
        sub_scores.append(vol_score)
        direction = "rising" if vol_trend > 1.1 else "falling" if vol_trend < 0.9 else "steady"
        notes.append(f"10-day trading volume is {direction} (x{vol_trend:.2f} vs the prior 10 days).")

    score = sum(sub_scores) / len(sub_scores) if sub_scores else 40.0
    return round(score, 1), notes


def entry_reference(technicals, price):
    """A plain support/resistance reference range for this pick — informational
    only, not a buy/sell instruction. Never used to place a trade."""
    if not technicals or technicals.get("error") or not price:
        return None
    support = technicals.get("support_daily_60d")
    resistance = technicals.get("resistance_daily_60d")
    if not support or not resistance:
        return None
    return {
        "current_price": round(price, 2),
        "near_term_support": round(support, 2),
        "near_term_resistance": round(resistance, 2),
        "note": (f"Recent 60-day trading range: support ~PKR {support:.2f}, "
                 f"resistance ~PKR {resistance:.2f}. Price near support has historically "
                 f"offered a better entry point and more room to the upside than price near "
                 f"resistance — this is a reference range from past prices, not a target or "
                 f"a recommendation to buy or sell."),
    }


def sector_pe_medians(candidates, market_snapshot_by_ticker, sector_by_ticker):
    """Median trailing P/E per sector, from the free scstrade snapshot already
    fetched for Stage 1 -- no new network calls. Used as the peer-relative
    valuation anchor (own-history P/E would need years of data we don't have)."""
    by_sector = {}
    for cand in candidates:
        ticker = cand["ticker"]
        sector = sector_by_ticker.get(ticker) or cand.get("sector")
        row = market_snapshot_by_ticker.get(ticker)
        pe = row.get("pe_ratio") if row else None
        if sector and pe:
            by_sector.setdefault(sector, []).append(pe)
    medians = {}
    for sector, pes in by_sector.items():
        pes_sorted = sorted(pes)
        n = len(pes_sorted)
        medians[sector] = pes_sorted[n // 2] if n % 2 else (pes_sorted[n // 2 - 1] + pes_sorted[n // 2]) / 2
    return medians


def valuation_note(pe, sector, sector_medians):
    if not pe or not sector or sector not in sector_medians or not sector_medians[sector]:
        return None, None
    median = sector_medians[sector]
    ratio = pe / median
    if ratio < 0.8:
        read = "cheap"
        text = (f"Trading at a P/E of {pe:.1f}, versus a {median:.1f} median among its screened "
                f"sector peers -- about {(1 - ratio):.0%} below the sector median, on the cheaper side "
                f"relative to peers right now.")
    elif ratio > 1.25:
        read = "expensive"
        text = (f"Trading at a P/E of {pe:.1f}, versus a {median:.1f} median among its screened "
                f"sector peers -- about {(ratio - 1):.0%} above the sector median, on the more "
                f"expensive side relative to peers right now.")
    else:
        read = "in_line"
        text = (f"Trading at a P/E of {pe:.1f}, close to the {median:.1f} median among its screened "
                f"sector peers -- not obviously cheap or expensive relative to peers.")
    return read, text


def style_tags(fundamental_score, technical_score, dividend_yield, valuation_read):
    tags = []
    if dividend_yield and dividend_yield >= 5:
        tags.append("Dividend")
    if valuation_read == "cheap" and fundamental_score >= 50:
        tags.append("Value")
    if technical_score >= 70:
        tags.append("Momentum")
    if fundamental_score >= 70 and "Value" not in tags:
        tags.append("Growth")
    if not tags:
        tags.append("Balanced")
    return tags


POLICY_DIRECTION_BUCKET = {
    "positive": "positive", "positive_if_implemented": "positive",
    "negative": "negative", "negative_pressure_pending": "negative",
    "mixed": "mixed", "mixed_improving": "mixed",
}


def load_sector_policy_notes():
    path = DATA / "sector_policy_notes.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    ticker_to_policy = {}
    for key, entry in data.get("sectors", {}).items():
        for ticker in entry.get("tickers", []):
            ticker_to_policy[ticker] = {"key": key, "direction": entry.get("direction"), "note": entry.get("note")}
    return ticker_to_policy


def signal_for_candidate(ticker, composite_score, screened, valuation_read, ticker_to_policy):
    """A plain-English Favorable/Mixed/Unfavorable/Pending synthesis -- NOT
    financial advice or an instruction to buy/sell, just this tool's own
    research (deep-screen score + sector policy direction + valuation vs.
    peers) condensed into one line. A candidate not yet fundamentally
    deep-screened gets "Pending", never a fabricated call from a placeholder
    score. Per-company news sentiment isn't folded in -- that's only fetched
    for the current top 5 (see data/daily/), not all 150 candidates; macro
    context is market-wide, not stock-specific, so it's shown separately
    rather than swinging an individual call."""
    if not screened:
        return "Pending", "Not yet fundamentally deep-screened -- no signal until 12 quarters of fundamentals and technicals are fetched."

    if composite_score >= 65:
        call = "Favorable"
    elif composite_score >= 45:
        call = "Mixed"
    else:
        call = "Unfavorable"

    reasons = [f"composite score of {composite_score:.1f} from fundamentals+technicals"]

    policy = ticker_to_policy.get(ticker)
    if policy:
        bucket = POLICY_DIRECTION_BUCKET.get(policy["direction"])
        if bucket == "negative":
            reasons.append("sector facing negative policy/regulatory pressure")
            if call == "Favorable":
                call = "Mixed"
            elif call == "Mixed":
                call = "Unfavorable"
        elif bucket == "positive":
            reasons.append("sector has a pending policy tailwind")
            if call == "Unfavorable":
                call = "Mixed"
            elif call == "Mixed":
                call = "Favorable"
        elif bucket == "mixed":
            reasons.append("sector policy backdrop is mixed")

    if valuation_read == "expensive":
        reasons.append("trading expensive vs. sector peers")
    elif valuation_read == "cheap":
        reasons.append("trading cheap vs. sector peers")

    return call, "; ".join(reasons).capitalize() + "."


def load_group_affiliations():
    path = DATA / "group_affiliations.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    ticker_to_group = {}
    for group_id, group in data.get("groups", {}).items():
        for ticker in group.get("members", []):
            ticker_to_group.setdefault(ticker, []).append({
                "group_id": group_id, "group_name": group["name"],
            })
    return ticker_to_group


def score_all_candidates(candidates, market_by_ticker, ticker_to_groups, ticker_to_policy=None):
    """Score every Stage 1 candidate (not just the top 5). Returns a list
    sorted by composite_score desc, each entry carrying `screened` (True if
    fundamentals were available) so a caller can tell a real score from the
    neutral placeholder used for a candidate still in Phase A (price/chart
    only, fundamentals not fetched yet)."""
    ticker_to_policy = ticker_to_policy or {}
    # Pass 1: fundamentals/technicals/sector per candidate (needed before we
    # can compute sector P/E medians across the whole candidate set).
    prepared = []
    sector_by_ticker = {}
    for cand in candidates["candidates"]:
        ticker = cand["ticker"]
        fundamentals = load_json(DATA / "fundamentals_cache" / f"{ticker}.json")
        technicals = load_json(DATA / "technicals_cache" / f"{ticker}.json")
        sector = cand.get("sector")
        if fundamentals:
            sector = (fundamentals.get("General") or {}).get("Sector") or sector
        sector_by_ticker[ticker] = sector
        prepared.append((cand, fundamentals, technicals, sector))

    sector_medians = sector_pe_medians(candidates["candidates"], market_by_ticker, sector_by_ticker)

    scored = []
    for cand, fundamentals, technicals, sector in prepared:
        ticker = cand["ticker"]
        f_score, f_notes = fundamental_score(fundamentals)
        t_score, t_notes = technical_score(technicals, cand.get("price"))
        composite = round(FUNDAMENTAL_WEIGHT * f_score + TECHNICAL_WEIGHT * t_score, 1)
        entry = entry_reference(technicals, cand.get("price"))

        snapshot_row = market_by_ticker.get(ticker, {})
        pe = snapshot_row.get("pe_ratio")
        price_to_book = snapshot_row.get("price_to_book")
        dividend_yield = snapshot_row.get("dividend_yield_snapshot")
        val_read, val_note = valuation_note(pe, sector, sector_medians)
        tags = style_tags(f_score, t_score, dividend_yield, val_read)
        groups = ticker_to_groups.get(ticker, [])

        # Prefer the actual latest trading day's close/volume from the daily
        # OHLCV cache (same source the chart uses) over the cheap snapshot's
        # price/52-week-average-volume, when a candidate has one.
        price_history = load_json(DATA / "price_cache" / f"{ticker}.json")
        last_close, last_volume, last_trade_date = None, None, None
        if isinstance(price_history, list) and price_history:
            last_row = price_history[-1]
            last_close = last_row.get("close")
            last_volume = last_row.get("volume")
            last_trade_date = last_row.get("date")
        if last_close is None:
            last_close = cand.get("price")
        if last_volume is None:
            last_volume = cand.get("volume")  # 52-week average, best we have

        signal_call, signal_reason = signal_for_candidate(
            ticker, composite, fundamentals is not None, val_read, ticker_to_policy)

        scored.append({
            **cand,
            "sector": sector,
            "fundamental_score": f_score,
            "technical_score": t_score,
            "composite_score": composite,
            "fundamental_notes": f_notes,
            "technical_notes": t_notes,
            "entry_reference": entry,
            "pe_ratio": pe,
            "price_to_book": price_to_book,
            "valuation_read": val_read,
            "valuation_note": val_note,
            "style_tags": tags,
            "groups": groups,
            "last_close": last_close,
            "last_volume": last_volume,
            "last_volume_is_daily": last_trade_date is not None,
            "last_trade_date": last_trade_date,
            "has_fundamentals": fundamentals is not None,
            "has_technicals": technicals is not None and not technicals.get("error"),
            "screened": fundamentals is not None,
            "signal": signal_call,
            "signal_reason": signal_reason,
        })

    scored.sort(key=lambda s: s["composite_score"], reverse=True)
    return scored


def main():
    candidates_path = DATA / "candidates.json"
    candidates = load_json(candidates_path)
    if not candidates:
        sys.exit("missing data/candidates.json — run stage1_filter.py first")

    market_snapshot = load_json(DATA / "market_snapshot.json") or {"rows": []}
    market_by_ticker = {r["ticker"]: r for r in market_snapshot["rows"]}
    ticker_to_groups = load_group_affiliations()
    ticker_to_policy = load_sector_policy_notes()

    scored = score_all_candidates(candidates, market_by_ticker, ticker_to_groups, ticker_to_policy)

    picked, sector_counts = [], {}
    for s in scored:
        sector = s.get("sector") or "Unknown"
        if sector_counts.get(sector, 0) >= MAX_PER_SECTOR:
            continue
        picked.append(s)
        sector_counts[sector] = sector_counts.get(sector, 0) + 1
        if len(picked) == TOP_N:
            break

    # Concentration check: do 2+ of the picked top-5 share a known group?
    group_counts = {}
    for s in picked:
        for g in s.get("groups", []):
            group_counts.setdefault(g["group_id"], {"name": g["group_name"], "tickers": []})
            group_counts[g["group_id"]]["tickers"].append(s["ticker"])
    concentration_warnings = [
        f"{v['name']}: {', '.join(v['tickers'])} are both in the top 5 and share this group -- "
        f"a problem at the parent or a sister company could affect both."
        for v in group_counts.values() if len(v["tickers"]) >= 2
    ]

    today = dt.date.today().isoformat()
    result = {
        "generated_at": today,
        "methodology": "composite = 0.6*fundamental + 0.4*technical, max "
                        f"{MAX_PER_SECTOR} per sector, see docs/METHODOLOGY.md",
        "candidates_considered": len(scored),
        "top5": picked,
        "runner_up": scored[len(picked):len(picked) + 5],
        "concentration_warnings": concentration_warnings,
    }

    (DATA / "top5_history" / f"{today}.json").write_text(json.dumps(result, indent=2))
    (DATA / "latest_top5.json").write_text(json.dumps(result, indent=2))
    print(f"Top {len(picked)} written for {today}:")
    for s in picked:
        print(f"  {s['ticker']:8s} composite={s['composite_score']:5.1f} "
              f"(fund={s['fundamental_score']:5.1f}, tech={s['technical_score']:5.1f}) "
              f"tags={s['style_tags']}")
    if concentration_warnings:
        print("Concentration warnings:")
        for w in concentration_warnings:
            print("  -", w)


if __name__ == "__main__":
    main()
