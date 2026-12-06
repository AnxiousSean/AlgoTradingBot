# BTC trend following on longer timeframes (funded $25,000 account)

Binance BTCUSDT 2017-08-17 to 2026-12-05, 24/7 including weekends. In-sample before 2024-02-19, out-of-sample after. Risk $125 (0.5%) per trade with a 2 x ATR(20) initial stop, position capped at $15,000 of BTC (30% margin at 1:2). Costs 0.04% round trip (1.5x = 0.06%) plus an overnight fee of 0.05% of position value per day (assumed - check the real BTCUSD swap in TradeLocker). Stops checked on 1-hour bars.

Systems fixed in advance (classic rules); _LONG = long-only version.

## Out-of-sample (2024-02-19 on)

| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DON4H_20_10 | 175 | 1.2 | 26.9 | +0.02 | 1.04 | 1.05 | 1.16 | 0.93 | 4.3 | 1.6 | 13.7 | 3.58 |
| DON4H_20_10_LONG | 88 | 0.6 | 26.1 | +0.14 | 1.22 | 1.24 | 1.35 | 1.11 | 6.3 | 2.2 | 8.1 | 3.58 |
| DON4H_55_20 | 74 | 0.5 | 24.3 | -0.06 | 0.93 | 0.94 | 1.07 | 0.80 | 8.6 | 3.1 | 13.2 | 2.52 |
| DON4H_55_20_LONG | 38 | 0.3 | 28.9 | -0.05 | 0.93 | 0.94 | 1.11 | 0.77 | 7.4 | 2.7 | 8.3 | 2.52 |
| DOND_20_10 | 29 | 0.2 | 34.5 | -0.01 | 0.98 | 0.98 | 1.29 | 0.72 | 5.4 | 1.9 | 4.9 | 1.04 |
| DOND_20_10_LONG | 15 | 0.1 | 33.3 | +0.08 | 1.15 | 1.15 | 1.62 | 0.77 | 2.4 | 0.9 | 3.6 | 1.04 |
| EMA4H_20_100 | 68 | 0.5 | 11.8 | -0.01 | 0.99 | 1.00 | 1.27 | 0.77 | 14.3 | 5.1 | 15.5 | 2.63 |
| EMA4H_20_100_LONG | 34 | 0.2 | 17.6 | +0.64 | 1.78 | 1.80 | 2.32 | 1.36 | 15.2 | 5.4 | 9.5 | 2.63 |
| TSMOM_D_28 | 96 | 0.7 | 31.2 | -0.01 | 0.97 | 0.98 | 1.25 | 0.75 | 6.1 | 2.2 | 5.7 | 1.90 |
| TSMOM_D_28_LONG | 48 | 0.3 | 37.5 | +0.04 | 1.14 | 1.15 | 1.50 | 0.84 | 3.3 | 1.2 | 4.4 | 1.90 |
| SMAD_100 | 42 | 0.3 | 16.7 | -0.04 | 0.89 | 0.90 | 1.43 | 0.49 | 3.7 | 1.3 | 8.8 | 1.69 |
| SMAD_100_LONG | 21 | 0.1 | 14.3 | +0.08 | 1.22 | 1.23 | 1.95 | 0.67 | 2.1 | 0.7 | 6.9 | 1.69 |

## In-sample (2017-2024)

| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DON4H_20_10 | 354 | 1.0 | 31.9 | +0.49 | 1.85 | 1.87 | 2.03 | 1.69 | 86.0 | 13.2 | 9.9 | 3.27 |
| DON4H_20_10_LONG | 183 | 0.5 | 33.3 | +0.85 | 2.50 | 2.53 | 2.74 | 2.28 | 77.6 | 11.9 | 8.0 | 3.27 |
| DON4H_55_20 | 164 | 0.5 | 31.1 | +0.96 | 2.48 | 2.50 | 2.76 | 2.22 | 70.7 | 10.9 | 13.1 | 6.45 |
| DON4H_55_20_LONG | 86 | 0.3 | 32.6 | +1.69 | 3.59 | 3.62 | 4.02 | 3.21 | 64.4 | 9.9 | 11.5 | 6.45 |
| DOND_20_10 | 60 | 0.2 | 45.0 | +1.45 | 4.00 | 4.02 | 4.62 | 3.43 | 41.6 | 6.4 | 10.2 | 4.58 |
| DOND_20_10_LONG | 29 | 0.1 | 48.3 | +2.92 | 7.12 | 7.14 | 8.23 | 6.08 | 40.5 | 6.2 | 10.2 | 4.58 |
| EMA4H_20_100 | 164 | 0.5 | 23.2 | +1.29 | 2.77 | 2.79 | 3.28 | 2.32 | 101.0 | 15.5 | 9.7 | 4.66 |
| EMA4H_20_100_LONG | 82 | 0.2 | 24.4 | +2.25 | 3.99 | 4.02 | 4.69 | 3.39 | 87.9 | 13.5 | 11.5 | 4.66 |
| TSMOM_D_28 | 184 | 0.5 | 32.1 | +0.61 | 3.04 | 3.06 | 3.56 | 2.59 | 53.8 | 8.3 | 10.4 | 3.01 |
| TSMOM_D_28_LONG | 92 | 0.3 | 31.5 | +1.12 | 4.60 | 4.62 | 5.33 | 3.94 | 49.4 | 7.6 | 9.5 | 3.01 |
| SMAD_100 | 76 | 0.2 | 23.7 | +1.11 | 3.79 | 3.81 | 4.84 | 2.90 | 40.9 | 6.3 | 12.8 | 4.43 |
| SMAD_100_LONG | 38 | 0.1 | 23.7 | +2.31 | 6.92 | 6.95 | 8.96 | 5.22 | 42.6 | 6.6 | 13.0 | 4.43 |

## Choice (in-sample only)

Highest in-sample PF at 1.5x costs with at least 100 trades: **TSMOM_D_28**.

## Robustness of the chosen system: all lookbacks x0.8 / x1.2

| Lookbacks | IS PF | OOS PF | OOS trades |
|---|---:|---:|---:|
| x0.8 | 2.38 | 0.86 | 98 |
| x1.0 | 3.04 | 0.97 | 96 |
| x1.2 | 4.62 | 0.94 | 82 |

## Real vs random direction (chosen system, 1x costs, same entry and exit moments)

- In-sample: real PF 3.06 vs random PF 4.26
- Out-of-sample: real PF 0.98 vs random PF 1.83

Reference: BTC itself moved -13% over the out-of-sample period.

## Year by year (chosen system, 1.5x costs + 0.05%/day fee)

| Year | Trades | PF | Net % of $25k |
|---|---:|---:|---:|
| 2017 | 6 | 10.61 | +8.0 |
| 2018 | 43 | 0.95 | +0.9 |
| 2019 | 30 | 2.55 | +7.9 |
| 2020 | 17 | 12.31 | +17.4 |
| 2021 | 25 | 2.18 | +8.8 |
| 2022 | 34 | 0.77 | -0.6 |
| 2023 | 21 | 7.07 | +11.3 |
| 2024 | 35 | 1.65 | +3.6 |
| 2025 | 44 | 0.56 | -2.9 |
| 2026 | 25 | 1.37 | +5.5 |

## One year on the funded account (Monte Carlo from out-of-sample days, 5000 runs)

- firm limit broken: 0.0%; bot's own -7% stop: 2.3%
- return after one year: median +1.8%, bad case (10th pct) -3.2%, profitable in 67% of runs

## Acceptance (out-of-sample, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, breach < 15%)

- TSMOM_D_28: **NOT READY: trades 96 < 100; PF 0.97 < 1.25**
