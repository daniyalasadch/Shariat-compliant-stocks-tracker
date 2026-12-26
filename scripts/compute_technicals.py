#!/usr/bin/env python3
"""Compute technical indicators for one or more tickers from cached price
history (data/price_cache/<ticker>.json, the raw EODHD prices/eod rows) and
write the result to data/technicals_cache/<ticker>.json. Does no network
calls itself — the price cache must already exist.

Usage: python3 compute_technicals.py TICKER [TICKER ...]
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def load_prices(ticker):
    path = DATA / "price_cache" / f"{ticker}.json"
    if not path.exists():
        return None
    rows = json.loads(path.read_text())
    if not rows:
        return None
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    for col in ("open", "high", "low", "close", "adjusted_close", "volume"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(series, fast=12, slow=26, signal=9):
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return macd_line, signal_line, macd_line - signal_line


def support_resistance(df, window):
    recent = df.tail(window)
    if recent.empty:
        return None, None
    return float(recent["low"].min()), float(recent["high"].max())


def weekly_support_resistance(df, weeks):
    weekly = df.set_index("date").resample("W").agg(
        {"low": "min", "high": "max"}
    ).tail(weeks)
    if weekly.empty:
        return None, None
    return float(weekly["low"].min()), float(weekly["high"].max())


def volume_trend(df, window=10):
    if len(df) < window * 2:
        return None
    recent = df["volume"].tail(window).mean()
    prior = df["volume"].tail(window * 2).head(window).mean()
    if not prior:
        return None
    return float(recent / prior)


def compute(ticker):
    df = load_prices(ticker)
    if df is None or len(df) < 5:
        return {"ticker": ticker, "error": "no/insufficient price history"}

    close = df["adjusted_close"].fillna(df["close"])
    sma50 = close.rolling(50).mean().iloc[-1] if len(df) >= 50 else None
    sma200 = close.rolling(200).mean().iloc[-1] if len(df) >= 200 else None
    rsi14 = rsi(close).iloc[-1]
    macd_line, signal_line, hist = macd(close)
    support_20d, resistance_20d = support_resistance(df, 20)
    support_60d, resistance_60d = support_resistance(df, 60)
    support_w, resistance_w = weekly_support_resistance(df, 26)
    last_price = float(close.iloc[-1])

    def clean(x):
        if x is None:
            return None
        try:
            if pd.isna(x):
                return None
        except TypeError:
            pass
        return float(x)

    return {
        "ticker": ticker,
        "as_of": df["date"].iloc[-1].strftime("%Y-%m-%d"),
        "last_price": last_price,
        "sma50": clean(sma50),
        "sma200": clean(sma200),
        "rsi14": clean(rsi14),
        "macd": clean(macd_line.iloc[-1]),
        "macd_signal": clean(signal_line.iloc[-1]),
        "macd_hist": clean(hist.iloc[-1]),
        "support_daily_20d": support_20d,
        "resistance_daily_20d": resistance_20d,
        "support_daily_60d": support_60d,
        "resistance_daily_60d": resistance_60d,
        "support_weekly_26w": support_w,
        "resistance_weekly_26w": resistance_w,
        "volume_trend_10d": volume_trend(df),
    }


def main():
    tickers = sys.argv[1:]
    if not tickers:
        sys.exit("usage: compute_technicals.py TICKER [TICKER ...]")
    out_dir = DATA / "technicals_cache"
    out_dir.mkdir(parents=True, exist_ok=True)
    for ticker in tickers:
        result = compute(ticker)
        (out_dir / f"{ticker}.json").write_text(json.dumps(result, indent=2))
        print(ticker, "->", result.get("error", "ok"))


if __name__ == "__main__":
    main()
