# Account profile (read this first)

| | |
|---|---|
| Firm / program | Goat Funded Trader, 2-Step GOAT |
| Status | **FUNDED** (evaluation passed), recorded 2026-12-06 |
| Account size | **$25,000** |
| Platform | TradeLocker (Studio bots), run on your own computer, no VPS/VPN |
| Bot defaults | `ACCOUNT_START=25000`, `PHASE_TARGET_PCT=0`, `RISK_PCT=0.3` × 4 coins |
| Drawdown rule | **no halt**: risk ×0.75 at −2%, ×0.5 at −4%, ×0.25 at −6% from peak balance; hard stop only at the $23,250 floor (decided 2026-12-06) |
| Weekends | **trades weekends** (`WEEKEND_MODE="trade"`, confirmed 2026-12-06) |

## Funded rules that matter (from GFT_RULES.md)
- Daily loss 4% of the day's base (higher of balance/equity at 17:00 NY) → about $1,000.
- Max loss 10% static → equity must never touch **$22,500**.
- **Goat Guard:** combined floating loss ≥ 2% of initial ($500) → profit split drops to 50%;
  second time = breach. The bot keeps it below that: 4 × 0.3% risk ≈ 1.2% worst case, plus a
  per-bot backstop at 0.45% (`FLOATING_LOSS_CAP_PCT`).
- Payouts need 3 profitable days per payout (4 for accounts bought on/after 25 Jul 2026);
  a profitable day = ≥ 0.5% of initial = **$125 realized**. At 0.3% risk that's ~1.7R in a day,
  about 2 per month historically → expect a payout every 1.5–2 months.
- Trades closed in < 60 s (or < 120 s if bought before 6 Oct 2026) have their profit removed.
  The bot's exits are hours or days later.
- Max daily profit $3,000; news profit cap per release (3% / 1%); Friday-last-3h → Monday-first-3h
  profits removed. Not an issue for this bot at 0.3%, but check the crypto session hours.
- No trade for 30 days = breach.

## Funded expectations (Monte Carlo, 2024–2026 out-of-sample blocks, 12 months, 0.3% risk)
| | deployed: scaling 2/4/6%, no halt | old: halt at −6% |
|---|---|---|
| P(breach) | 0% | 0% |
| P(bot stops in the year) (floor $23,250) | 1.6% | 27% |
| Median 12-month return | +9.6% (~$2,400) | +9% |
| 10th percentile | −2.1% | −3.3% |
| P(losing year) | 16% | 20% |
Before the profit split. Source: `research/run_funded.py`.

## Still unknown (please tell me)
1. Purchase date (60 s vs 120 s minimum hold; news cap 3% vs 1%; 3 vs 4 payout days).
2. Goat Guard account, or the 1% floating-loss add-on? With the add-on: `RISK_PCT=0.2`.
3. TradeLocker instrument info for BTCUSD/ETHUSD/SOLUSD/XRPUSD: contract size, lot step, min lot.
