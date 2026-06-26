"""
global_fetcher.py — Scrape les indicateurs cross-asset (matières premières, etc.)
et écrit output/GLOBAL.csv.

Ces séries n'appartiennent pas à une devise spécifique.

Usage :
    python global_fetcher.py
    python global_fetcher.py --resume
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import pandas as pd

HERE       = Path(__file__).parent
OUTPUT_DIR = HERE / "output"
CACHE_DIR  = HERE / ".cache"
LOG_FILE   = HERE / "scraper.log"

OUTPUT_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

BASE = "https://tradingeconomics.com"

# (indicator_key, url)
GLOBAL_SERIES: list[tuple[str, str]] = [
    # Pétrole
    ("crude_oil_wti",   f"{BASE}/commodity/crude-oil"),
    ("crude_oil_brent", f"{BASE}/commodity/brent-crude-oil"),
    # Métaux industriels
    ("copper",          f"{BASE}/commodity/copper"),
    ("iron_ore",        f"{BASE}/commodity/iron-ore"),
    # Gaz naturel
    ("natural_gas",     f"{BASE}/commodity/natural-gas"),
    # Or (déjà dans USD.csv mais utile en global)
    ("gold",            f"{BASE}/commodity/gold"),
    # VIX (aussi dans USD.csv)
    ("vix",             f"{BASE}/united-states/vix"),
]


def make_driver():
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService
    from webdriver_manager.chrome import ChromeDriverManager

    opts = webdriver.ChromeOptions()
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument("--window-size=1280,900")
    opts.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(
        service=ChromeService(ChromeDriverManager().install()),
        options=opts,
    )
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    log.info("Driver Chrome initialisé.")
    return driver


def _cache_path(indicator: str) -> Path:
    return CACHE_DIR / f"GLOBAL__{indicator}.csv"


def _load_cache(indicator: str) -> pd.Series | None:
    p = _cache_path(indicator)
    if not p.exists():
        return None
    try:
        df = pd.read_csv(p, index_col=0, parse_dates=True)
        s = df.iloc[:, 0].rename(indicator)
        log.info("CACHE  GLOBAL %-20s  %d pts", indicator, len(s))
        return s
    except Exception:
        p.unlink(missing_ok=True)
        return None


def scrape_series(indicator: str, url: str, driver, wait: float) -> pd.Series | None:
    import tedata as ted

    log.info("FETCH  GLOBAL %-20s  %s", indicator, url)
    try:
        scraped = ted.scrape_chart(url=url, browser="chrome",
                                   use_existing_driver=True, driver=driver)
        s = scraped.series
        if s is None or s.empty:
            raise ValueError("série vide")

        s = s.copy()
        s.index = pd.to_datetime(s.index).normalize()
        s = s.sort_index()
        s = s[~s.index.duplicated(keep="last")]
        full_idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
        s = s.reindex(full_idx).ffill()
        s.name = indicator

        s.to_frame(name="value").to_csv(_cache_path(indicator))
        log.info("  OK   %d pts", len(s))
        time.sleep(wait)
        return s
    except Exception as exc:
        log.warning("  ERR  GLOBAL %-20s : %s", indicator, exc)
        time.sleep(wait)
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume",  action="store_true")
    parser.add_argument("--wait",    type=float, default=4.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        for ind, url in GLOBAL_SERIES:
            print(f"  {'GLOBAL':6s} {ind:25s}  {url}")
        return

    if not args.resume:
        for ind, _ in GLOBAL_SERIES:
            _cache_path(ind).unlink(missing_ok=True)

    driver = None
    collected: dict[str, pd.Series] = {}

    try:
        driver = make_driver()
        for indicator, url in GLOBAL_SERIES:
            cached = _load_cache(indicator) if args.resume else None
            if cached is not None:
                collected[indicator] = cached
                continue
            s = scrape_series(indicator, url, driver, args.wait)
            if s is not None:
                collected[indicator] = s

    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    if not collected:
        log.error("Aucune donnée récupérée.")
        sys.exit(1)

    df = pd.concat(collected.values(), axis=1)
    df.index = pd.to_datetime(df.index).normalize()
    df.index.name = "date"
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    full_idx = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full_idx).ffill()
    df.index.name = "date"

    out = OUTPUT_DIR / "GLOBAL.csv"
    df.to_csv(out)
    log.info("GLOBAL.csv écrit → %s  (%d col × %d lignes)", out, df.shape[1], df.shape[0])
    print(f"\nColonnes GLOBAL: {list(df.columns)}")


if __name__ == "__main__":
    main()
