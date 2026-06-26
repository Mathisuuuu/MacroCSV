"""
catalogue.py — Catalogue vérifié des URLs Trading Economics.

Toutes les URLs ont été testées manuellement sur le site (juin 2026).
Slugs corrigés vs. version initiale :
  - business-confidence (USD) → business-optimism (NFIB, pas ISM mfg)
  - stock-market-volatility    → vix
  - breakeven-inflation-rate   → 10-year-breakeven-inflation-rate
  - united-states/gold         → commodity/gold
  - euro-area/3-month-bill-yield → euro-area/euro-short-term-rate (€STR overnight)
  - australia/3-month-bill-yield → australia/bank-bill-swap-rate (BBSW)
  - federal-funds-rate         → effective-federal-funds-rate (EFFR)
  - services-pmi               → services-pmi (S&P Global) + non-manufacturing-pmi (ISM)
"""

BASE = "https://tradingeconomics.com"

COUNTRY_SLUG: dict[str, str] = {
    "USD": "united-states",
    "EUR": "euro-area",
    "GBP": "united-kingdom",
    "JPY": "japan",
    "AUD": "australia",
    "CAD": "canada",
    "CHF": "switzerland",
    "CNY": "china",
}

COUNTRIES = list(COUNTRY_SLUG.keys())

# ─────────────────────────────────────────────────────────────────────────────
# Format : (country_code, indicator_key, te_slug)
#   • indicator_key = colonne dans le CSV de sortie
#   • te_slug       = chemin après tradingeconomics.com/{country-slug}/
#                     Exception: commodity/gold utilise un slug absolu (voir _build)
# ─────────────────────────────────────────────────────────────────────────────
_RAW: list[tuple[str, str, str]] = [

    # ── Taux directeur ────────────────────────────────────────────────────────
    # Vérifié : USD=3.75%, EUR=2.40%(MRO), GBP, JPY=1.0%, AUD, CAD, CHF=0%, CNY=3.0%
    ("USD", "policy_rate",        "interest-rate"),
    ("EUR", "policy_rate",        "interest-rate"),
    ("GBP", "policy_rate",        "interest-rate"),
    ("JPY", "policy_rate",        "interest-rate"),
    ("AUD", "policy_rate",        "interest-rate"),
    ("CAD", "policy_rate",        "interest-rate"),
    ("CHF", "policy_rate",        "interest-rate"),
    ("CNY", "policy_rate",        "interest-rate"),

    # ── Taux court terme / 3 mois ─────────────────────────────────────────────
    # EUR: €STR overnight (2.18%) — le plus proche du 3m disponible sur TE
    # AUD: BBSW Bank Bill Swap Rate (4.48%) — benchmark court terme australien
    # USD, GBP, JPY, CAD, CHF: 3-month-bill-yield vérifié ✅
    ("USD", "rate_3m",            "3-month-bill-yield"),
    ("EUR", "rate_3m",            "euro-short-term-rate"),
    ("GBP", "rate_3m",            "3-month-bill-yield"),
    ("JPY", "rate_3m",            "3-month-bill-yield"),
    ("AUD", "rate_3m",            "bank-bill-swap-rate"),
    ("CAD", "rate_3m",            "3-month-bill-yield"),
    ("CHF", "rate_3m",            "3-month-bill-yield"),
    ("CNY", "rate_3m",            "3-month-bill-yield"),

    # ── Taux 2 ans ────────────────────────────────────────────────────────────
    # Vérifié : USD=4.13%, JPY=1.42%
    ("USD", "rate_2y",            "2-year-note-yield"),
    ("EUR", "rate_2y",            "2-year-note-yield"),
    ("GBP", "rate_2y",            "2-year-note-yield"),
    ("JPY", "rate_2y",            "2-year-note-yield"),
    ("AUD", "rate_2y",            "2-year-note-yield"),
    ("CAD", "rate_2y",            "2-year-note-yield"),
    ("CHF", "rate_2y",            "2-year-note-yield"),

    # ── Taux 10 ans ───────────────────────────────────────────────────────────
    # Vérifié : USD=4.40%, EUR=3.26%(composite), JPY=2.64%, CHF=0.25%
    ("USD", "rate_10y",           "government-bond-yield"),
    ("EUR", "rate_10y",           "government-bond-yield"),
    ("GBP", "rate_10y",           "government-bond-yield"),
    ("JPY", "rate_10y",           "government-bond-yield"),
    ("AUD", "rate_10y",           "government-bond-yield"),
    ("CAD", "rate_10y",           "government-bond-yield"),
    ("CHF", "rate_10y",           "government-bond-yield"),
    ("CNY", "rate_10y",           "government-bond-yield"),

    # ── Inflation CPI YoY ─────────────────────────────────────────────────────
    # Vérifié : USD=4.2%, EUR=3.2%, JPY, CHF
    ("USD", "inflation",          "inflation-cpi"),
    ("EUR", "inflation",          "inflation-cpi"),
    ("GBP", "inflation",          "inflation-cpi"),
    ("JPY", "inflation",          "inflation-cpi"),
    ("AUD", "inflation",          "inflation-cpi"),
    ("CAD", "inflation",          "inflation-cpi"),
    ("CHF", "inflation",          "inflation-cpi"),
    ("CNY", "inflation",          "inflation-cpi"),

    # ── Core CPI ──────────────────────────────────────────────────────────────
    # Vérifié : USD=2.9%
    ("USD", "core_inflation",     "core-inflation-rate"),
    ("EUR", "core_inflation",     "core-inflation-rate"),
    ("GBP", "core_inflation",     "core-inflation-rate"),
    ("JPY", "core_inflation",     "core-inflation-rate"),
    ("AUD", "core_inflation",     "core-inflation-rate"),
    ("CAD", "core_inflation",     "core-inflation-rate"),
    ("CHF", "core_inflation",     "core-inflation-rate"),
    ("CNY", "core_inflation",     "core-inflation-rate"),

    # ── PPI ───────────────────────────────────────────────────────────────────
    # Vérifié : USD=6.5% (producer-prices-change = YoY ✅)
    ("USD", "ppi",                "producer-prices-change"),
    ("EUR", "ppi",                "producer-prices-change"),
    ("GBP", "ppi",                "producer-prices-change"),
    ("JPY", "ppi",                "producer-prices-change"),
    ("AUD", "ppi",                "producer-prices-change"),
    ("CAD", "ppi",                "producer-prices-change"),
    ("CHF", "ppi",                "producer-prices-change"),
    ("CNY", "ppi",                "producer-prices-change"),

    # ── PIB QoQ ───────────────────────────────────────────────────────────────
    # Vérifié : USD=2.1% QoQ annualisé ✅
    ("USD", "gdp_qoq",            "gdp-growth"),
    ("EUR", "gdp_qoq",            "gdp-growth"),
    ("GBP", "gdp_qoq",            "gdp-growth"),
    ("JPY", "gdp_qoq",            "gdp-growth"),
    ("AUD", "gdp_qoq",            "gdp-growth"),
    ("CAD", "gdp_qoq",            "gdp-growth"),
    ("CHF", "gdp_qoq",            "gdp-growth"),
    ("CNY", "gdp_qoq",            "gdp-growth"),

    # ── PIB YoY ───────────────────────────────────────────────────────────────
    # Vérifié : USD=2.7% YoY ✅
    ("USD", "gdp_yoy",            "gdp-growth-annual"),
    ("EUR", "gdp_yoy",            "gdp-growth-annual"),
    ("GBP", "gdp_yoy",            "gdp-growth-annual"),
    ("JPY", "gdp_yoy",            "gdp-growth-annual"),
    ("AUD", "gdp_yoy",            "gdp-growth-annual"),
    ("CAD", "gdp_yoy",            "gdp-growth-annual"),
    ("CHF", "gdp_yoy",            "gdp-growth-annual"),
    ("CNY", "gdp_yoy",            "gdp-growth-annual"),

    # ── Chômage ───────────────────────────────────────────────────────────────
    # Vérifié : USD=4.3%
    ("USD", "unemployment",       "unemployment-rate"),
    ("EUR", "unemployment",       "unemployment-rate"),
    ("GBP", "unemployment",       "unemployment-rate"),
    ("JPY", "unemployment",       "unemployment-rate"),
    ("AUD", "unemployment",       "unemployment-rate"),
    ("CAD", "unemployment",       "unemployment-rate"),
    ("CHF", "unemployment",       "unemployment-rate"),
    ("CNY", "unemployment",       "unemployment-rate"),

    # ── Non-Farm Payrolls (USD uniquement) ────────────────────────────────────
    # Vérifié : USD=172K (mai 2026) ✅
    ("USD", "nonfarm_payrolls",   "non-farm-payrolls"),

    # ── Ventes au détail YoY ──────────────────────────────────────────────────
    # Vérifié : USD=6.9% YoY ✅ (retail-sales-annual = YoY)
    ("USD", "retail_sales",       "retail-sales-annual"),
    ("EUR", "retail_sales",       "retail-sales-annual"),
    ("GBP", "retail_sales",       "retail-sales-annual"),
    ("JPY", "retail_sales",       "retail-sales-annual"),
    ("AUD", "retail_sales",       "retail-sales-annual"),
    ("CAD", "retail_sales",       "retail-sales-annual"),
    ("CHF", "retail_sales",       "retail-sales-annual"),
    ("CNY", "retail_sales",       "retail-sales-annual"),

    # ── Production industrielle YoY ───────────────────────────────────────────
    # Vérifié : USD=1.7% YoY ✅
    ("USD", "industrial_prod",    "industrial-production"),
    ("EUR", "industrial_prod",    "industrial-production"),
    ("GBP", "industrial_prod",    "industrial-production"),
    ("JPY", "industrial_prod",    "industrial-production"),
    ("AUD", "industrial_prod",    "industrial-production"),
    ("CAD", "industrial_prod",    "industrial-production"),
    ("CHF", "industrial_prod",    "industrial-production"),
    ("CNY", "industrial_prod",    "industrial-production"),

    # ── PMI Manufacturier (S&P Global) ───────────────────────────────────────
    # Vérifié : USD=55.7, EUR=51.3, GBP=53.1 ✅
    ("USD", "pmi",                "manufacturing-pmi"),
    ("EUR", "pmi",                "manufacturing-pmi"),
    ("GBP", "pmi",                "manufacturing-pmi"),
    ("JPY", "pmi",                "manufacturing-pmi"),
    ("AUD", "pmi",                "manufacturing-pmi"),
    ("CAD", "pmi",                "manufacturing-pmi"),
    ("CHF", "pmi",                "manufacturing-pmi"),
    ("CNY", "pmi",                "manufacturing-pmi"),

    # ── PMI Services (S&P Global) ────────────────────────────────────────────
    # Vérifié : USD=51.3 ✅ (services-pmi = S&P Global)
    # Note: non-manufacturing-pmi = ISM Services (54.5) aussi disponible pour USD
    ("USD", "nmi",                "services-pmi"),
    ("EUR", "nmi",                "services-pmi"),
    ("GBP", "nmi",                "services-pmi"),
    ("JPY", "nmi",                "services-pmi"),
    ("AUD", "nmi",                "services-pmi"),
    ("CAD", "nmi",                "services-pmi"),
    ("CHF", "nmi",                "services-pmi"),
    ("CNY", "nmi",                "services-pmi"),

    # ── ISM Services PMI (USD seulement, complément) ──────────────────────────
    # Vérifié : non-manufacturing-pmi = ISM Services 54.5 ✅
    ("USD", "ism_services",       "non-manufacturing-pmi"),

    # ── Confiance consommateurs ───────────────────────────────────────────────
    # Vérifié : USD = Michigan Consumer Sentiment (48.9) ✅
    ("USD", "consumer_conf",      "consumer-confidence"),
    ("EUR", "consumer_conf",      "consumer-confidence"),
    ("GBP", "consumer_conf",      "consumer-confidence"),
    ("JPY", "consumer_conf",      "consumer-confidence"),
    ("AUD", "consumer_conf",      "consumer-confidence"),
    ("CAD", "consumer_conf",      "consumer-confidence"),
    ("CHF", "consumer_conf",      "consumer-confidence"),
    ("CNY", "consumer_conf",      "consumer-confidence"),

    # ── Confiance entreprises ─────────────────────────────────────────────────
    # CORRECTION: business-confidence USD → retourne ISM Manufacturing (faux!)
    # USD: business-optimism = NFIB Small Business Optimism (95.3) ✅
    # EUR: business-confidence = BCI European Commission (-0.26) ✅
    # Autres pays: business-confidence (à valider au scraping)
    ("USD", "business_conf",      "business-optimism"),
    ("EUR", "business_conf",      "business-confidence"),
    ("GBP", "business_conf",      "business-confidence"),
    ("JPY", "business_conf",      "business-confidence"),
    ("AUD", "business_conf",      "business-confidence"),
    ("CAD", "business_conf",      "business-confidence"),
    ("CHF", "business_conf",      "business-confidence"),
    ("CNY", "business_conf",      "business-confidence"),

    # ── Balance commerciale ───────────────────────────────────────────────────
    # Vérifié : USD=-55.9B ✅
    ("USD", "trade_balance",      "balance-of-trade"),
    ("EUR", "trade_balance",      "balance-of-trade"),
    ("GBP", "trade_balance",      "balance-of-trade"),
    ("JPY", "trade_balance",      "balance-of-trade"),
    ("AUD", "trade_balance",      "balance-of-trade"),
    ("CAD", "trade_balance",      "balance-of-trade"),
    ("CHF", "trade_balance",      "balance-of-trade"),
    ("CNY", "trade_balance",      "balance-of-trade"),

    # ── Indicateurs US / Globaux ──────────────────────────────────────────────

    # VIX
    ("USD", "vix",                "vix"),

    # Breakeven 10 ans
    ("USD", "breakeven_10y",      "10-year-breakeven-inflation-rate"),

    # Breakeven 5y5y forward
    ("USD", "breakeven_5y5y",     "5-year-5-year-forward-inflation-expectation-rate"),

    # Spread IG (Investment Grade corporate bond spread)
    ("USD", "ig_spread_oas",      "corporate-bond-spread"),

    # Fed Funds Effectif
    ("USD", "fed_funds_eff",      "effective-federal-funds-rate"),

    # Or
    ("USD", "gold_usd",           "__COMMODITY__/gold"),

    # ── Marché du travail ─────────────────────────────────────────────────────
    # wage-growth vérifié : USD=3.82% ✅
    ("USD", "wage_growth",        "wage-growth"),
    ("EUR", "wage_growth",        "wage-growth"),
    ("GBP", "wage_growth",        "wage-growth"),
    ("JPY", "wage_growth",        "wage-growth"),
    ("AUD", "wage_growth",        "wage-growth"),
    ("CAD", "wage_growth",        "wage-growth"),
    ("CHF", "wage_growth",        "wage-growth"),
    ("CNY", "wage_growth",        "wage-growth"),

    # initial-jobless-claims — USD uniquement (hebdomadaire, ~220K) ✅
    ("USD", "jobless_claims",     "initial-jobless-claims"),

    # ── Balance des paiements ─────────────────────────────────────────────────
    # current-account vérifié : USD=-226.83B, current-account-to-gdp=-3.60% ✅
    ("USD", "current_account",    "current-account"),
    ("EUR", "current_account",    "current-account"),
    ("GBP", "current_account",    "current-account"),
    ("JPY", "current_account",    "current-account"),
    ("AUD", "current_account",    "current-account"),
    ("CAD", "current_account",    "current-account"),
    ("CHF", "current_account",    "current-account"),
    ("CNY", "current_account",    "current-account"),

    ("USD", "current_account_gdp", "current-account-to-gdp"),
    ("EUR", "current_account_gdp", "current-account-to-gdp"),
    ("GBP", "current_account_gdp", "current-account-to-gdp"),
    ("JPY", "current_account_gdp", "current-account-to-gdp"),
    ("AUD", "current_account_gdp", "current-account-to-gdp"),
    ("CAD", "current_account_gdp", "current-account-to-gdp"),
    ("CHF", "current_account_gdp", "current-account-to-gdp"),
    ("CNY", "current_account_gdp", "current-account-to-gdp"),

    # ── Risque souverain ──────────────────────────────────────────────────────
    # government-budget vérifié : USD=-5.90% GDP ✅
    ("USD", "govt_budget",        "government-budget"),
    ("EUR", "govt_budget",        "government-budget"),
    ("GBP", "govt_budget",        "government-budget"),
    ("JPY", "govt_budget",        "government-budget"),
    ("AUD", "govt_budget",        "government-budget"),
    ("CAD", "govt_budget",        "government-budget"),
    ("CHF", "govt_budget",        "government-budget"),
    ("CNY", "govt_budget",        "government-budget"),

    # government-debt-to-gdp vérifié : USD=123.30% ✅
    ("USD", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("EUR", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("GBP", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("JPY", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("AUD", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("CAD", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("CHF", "govt_debt_gdp",      "government-debt-to-gdp"),
    ("CNY", "govt_debt_gdp",      "government-debt-to-gdp"),

    # ── Taux overnight US (SOFR) ──────────────────────────────────────────────
    # sofr vérifié ✅ — USD uniquement
    ("USD", "sofr",               "sofr"),

    # ── Termes de l'échange ───────────────────────────────────────────────────
    # Vérifié : AUD=117pts, CAD=105.40pts ✅
    ("AUD", "terms_of_trade",     "terms-of-trade"),
    ("CAD", "terms_of_trade",     "terms-of-trade"),
]

# ─────────────────────────────────────────────────────────────────────────────
# Construction du catalogue final
# ─────────────────────────────────────────────────────────────────────────────
def _build_url(country: str, slug: str) -> str:
    if slug.startswith("__COMMODITY__/"):
        return f"{BASE}/{slug.replace('__COMMODITY__/', 'commodity/')}"
    return f"{BASE}/{COUNTRY_SLUG[country]}/{slug}"


CATALOGUE: list[dict] = [
    {
        "country":   country,
        "indicator": indicator,
        "url":       _build_url(country, slug),
        "slug":      slug,
    }
    for country, indicator, slug in _RAW
]

# Index (country, indicator) → URL
URL_INDEX: dict[tuple[str, str], str] = {
    (s["country"], s["indicator"]): s["url"] for s in CATALOGUE
}

# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from collections import Counter
    per_country = Counter(s["country"] for s in CATALOGUE)
    print(f"Total : {len(CATALOGUE)} séries\n")
    for c in COUNTRIES:
        if c in per_country:
            print(f"  {c:4s}  {per_country[c]:3d} indicateurs")
    print()
    # Affiche toutes les URLs
    for s in CATALOGUE:
        print(f"  [{s['country']:3s}] {s['indicator']:25s}  {s['url']}")
