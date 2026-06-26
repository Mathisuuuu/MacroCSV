"""
postprocess.py — Colonnes dérivées pour tous les CSV output/.

Par pays :
  yield_curve    = rate_10y - rate_2y
  risk_free_rate = rate_3m  (alias)

Par paire (PAIR.csv créé dans output/) :
  spread_policy  = policy_rate(base) - policy_rate(quote)
  spread_2y      = rate_2y(base) - rate_2y(quote)
  spread_10y     = rate_10y(base) - rate_10y(quote)

Usage :
  python postprocess.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import pandas as pd

HERE       = Path(__file__).parent
OUTPUT_DIR = HERE / "output"

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)

PAIRS = [
    ("EUR", "USD"),
    ("USD", "JPY"),
    ("GBP", "USD"),
    ("USD", "CHF"),
    ("AUD", "USD"),
    ("USD", "CAD"),
    ("EUR", "JPY"),
    ("GBP", "JPY"),
    ("EUR", "GBP"),
    ("AUD", "JPY"),
    ("EUR", "CHF"),
    ("CAD", "JPY"),
]


def _load(country: str) -> pd.DataFrame | None:
    p = OUTPUT_DIR / f"{country}.csv"
    if not p.exists():
        return None
    return pd.read_csv(p, index_col="date", parse_dates=True)


def add_country_derived() -> None:
    for csv_path in sorted(OUTPUT_DIR.glob("[A-Z][A-Z][A-Z].csv")):
        df = pd.read_csv(csv_path, index_col="date", parse_dates=True)
        changed = False

        if "rate_10y" in df.columns and "rate_2y" in df.columns:
            df["yield_curve"] = (df["rate_10y"] - df["rate_2y"]).round(4)
            changed = True

        if "rate_3m" in df.columns:
            df["risk_free_rate"] = df["rate_3m"]
            changed = True

        if changed:
            df.to_csv(csv_path)
            log.info("%-12s  %d col", csv_path.name, df.shape[1])


def build_pair_csv(base: str, quote: str) -> None:
    df_b = _load(base)
    df_q = _load(quote)
    if df_b is None or df_q is None:
        log.warning("%-6s%-6s — CSV manquant, ignoré", base, quote)
        return

    pair_name = f"{base}{quote}"
    rows: dict[str, pd.Series] = {}

    for col, label in [
        ("policy_rate", "spread_policy"),
        ("rate_2y",     "spread_2y"),
        ("rate_10y",    "spread_10y"),
        ("inflation",   "spread_inflation"),
        ("gdp_yoy",     "spread_gdp_yoy"),
    ]:
        if col in df_b.columns and col in df_q.columns:
            rows[label] = (df_b[col] - df_q[col]).round(4)

    if not rows:
        return

    df = pd.DataFrame(rows)
    df.index.name = "date"
    df = df.sort_index()

    out = OUTPUT_DIR / f"{pair_name}.csv"
    df.to_csv(out)
    log.info("%-12s  %d col", f"{pair_name}.csv", df.shape[1])


def main() -> None:
    add_country_derived()
    for base, quote in PAIRS:
        build_pair_csv(base, quote)


if __name__ == "__main__":
    main()
