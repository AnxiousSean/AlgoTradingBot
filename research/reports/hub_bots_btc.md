# TradeLocker Hub crypto bots, re-created and tested on BTC

Source: the public bot list on tradelocker.com/hub/bots (16 bots, 9 tested on crypto). Rules are our reading of each page's description and code excerpt; they may differ from the authors' full code. Binance BTCUSDT 1-minute data 2017-08-17 to 2026-12-05; in-sample before 2024-02-19, out-of-sample after. Costs 0.04% round trip (1.5x = 0.06%). Money columns assume about $3,000 of BTC on a $5,000 account (0.6x, the most a 1:2 crypto account allows under a 30% margin cap). Traded 24/7.

## Out-of-sample (2024-02-19 on)

| Bot (our re-creation) | Trades | Trades/day | Win % 1x | PF 0x | PF 1x | PF 1.5x | Net % 1.5x | Per year % 1.5x | Max DD % 1.5x | Worst day % 1.5x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Simple is Best (RSI 30/70, 1h, reverse) | 190 | 0.19 | 61.6 | 0.93 | 0.91 | 0.90 | -21.8 | -7.8 | 59.0 | 9.15 |
| MACDominator (MACD 12/26/9 cross, 1h) | 1855 | 1.82 | 34.0 | 1.01 | 0.95 | 0.92 | -58.7 | -21.0 | 69.1 | 6.18 |
| ScalperBotStrategy (EMA7/14 + RSI 70/30, 30m) | 3101 | 3.04 | 27.7 | 1.05 | 0.95 | 0.91 | -73.4 | -26.3 | 101.1 | 5.83 |
| RSI Junior (RSI 30/70, 15m, reverse) | 657 | 0.64 | 63.0 | 0.97 | 0.93 | 0.91 | -34.7 | -12.4 | 41.6 | 8.57 |
| RSI Rollercoaster (RSI + SMA200 + calm filter, 5m) | 459 | 0.45 | 67.1 | 1.39 | 1.26 | 1.20 | 1.7 | 0.6 | 6.6 | 1.62 |
| Momentum Maestro (SMA20/50, 30m) | 1133 | 1.11 | 35.0 | 1.04 | 0.98 | 0.96 | -22.3 | -8.0 | 70.0 | 8.37 |
| Profit Catcher RSI (long RSI<30 -> >70, 1m) | 5750 | 5.64 | 66.1 | 1.05 | 0.96 | 0.91 | -168.7 | -60.4 | 182.9 | 6.87 |
| 4h 20-bar breakout (stand-in for FC BTC 4H) | 133 | 0.13 | 32.3 | 1.00 | 0.98 | 0.97 | 11.9 | 4.2 | 37.0 | 5.35 |

## In-sample (2017-2024)

| Bot (our re-creation) | Trades | Trades/day | Win % 1x | PF 0x | PF 1x | PF 1.5x | Net % 1.5x | Per year % 1.5x | Max DD % 1.5x | Worst day % 1.5x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Simple is Best (RSI 30/70, 1h, reverse) | 406 | 0.17 | 61.6 | 0.71 | 0.70 | 0.69 | -271.5 | -41.7 | 303.8 | 17.59 |
| MACDominator (MACD 12/26/9 cross, 1h) | 4364 | 1.84 | 33.2 | 1.04 | 0.99 | 0.97 | -66.7 | -10.3 | 89.5 | 15.30 |
| ScalperBotStrategy (EMA7/14 + RSI 70/30, 30m) | 7583 | 3.19 | 24.1 | 1.00 | 0.93 | 0.90 | -275.0 | -42.2 | 285.6 | 16.13 |
| RSI Junior (RSI 30/70, 15m, reverse) | 1452 | 0.61 | 63.2 | 0.84 | 0.82 | 0.81 | -274.6 | -42.2 | 285.0 | 28.98 |
| RSI Rollercoaster (RSI + SMA200 + calm filter, 5m) | 819 | 0.34 | 74.4 | 1.77 | 1.67 | 1.63 | 59.4 | 9.1 | 11.1 | 6.09 |
| Momentum Maestro (SMA20/50, 30m) | 2654 | 1.12 | 35.3 | 1.24 | 1.19 | 1.17 | 249.1 | 38.3 | 102.9 | 15.34 |
| Profit Catcher RSI (long RSI<30 -> >70, 1m) | 12312 | 5.18 | 68.7 | 1.25 | 1.18 | 1.14 | 99.0 | 15.2 | 143.0 | 23.59 |
| 4h 20-bar breakout (stand-in for FC BTC 4H) | 261 | 0.11 | 38.3 | 1.41 | 1.39 | 1.38 | 186.5 | 28.6 | 75.1 | 13.82 |

