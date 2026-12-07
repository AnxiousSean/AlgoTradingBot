# Account profile (read this first)

| | |
|---|---|
| Firm / program | Goat Funded Trader, 2-Step GOAT |
| Account | **New FUNDED account, $25,000**, separate from the earlier crypto account (recorded 2026-12-07) |
| Instruments | **Forex only.** Crypto is retired (`archive/crypto/`). |
| Platform | TradeLocker Studio bots, run in the desktop app on your own Windows PC, no VPS/VPN |
| Phase target | none (funded) → `PHASE_TARGET_PCT = 0`, target lock off |

## Rules for this account, in dollars (details and sources: GFT_RULES.md)
| Rule | GFT limit | Bot's own limit (brief) |
|---|---|---|
| Daily loss: 4% of the day's base (higher of balance/equity at 17:00 New York) | $1,000 | no new trades at −1.5% ($375), close all at −2.5% ($625) |
| Max loss, 10% static | equity must never touch **$22,500** | close all and halt at $23,250 (−7%) |
| **Goat Guard**: combined floating loss ≥ 2% of initial | $500 → profit split drops to 50%; second time = **breach** | combined open risk of all FX bots must stay well below $500 (see below) |
| Min hold | profit removed on trades closed in < 60 s (< 120 s if bought before 6 Oct 2026) | H1/H4 strategies, never close < 2 min |
| Max daily profit | $3,000 (excess removed) | not reachable at 0.5% risk |
| News | profit from trades opened/closed ±5 min of a red-folder release capped per release (3% or 1% of initial, by purchase date) | ±15 min entry blackout |
| Weekend | Fri last 3 h → Mon first 3 h: profit removed | no entries after Fri 17:00 UTC, flat by 20:00 UTC |
| Inactivity | no trade for 30 days = breach | alert after 21 days without a trade |
| Leverage | FX 1:50 funded (≈ $2,200 margin per EURUSD lot) | margin < 50% of equity before any order |
| Payout days | a profitable day = ≥ 0.5% of initial = **$125 net**, 3 per payout (4 if bought on/after 25 Jul 2026) | reported by the simulator |
| Hedging | banned, **including across your own GFT accounts** | one bot per symbol; never long and short the same symbol |

## What changes from the brief because this is a funded account
- No Phase 1/Phase 2 targets. The simulator reports instead: P(breach), P(Goat Guard hit),
  P(bot halts at the floor), 12-month return distribution, worst day, and profitable days per month
  (payout pace). The qualification gates (PF ≥ 1.25, ≥ 150 OOS trades, walk-forward windows ≥ −3%,
  P(breach) ≤ 15%, worst day ≤ 2.5%) stay as written.
- **Goat Guard caps total open risk.** Six pairs × 0.5% risk = 3% at once, which is above the 2%
  line, and price gaps can push a loss past the stop. Phase 3 must pick the number of pairs and risk per
  trade so the worst simulated combined floating loss stays under ~1.5% ($375). Each bot also gets its
  own floating-loss backstop, because the bots can't see each other.

## Still unknown (please tell me)
1. Purchase date of this account (60 s vs 120 s, news cap 3% vs 1%, 3 vs 4 payout days).
2. Goat Guard account, or the 1% floating-loss add-on? With the add-on a combined open loss of $250 = instant breach.
3. FX commission: $5 per lot per side, or round trip?
4. The old crypto account: is it closed? If it stays open with no trades, GFT's 30-day inactivity rule breaches it.
