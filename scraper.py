"""
scraper.py — Scrape toutes les séries du catalogue et écrit 1 CSV par pays.

Sortie : output/{COUNTRY}.csv
    - index  : date (YYYY-MM-DD)
    - colonnes : policy_rate, rate_3m, rate_2y, rate_10y, inflation, ...

Usage :
    python scraper.py                     # tout scraper
    python scraper.py --country USD EUR   # pays sélectionnés
    python scraper.py --resume            # skip indicateurs déjà en cache
    python scraper.py --dry-run           # liste sans scraper
    python scraper.py --wait 6            # délai entre requêtes (défaut 5s)
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path
from collections import defaultdict

import pandas as pd

from catalogue import CATALOGUE, COUNTRIES

# ── Chemins ───────────────────────────────────────────────────────────────────
HERE       = Path(__file__).parent
OUTPUT_DIR = HERE / "output"
CACHE_DIR  = HERE / ".cache"
LOG_FILE   = HERE / "scraper.log"

OUTPUT_DIR.mkdir(exist_ok=True)
CACHE_DIR.mkdir(exist_ok=True)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ── Driver Chrome partagé ─────────────────────────────────────────────────────

def make_driver():
    """Crée un driver Chrome visible (non-headless) — TE bloque headless."""
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService
    from webdriver_manager.chrome import ChromeDriverManager

    options = webdriver.ChromeOptions()
    # PAS de --headless : Trading Economics détecte et bloque les navigateurs headless
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--window-size=1280,900")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )

    driver = webdriver.Chrome(
        service=ChromeService(ChromeDriverManager().install()),
        options=options,
    )
    driver.execute_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    log.info("Driver Chrome initialisé.")
    return driver


# ── Cache ─────────────────────────────────────────────────────────────────────

def _cache_path(country: str, indicator: str) -> Path:
    return CACHE_DIR / f"{country}__{indicator}.csv"


def _load_cache(country: str, indicator: str) -> pd.Series | None:
    p = _cache_path(country, indicator)
    if not p.exists():
        return None
    try:
        df = pd.read_csv(p, index_col=0, parse_dates=True)
        s = df.iloc[:, 0].rename(indicator)
        log.info("CACHE  [%s] %-20s  %d pts", country, indicator, len(s))
        return s
    except Exception:
        p.unlink(missing_ok=True)
        return None


# ── Scraping d'une série ──────────────────────────────────────────────────────

def scrape_series(
    country: str, indicator: str, url: str,
    driver, wait: float
) -> pd.Series | None:
    """
    Scrape une série via tedata en réutilisant le driver existant.
    Retourne pd.Series indexée par date, ou None.
    """
    import tedata as ted

    log.info("FETCH  [%s] %-20s  %s", country, indicator, url)
    try:
        scraped = ted.scrape_chart(
            url=url,
            browser="chrome",
            use_existing_driver=True,
            driver=driver,
        )
        s = scraped.series
        if s is None or s.empty:
            raise ValueError("série vide")

        s = s.copy()
        s.index = pd.to_datetime(s.index).normalize()
        s = s.sort_index()
        s = s[~s.index.duplicated(keep="last")]
        # Réindexe quotidien + ffill dès la récupération
        full_idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
        s = s.reindex(full_idx).ffill()
        s.name = indicator

        # Mise en cache
        s.to_frame(name="value").to_csv(_cache_path(country, indicator))
        log.info("  OK   %d pts", len(s))
        time.sleep(wait)
        return s

    except Exception as exc:
        log.warning("  ERR  [%s] %-20s : %s", country, indicator, exc)
        time.sleep(wait)
        return None


# ── Construction du CSV par pays ──────────────────────────────────────────────

def build_country_csv(country: str, series_dict: dict[str, pd.Series]) -> pd.DataFrame:
    if not series_dict:
        return pd.DataFrame()

    df = pd.concat(series_dict.values(), axis=1)
    df.index = pd.to_datetime(df.index).normalize()
    df.index.name = "date"
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]

    # Réindexe sur calendrier quotidien complet puis forward-fill
    full_idx = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full_idx)
    df = df.ffill()
    df.index.name = "date"

    ordered_cols = [
        s["indicator"] for s in CATALOGUE
        if s["country"] == country and s["indicator"] in df.columns
    ]
    extra = [c for c in df.columns if c not in ordered_cols]
    df = df[ordered_cols + extra]
    return df


def _print_summary(country: str, df: pd.DataFrame) -> None:
    print(f"\n── {country} ──────────────────────────────────────────")
    print(f"   Période : {df.index.min().date()} → {df.index.max().date()}")
    print(f"   Lignes  : {len(df)}   Colonnes : {len(df.columns)}")
    coverage = (df.notna().sum() / len(df) * 100).round(1)
    for col, pct in coverage.items():
        bar = "█" * int(pct / 5)
        print(f"   {col:20s}  {pct:5.1f}%  {bar}")
    print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape Trading Economics → CSV par pays")
    parser.add_argument("--country", nargs="+", metavar="CC",
                        help="Pays à scraper (ex: USD EUR JPY). Défaut: tous")
    parser.add_argument("--resume",   action="store_true",
                        help="Utilise le cache .cache/ pour les séries déjà scrappées")
    parser.add_argument("--dry-run",  action="store_true",
                        help="Affiche le plan sans scraper")
    parser.add_argument("--wait",     type=float, default=4.0,
                        help="Délai en secondes entre deux scrapes (défaut: 4)")
    parser.add_argument("--no-cache", action="store_true",
                        help="Vide le cache avant de démarrer")
    args = parser.parse_args()

    target_countries = [c.upper() for c in args.country] if args.country else COUNTRIES
    todo = [s for s in CATALOGUE if s["country"] in target_countries]

    if not todo:
        log.error("Aucune série pour les pays : %s", target_countries)
        sys.exit(1)

    log.info("Plan : %d séries pour %s", len(todo), target_countries)

    if args.dry_run:
        for s in todo:
            print(f"  [{s['country']:3s}] {s['indicator']:25s}  {s['url']}")
        return

    if args.no_cache:
        for f in CACHE_DIR.glob("*.csv"):
            f.unlink()
        log.info("Cache vidé.")

    if not args.resume:
        for s in todo:
            _cache_path(s["country"], s["indicator"]).unlink(missing_ok=True)

    # ── Un seul driver pour toute la session ──────────────────────────────────
    driver = None
    by_country: dict[str, list[dict]] = defaultdict(list)
    for s in todo:
        by_country[s["country"]].append(s)

    total_ok = total_err = 0

    try:
        driver = make_driver()

        for country, series_list in by_country.items():
            log.info("═══ %s (%d séries) ═══", country, len(series_list))
            collected: dict[str, pd.Series] = {}

            for s in series_list:
                # Essai depuis le cache d'abord
                cached = _load_cache(s["country"], s["indicator"])
                if cached is not None:
                    collected[s["indicator"]] = cached
                    total_ok += 1
                    continue

                result = scrape_series(
                    s["country"], s["indicator"], s["url"],
                    driver, args.wait
                )
                if result is not None:
                    collected[s["indicator"]] = result
                    total_ok += 1
                else:
                    total_err += 1

            # CSV pays
            df = build_country_csv(country, collected)
            if df.empty:
                log.warning("[%s] Aucune donnée — CSV non écrit.", country)
                continue

            out = OUTPUT_DIR / f"{country}.csv"
            df.to_csv(out)
            log.info("[%s] CSV écrit → %s  (%d col × %d lignes)",
                     country, out.name, df.shape[1], df.shape[0])
            _print_summary(country, df)

    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    log.info("══ Terminé — OK: %d  ERR: %d ══", total_ok, total_err)


if __name__ == "__main__":
    main()
