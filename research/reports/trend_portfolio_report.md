# Multi-coin trend-following portfolio (funded $25,000 account)

12 coins (BTC ETH SOL XRP LTC BNB ADA DOGE LINK BCH DOT AVAX), Binance spot 1-hour data to 2026-10-31, 24/7. In-sample before 2024-02-19, out-of-sample after. $62.50 risk per trade (0.25%), 2 x ATR(20) initial stop, max $1,250 per coin (12 positions = $15,000 = 30% margin at 1:2). Costs: BTC/ETH 0.04%, others 0.08% round trip, 1.5x in the main columns; overnight fee 0.05%/day of position value (assumed). Caution: today's big coins only (survivorship bias), which flatters long-only systems.

## Out-of-sample (2024-02-19 to 2026-10)

| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DON4H_20_10 | 2024 | 14.4 | 29.6 | -0.03 | 0.93 | 0.94 | 1.00 | 0.86 | -14.6 | -5.4 | 51.9 | 6.36 |
| DON4H_20_10_LONG | 1024 | 7.3 | 27.0 | -0.00 | 0.99 | 1.01 | 1.06 | 0.93 | 0.2 | 0.1 | 40.4 | 5.40 |
| DON4H_55_20 | 964 | 6.9 | 25.0 | -0.07 | 0.86 | 0.88 | 0.95 | 0.79 | -14.1 | -5.2 | 34.7 | 5.02 |
| DON4H_55_20_LONG | 474 | 3.4 | 22.8 | -0.00 | 1.00 | 1.01 | 1.08 | 0.92 | 2.7 | 1.0 | 31.4 | 4.00 |
| DOND_20_10 | 343 | 2.4 | 27.1 | +0.02 | 1.04 | 1.04 | 1.24 | 0.87 | 6.7 | 2.5 | 25.3 | 6.32 |
| DOND_20_10_LONG | 172 | 1.2 | 25.0 | +0.22 | 1.34 | 1.34 | 1.59 | 1.12 | 14.0 | 5.2 | 20.3 | 6.32 |
| EMA4H_20_100 | 943 | 6.7 | 18.5 | -0.02 | 0.96 | 0.97 | 1.10 | 0.83 | 6.4 | 2.4 | 32.5 | 6.91 |
| EMA4H_20_100_LONG | 470 | 3.3 | 16.8 | +0.07 | 1.12 | 1.13 | 1.27 | 0.98 | 15.9 | 5.9 | 34.6 | 7.05 |
| TSMOM_D_28 | 1049 | 7.5 | 27.5 | +0.02 | 1.05 | 1.06 | 1.22 | 0.90 | 12.6 | 4.7 | 23.4 | 6.81 |
| TSMOM_D_28_LONG | 526 | 3.7 | 25.5 | +0.06 | 1.18 | 1.19 | 1.38 | 1.00 | 15.1 | 5.6 | 24.7 | 6.81 |
| SMAD_100 | 493 | 3.5 | 17.8 | +0.06 | 1.18 | 1.19 | 1.52 | 0.89 | 18.7 | 6.9 | 24.2 | 7.42 |
| SMAD_100_LONG | 245 | 1.7 | 13.1 | +0.16 | 1.39 | 1.40 | 1.76 | 1.08 | 20.5 | 7.6 | 24.6 | 7.42 |

## In-sample (2017-2024)

| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DON4H_20_10 | 3481 | 10.3 | 31.3 | +0.14 | 1.29 | 1.30 | 1.37 | 1.21 | 116.9 | 18.0 | 26.6 | 5.59 |
| DON4H_20_10_LONG | 1770 | 5.2 | 31.0 | +0.29 | 1.60 | 1.62 | 1.69 | 1.51 | 126.4 | 19.4 | 29.4 | 5.16 |
| DON4H_55_20 | 1591 | 4.7 | 27.6 | +0.21 | 1.37 | 1.38 | 1.47 | 1.27 | 80.8 | 12.4 | 26.2 | 8.01 |
| DON4H_55_20_LONG | 820 | 2.4 | 26.0 | +0.43 | 1.72 | 1.74 | 1.84 | 1.61 | 86.0 | 13.2 | 21.1 | 7.92 |
| DOND_20_10 | 572 | 1.7 | 36.9 | +0.79 | 2.47 | 2.48 | 2.79 | 2.18 | 107.6 | 16.5 | 15.2 | 5.07 |
| DOND_20_10_LONG | 282 | 0.8 | 37.2 | +1.61 | 3.81 | 3.83 | 4.27 | 3.38 | 109.0 | 16.8 | 18.3 | 5.07 |
| EMA4H_20_100 | 1546 | 4.6 | 23.2 | +0.49 | 1.81 | 1.82 | 2.01 | 1.62 | 180.8 | 27.8 | 18.4 | 6.19 |
| EMA4H_20_100_LONG | 775 | 2.3 | 21.3 | +0.94 | 2.51 | 2.53 | 2.77 | 2.27 | 174.1 | 26.8 | 21.8 | 6.14 |
| TSMOM_D_28 | 1725 | 5.1 | 32.9 | +0.39 | 2.28 | 2.30 | 2.55 | 2.02 | 163.2 | 25.1 | 13.9 | 5.98 |
| TSMOM_D_28_LONG | 863 | 2.6 | 32.3 | +0.80 | 3.50 | 3.53 | 3.88 | 3.14 | 165.4 | 25.4 | 17.6 | 6.17 |
| SMAD_100 | 917 | 2.7 | 15.8 | +0.60 | 2.49 | 2.50 | 2.91 | 2.11 | 128.7 | 19.8 | 35.7 | 11.37 |
| SMAD_100_LONG | 457 | 1.4 | 14.7 | +1.33 | 4.14 | 4.17 | 4.82 | 3.54 | 143.7 | 22.1 | 32.7 | 11.49 |

## Choice (in-sample only)

Highest in-sample portfolio PF at 1.5x: **SMAD_100_LONG**.

## Robustness: lookbacks x0.8 / x1.2

| Lookbacks | IS PF | OOS PF | OOS trades |
|---|---:|---:|---:|
| x0.8 | 4.23 | 1.52 | 281 |
| x1.0 | 4.14 | 1.39 | 245 |
| x1.2 | 5.19 | 1.06 | 208 |

## Real vs random direction (chosen system, 1x costs; random = coin flip per signal, 3 seeds)

- In-sample: real PF 4.17 vs random 2.21, 4.00, 2.68
- Out-of-sample: real PF 1.40 vs random 1.37, 0.55, 1.03

## Year by year (chosen system, 1.5x costs + fee)

| Year | Trades | PF | Net % of $25k |
|---|---:|---:|---:|
| 2017 | 2 | 1.80 | +0.9 |
| 2018 | 19 | 0.03 | -2.6 |
| 2019 | 31 | 7.94 | +20.0 |
| 2020 | 91 | 10.69 | +20.4 |
| 2021 | 72 | 5.38 | +97.5 |
| 2022 | 110 | 0.05 | -14.8 |
| 2023 | 118 | 3.27 | +20.9 |
| 2024 | 113 | 2.91 | +27.4 |
| 2025 | 99 | 0.61 | -5.2 |
| 2026 | 47 | 0.52 | -0.2 |

## Per coin, out-of-sample (chosen system, 1.5x)

| Coin | Trades | PF | Net $ |
|---|---:|---:|---:|
| ADAUSDT | 19 | 1.74 | +388 |
| AVAXUSDT | 16 | 0.63 | -124 |
| BCHUSDT | 22 | 0.49 | -297 |
| BNBUSDT | 16 | 1.66 | +258 |
| BTCUSDT | 20 | 1.09 | +43 |
| DOGEUSDT | 15 | 3.56 | +1225 |
| DOTUSDT | 20 | 0.40 | -305 |
| ETHUSDT | 22 | 1.40 | +196 |
| LINKUSDT | 17 | 0.79 | -118 |
| LTCUSDT | 24 | 0.74 | -145 |
| SOLUSDT | 30 | 0.95 | -27 |
| XRPUSDT | 24 | 2.59 | +1322 |

## One year on the funded account (Monte Carlo, 5-day blocks of out-of-sample days, 5000 runs)

- firm limit broken: 75.6%; bot's own -7% stop: 17.0%
- return after one year: median +3.3%, bad case (10th pct) -7.3%, profitable in 64% of runs

## Acceptance (out-of-sample, 1.5x: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, breach < 15%)

- SMAD_100_LONG: **NOT READY: max DD 24.6% > 6%; worst day 7.42% > 2.5%; breach 75.6% >= 15%**
