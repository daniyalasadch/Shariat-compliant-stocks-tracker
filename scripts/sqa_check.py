#!/usr/bin/env python3
"""Deterministic daily SQA pass over this repo: data integrity, script
syntax, embedded-JSON validity, staleness, and secret leaks. No network
calls, no fixes -- detection only. Prints one line per finding; exits
non-zero if any finding is severity 'bug' (vs. 'warn').

Run with: python3 scripts/sqa_check.py
"""
import json
import re
import subprocess
import sys
import datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"
SCRIPTS = ROOT / "scripts"

findings = []  # list of (severity, check, message)


def bug(check, message):
    findings.append(("bug", check, message))


def warn(check, message):
    findings.append(("warn", check, message))


def load_json(path):
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        bug("json_validity", f"{path.relative_to(ROOT)}: invalid JSON ({e})")
        return None
    except FileNotFoundError:
        return None


def check_json_validity():
    for pattern in ["*.json", "*/*.json"]:
        for path in DATA.glob(pattern):
            load_json(path)


def check_script_syntax():
    for path in SCRIPTS.glob("*.py"):
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(path)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            bug("script_syntax", f"{path.relative_to(ROOT)}: {result.stderr.strip()[:300]}")


def check_data_consistency():
    candidates = load_json(DATA / "candidates.json")
    full_ranking = load_json(DATA / "kmi_full_ranking_dataset.json")
    latest_top5 = load_json(DATA / "latest_top5.json")
    if candidates is None or full_ranking is None:
        return

    cand_tickers = {c["ticker"] for c in candidates.get("candidates", [])}
    rows = full_ranking.get("rows", [])
    row_tickers = {r["ticker"] for r in rows}

    if cand_tickers != row_tickers:
        missing = cand_tickers - row_tickers
        extra = row_tickers - cand_tickers
        if missing:
            bug("data_consistency", f"kmi_full_ranking_dataset.json missing candidates: {sorted(missing)}")
        if extra:
            bug("data_consistency", f"kmi_full_ranking_dataset.json has tickers not in candidates.json: {sorted(extra)}")

    screened_claimed = {r["ticker"] for r in rows if r.get("screened")}
    for ticker in screened_claimed:
        if not (DATA / "fundamentals_cache" / f"{ticker}.json").exists():
            bug("data_consistency", f"{ticker} marked screened=true but no fundamentals_cache file exists")

    if latest_top5:
        top5_tickers = {s["ticker"] for s in latest_top5.get("top5", [])}
        missing_from_ranking = top5_tickers - row_tickers
        if missing_from_ranking:
            bug("data_consistency", f"latest_top5.json tickers missing from full ranking: {sorted(missing_from_ranking)}")


def check_chart_export_consistency():
    for version, prices_dir, technicals_dir in [
        ("v1", DOCS / "prices", DOCS / "technicals"),
        ("v2", DOCS / "v2" / "prices", DOCS / "v2" / "technicals"),
    ]:
        if not prices_dir.exists():
            continue
        price_tickers = {p.stem for p in prices_dir.glob("*.json")}
        tech_tickers = {p.stem for p in technicals_dir.glob("*.json")} if technicals_dir.exists() else set()
        only_price = price_tickers - tech_tickers
        only_tech = tech_tickers - price_tickers
        if only_price:
            bug("chart_export", f"{version}: tickers with exported prices but no technicals: {sorted(only_price)}")
        if only_tech:
            bug("chart_export", f"{version}: tickers with exported technicals but no prices: {sorted(only_tech)}")
        for ticker in price_tickers:
            cache_src = DATA / "price_cache" / f"{ticker}.json"
            exported = prices_dir / f"{ticker}.json"
            if cache_src.exists() and cache_src.read_text() != exported.read_text():
                warn("chart_export", f"{version}: {ticker} exported price data differs from price_cache (stale export?)")


def check_embedded_json_in_html():
    for label, path, varname in [
        ("v1", DOCS / "index.html", "FULL_RANKING"),
        ("v2", DOCS / "v2" / "index.html", "FULL_RANKING"),
    ]:
        if not path.exists():
            bug("html_build", f"{label}: {path.relative_to(ROOT)} does not exist")
            continue
        html = path.read_text()
        m = re.search(rf"const {varname} = (\[.*?\]);\s*\n", html, re.S)
        if not m:
            bug("html_build", f"{label}: could not find `const {varname} = [...]` in {path.name}")
            continue
        try:
            rows = json.loads(m.group(1))
            if not rows:
                bug("html_build", f"{label}: {varname} parsed but is empty")
        except json.JSONDecodeError as e:
            bug("html_build", f"{label}: {varname} embedded JSON is invalid ({e})")


def check_staleness():
    latest_top5 = load_json(DATA / "latest_top5.json")
    if not latest_top5:
        bug("staleness", "data/latest_top5.json missing or unreadable")
        return
    generated_at = latest_top5.get("generated_at")
    if not generated_at:
        warn("staleness", "latest_top5.json has no generated_at field")
        return
    try:
        age_days = (dt.date.today() - dt.date.fromisoformat(generated_at)).days
    except ValueError:
        warn("staleness", f"latest_top5.json generated_at is not a valid ISO date: {generated_at}")
        return
    if age_days > 10:
        bug("staleness", f"latest_top5.json is {age_days} days old (generated_at={generated_at}) -- weekly run may have failed")
    elif age_days > 8:
        warn("staleness", f"latest_top5.json is {age_days} days old -- due for a refresh soon")


SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"(?i)api[_-]?key['\"]?\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{20,}"),
]


def check_no_secrets():
    for path in list(DOCS.rglob("*.html")) + list(SCRIPTS.glob("*.py")) + [ROOT / "CLAUDE.md", ROOT / "README.md"]:
        if not path.exists() or not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                bug("secret_leak", f"{path.relative_to(ROOT)}: text matching a credential pattern ({pattern.pattern[:30]}...)")


def main():
    check_json_validity()
    check_script_syntax()
    check_data_consistency()
    check_chart_export_consistency()
    check_embedded_json_in_html()
    check_staleness()
    check_no_secrets()

    bugs = [f for f in findings if f[0] == "bug"]
    warns = [f for f in findings if f[0] == "warn"]

    print(f"SQA run {dt.date.today().isoformat()}: {len(bugs)} bug(s), {len(warns)} warning(s)")
    for sev, check, msg in findings:
        print(f"  [{sev.upper():4s}] {check}: {msg}")
    if not findings:
        print("  No issues found.")

    sys.exit(1 if bugs else 0)


if __name__ == "__main__":
    main()
