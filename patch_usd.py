"""
patch_usd.py — Scrape les indicateurs manquants de USD.csv et les injecte.
Lance automatiquement Chrome (visible) via webdriver-manager.
"""
from __future__ import annotations
import logging, sys, time
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
OUTPUT_DIR = HERE / "output"
logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s  %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout)])
log = logging.getLogger(__name__)

MISSING = {
    "business_conf":  "https://tradingeconomics.com/united-states/business-optimism",
    "vix":            "https://tradingeconomics.com/united-states/vix",
    "breakeven_10y":  "https://tradingeconomics.com/united-states/10-year-breakeven-inflation-rate",
    "breakeven_5y5y": "https://tradingeconomics.com/united-states/5-year-5-year-forward-inflation-expectation-rate",
    "ig_spread_oas":  "https://tradingeconomics.com/united-states/corporate-bond-spread",
}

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
    opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver

def main():
    import tedata as ted
    usd_path = OUTPUT_DIR / "USD.csv"
    df = pd.read_csv(usd_path, index_col="date", parse_dates=True)

    driver = make_driver()
    try:
        for indicator, url in MISSING.items():
            log.info("FETCH  %-20s  %s", indicator, url)
            try:
                scraped = ted.scrape_chart(url=url, browser="chrome",
                                           use_existing_driver=True, driver=driver)
                s = scraped.series
                if s is None or s.empty:
                    raise ValueError("série vide")
                s.index = pd.to_datetime(s.index).normalize()
                s = s.sort_index()
                s = s[~s.index.duplicated(keep="last")]
                full_idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
                s = s.reindex(full_idx).ffill()
                s = s.reindex(df.index).ffill()
                df[indicator] = s
                log.info("  OK   %d pts", s.notna().sum())
            except Exception as e:
                log.warning("  ERR  %s : %s", indicator, e)
            time.sleep(4)
    finally:
        driver.quit()

    df.to_csv(usd_path)
    log.info("USD.csv mis à jour → %d col", df.shape[1])
    print("\nColonnes USD:", list(df.columns))

if __name__ == "__main__":
    main()
