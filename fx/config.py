"""Shared configuration for the FX research harness (Phase 1+)."""
import os
import datetime as dt

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data", "fx")
RAW = os.path.join(DATA, "raw", "histdata")      # downloaded zips (untrusted input)
BARS = os.path.join(DATA, "bars")                 # parquet output
REPORTS = os.path.join(REPO, "reports", "fx")

# Pairs traded by the strategies, plus USDCAD which is only needed to convert AUDCAD P&L to USD.
TRADE_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "EURGBP", "AUDCAD"]
CONVERSION_ONLY = ["USDCAD"]
ALL_PAIRS = TRADE_PAIRS + CONVERSION_ONLY

PIP = {"EURUSD": 0.0001, "GBPUSD": 0.0001, "USDJPY": 0.01, "AUDUSD": 0.0001,
       "EURGBP": 0.0001, "AUDCAD": 0.0001, "USDCAD": 0.0001,
       "XAUUSD": 0.01}    # gold: "pip" = 1 cent per ounce
LOT_SIZE = 100_000        # units per lot (Studio probe: lot_size 100000)
CONTRACT = {"XAUUSD": 100}   # units per lot where not LOT_SIZE (gold: 100 oz, standard; check TradeLocker info)


def contract(pair):
    return CONTRACT.get(pair, LOT_SIZE)


LOT_STEP = 0.01
MAX_LOTS = 50.0
LEVERAGE = 50.0           # GFT funded FX 1:50 (Studio probe: comminfo leverage 50)

# How to turn a P&L in the quote currency into USD: (pair to look up, invert?)
#   EURUSD quote USD -> factor 1
#   USDJPY quote JPY -> 1 / USDJPY
#   EURGBP quote GBP -> GBPUSD
#   AUDCAD quote CAD -> 1 / USDCAD
QUOTE_TO_USD = {
    "EURUSD": None, "GBPUSD": None, "AUDUSD": None,
    "USDJPY": ("USDJPY", True), "USDCAD": ("USDCAD", True),
    "EURGBP": ("GBPUSD", False), "AUDCAD": ("USDCAD", True),
    "XAUUSD": None,
}

FIRST_YEAR = 2016                 # 2016 = indicator warm-up only
LAST_FULL_YEAR = 2025
CURRENT_YEAR_MONTHS = (2026, list(range(1, 12)))   # Jan..Nov 2026 as monthly files

# Data split (brief): tune only on in-sample.
IS_START = dt.datetime(2017, 1, 1)
IS_END = dt.datetime(2023, 1, 1)          # exclusive
OOS_START = dt.datetime(2023, 1, 1)
OOS_END = dt.datetime(2026, 12, 1)        # exclusive (data ends Nov 2026)

# Data windows too damaged to trade or evaluate (HistData outage: ~30% of London/NY hours missing
# Feb-Jul 2023 on every pair; see reports/fx/data_quality.json). Strategies are flat here and
# reports exclude these windows.
BAD_WINDOWS = [(dt.datetime(2023, 2, 1), dt.datetime(2023, 8, 1))]


def in_bad_window(t):
    return any(a <= t < b for a, b in BAD_WINDOWS)
