# Funded $25,000 account check (bot defaults, NAS100, real bot code)

Generated 2026-12-06 04:14. Settings: the bot's defaults as shipped (ORB 5m + quiet-market filter, 0.5% = $125 risk, internal stops -2.5% day / -7% total, firm limits 4% daily / 10% static). Out-of-sample 2022-01-26 to 2026-11-13; each calendar year a fresh $25,000 account.

| Costs | Trades | Win % | PF | Net $ | Net % | Per year % | Max DD % | Worst day % | Lots (median) | Risk $ (median) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.0x | 289 | 34.6 | 1.30 | +6,362 | +25.4 | +5.3 | 5.47 | 0.63 | 0.15 | 118 |
| 1.5x | 289 | 34.6 | 1.28 | +6,003 | +24.0 | +5.0 | 5.60 | 0.64 | 0.15 | 118 |

## One year on the funded account (Monte Carlo, 10,000 runs, 1.5x costs)

- firm limit broken: 0.0%
- bot's own -7% stop reached: 8.4%
- return after one year: median +5.0%, bad case (10th pct) -5.0%, good case (90th pct) +14.4%
- profitable after one year in 76% of runs

