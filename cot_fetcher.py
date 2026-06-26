"""
cot_fetcher.py — Télécharge les données COT (CFTC) pour les 7 devises.

Source : CFTC "Traders in Financial Futures" (TFF) — fichiers annuels publics, sans clé API.
Colonnes ajoutées dans chaque CSV pays :
  cot_net    = NonComm_Long - NonComm_Short  (contrats nets spéculatifs)
  cot_zscore = z-score 52 semaines du cot_net

Usage :
  python cot_fetcher.py
"""
from __future__ import annotations

import io
import logging
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

HERE       = Path(__file__).parent
OUTPUT_DIR = HERE / "output"
LOG_FILE   = HERE / "scraper.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ── Correspondances marché CFTC → code pays ──────────────────────────────────
# Nom exact dans la colonne "Market_and_Exchange_Names" du fichier CFTC
COT_MARKET_MAP: dict[str, str] = {
    "EURO FX - CHICAGO MERCANTILE EXCHANGE":         "EUR",
    "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE":   "GBP",
    "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE":    "JPY",
    "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE": "AUD",
    "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE": "CAD",
    "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE":     "CHF",
}

# Années à télécharger (fichiers annuels CFTC)
YEARS = list(range(2015, 2026))
CFTC_URL = "https://www.cftc.gov/files/dea/history/fut_fin_xls_{year}.zip"

COLS_KEEP = [
    "Market_and_Exchange_Names",
    "As_of_Date_In_Form_YYMMDD",
    "Lev_Money_Positions_Long_All",
    "Lev_Money_Positions_Short_All",
]


def download_year(year: int) -> pd.DataFrame | None:
    url = CFTC_URL.format(year=year)
    log.info("CFTC   %d  %s", year, url)
    try:
        r = requests.get(url, timeout=60)
        if r.status_code == 404:
            log.warning("  404 pour %d — ignoré", year)
            return None
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            fname = z.namelist()[0]
            with z.open(fname) as f:
                data = f.read()
            if fname.endswith(".xls"):
                df = pd.read_excel(io.BytesIO(data), engine="xlrd")
            elif fname.endswith(".xlsx"):
                df = pd.read_excel(io.BytesIO(data), engine="openpyxl")
            else:
                df = pd.read_csv(io.BytesIO(data), low_memory=False)
        log.info("  OK   %d lignes", len(df))
        return df
    except Exception as exc:
        log.warning("  ERR  %d : %s", year, exc)
        return None


def build_cot_series(market_name: str, raw: pd.DataFrame) -> pd.Series:
    sub = raw[raw["Market_and_Exchange_Names"].str.upper() == market_name].copy()
    sub["date"] = pd.to_datetime(sub["As_of_Date_In_Form_YYMMDD"], format="%y%m%d")
    sub = sub.sort_values("date").drop_duplicates("date")
    sub["cot_net"] = (
        pd.to_numeric(sub["Lev_Money_Positions_Long_All"], errors="coerce") -
        pd.to_numeric(sub["Lev_Money_Positions_Short_All"], errors="coerce")
    )
    s = sub.set_index("date")["cot_net"].dropna()
    return s


def main() -> None:
    # ── Téléchargement de tous les fichiers annuels ───────────────────────────
    frames = []
    for year in YEARS:
        df = download_year(year)
        if df is not None:
            # Normalise les noms de colonnes (espaces → underscores parfois)
            df.columns = [c.strip() for c in df.columns]
            frames.append(df[COLS_KEEP])

    if not frames:
        log.error("Aucune donnée CFTC téléchargée.")
        sys.exit(1)

    raw = pd.concat(frames, ignore_index=True)
    raw["Market_and_Exchange_Names"] = raw["Market_and_Exchange_Names"].str.upper().str.strip()
    log.info("Total lignes CFTC brutes : %d", len(raw))

    # ── Construction des séries par pays ──────────────────────────────────────
    for market_name, country in COT_MARKET_MAP.items():
        csv_path = OUTPUT_DIR / f"{country}.csv"
        if not csv_path.exists():
            log.warning("%s.csv introuvable — ignoré", country)
            continue

        s_net = build_cot_series(market_name, raw)
        if s_net.empty:
            log.warning("  Aucune donnée COT pour %s (%s)", country, market_name)
            continue

        # Z-score 52 semaines (rolling 52 points hebdo)
        s_zscore = (s_net - s_net.rolling(52, min_periods=10).mean()) / \
                   s_net.rolling(52, min_periods=10).std()

        # Réindexe quotidien + ffill
        full_idx = pd.date_range(s_net.index.min(), s_net.index.max(), freq="D")
        s_net    = s_net.reindex(full_idx).ffill()
        s_zscore = s_zscore.reindex(full_idx).ffill()

        # Merge dans le CSV pays
        df = pd.read_csv(csv_path, index_col="date", parse_dates=True)
        s_net    = s_net.reindex(df.index).ffill()
        s_zscore = s_zscore.reindex(df.index).ffill()
        df["cot_net"]    = s_net
        df["cot_zscore"] = s_zscore.round(4)
        df.to_csv(csv_path)
        log.info("[%s] cot_net + cot_zscore ajoutés (%d pts)", country, s_net.notna().sum())


if __name__ == "__main__":
    main()
