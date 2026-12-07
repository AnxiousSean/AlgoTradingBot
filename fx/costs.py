"""Trading-cost model for the local FX harness. Every result is NET of these costs.

The candles are BID prices (same as TradeLocker Studio, data_side=bid). So:
  * a BUY fills at the ASK = bid + spread, and buy stops/limits trigger on the ask;
  * a SELL fills at the bid.
That charges exactly one spread per round trip, long or short, and makes short stop-losses
trigger earlier when the spread widens (rollover), as in reality.

Numbers below are ASSUMPTIONS until checked against the live GFT TradeLocker feed (RUNBOOK will
ask you to note real spreads and the swap values from the instrument info). They are set on the
conservative side: no positive swap is ever credited.
"""
import datetime as dt

# Typical spread in pips during liquid hours (07:00-20:45 UTC), raw-spread account.
BASE_SPREAD_PIPS = {
    "EURUSD": 0.4, "GBPUSD": 0.8, "USDJPY": 0.5, "AUDUSD": 0.5,
    "EURGBP": 0.8, "AUDCAD": 1.2, "USDCAD": 0.8,
    "XAUUSD": 25.0,   # gold: 25 cents per oz (typical retail/prop raw spread is 15-40c; check the GFT feed)
}
ASIA_MULT = 1.5             # 23:00-07:00 UTC
ROLLOVER_MULT = 6.0         # 20:45-23:00 UTC (spreads blow out around the 17:00 NY rollover)
COMMISSION_PER_LOT_SIDE = 5.0   # USD; GFT "$5 per lot" on FX, assumed PER SIDE until confirmed
SLIPPAGE_PIPS = 0.3         # per fill (market, stop AND limit: conservative)
SWAP_USD_PER_LOT_NIGHT = {  # charged for each 17:00 NY rollover held, x3 on Wednesday. Always a cost.
    "EURUSD": 7.0, "GBPUSD": 7.0, "USDJPY": 7.0, "AUDUSD": 5.0,
    "EURGBP": 6.0, "AUDCAD": 5.0, "USDCAD": 6.0,
    "XAUUSD": 30.0,   # gold swaps are large (long ~ -$30-60 per lot per night); placeholder
}


def spread_pips(pair, utc, scale=1.0):
    """Spread in pips at UTC time `utc` (bar start)."""
    base = BASE_SPREAD_PIPS[pair] * scale
    hm = utc.hour * 60 + utc.minute
    if 20 * 60 + 45 <= hm < 23 * 60:
        return base * ROLLOVER_MULT
    if hm >= 23 * 60 or hm < 7 * 60:
        return base * ASIA_MULT
    return base


class CostConfig:
    """Bundle of cost settings passed to the harness (all scalable for sensitivity runs)."""

    def __init__(self, spread_scale=1.0, commission=COMMISSION_PER_LOT_SIDE, slippage_pips=SLIPPAGE_PIPS,
                 swap=True, zero=False):
        self.spread_scale = 0.0 if zero else spread_scale
        self.commission = 0.0 if zero else commission
        self.slippage_pips = 0.0 if zero else slippage_pips
        self.swap = False if zero else swap

    def __repr__(self):
        return "Costs(spread x%.2g, comm $%.2f/lot/side, slip %.2f pip, swap %s)" % (
            self.spread_scale, self.commission, self.slippage_pips, self.swap)


ZERO = CostConfig(zero=True)
DEFAULT = CostConfig()
STRESS = CostConfig(spread_scale=1.5, slippage_pips=0.5)
