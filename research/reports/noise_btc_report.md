# NOISE research report (BTC)

Generated 2026-12-05 13:46 from 4882879 1-minute bars, 2017-08-17 04:01:00 to 2026-12-05 00:00:00 UTC. In-sample before 2024-02-19 NY, out-of-sample after. 14 backtests in 3206 s. Market: BTCUSD (Binance BTCUSDT 1-minute data). 1 lot = 1 BTC, 1:2 leverage, 30% margin cap (at most about $3,000 of BTC on $5,000). Day = 00:00-24:00 UTC, entries 00:15-23:00, all closed 23:55; no new trades Friday afternoon to Monday morning (weekend rules). Costs: 0.04% of price round trip; 1.5x = 0.06%. Each calendar year is a fresh $5,000 account.

Strategy: 5-minute bars. Noise area = average absolute move from the open at each time of day over the last 14 days, around max/min(open, previous close). Decisions at :00 and :30 only: long above the upper band and VWAP, short below the lower band and VWAP. Stop trails at max(upper band, VWAP) (min for shorts), at least 0.10% of price at entry; all closed at 16:00. Risk 0.35% ($17.50) per trade, at most 3 entries a day. RANDOM baseline: same moments, random side, fixed stop, exit at close - compare it with the 'no trailing' row. (Times above are New York; on BTC the day is the UTC day.)

Settings were fixed in advance (from the source / common practice); nothing was tuned on this data.

## Out-of-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NOISE NO COSTS | 1729 | 24.2 | 3.42 | -0.86 | 0.173 | 1.27 | 30.32 | 9.81 | 0.63 | 22 |
| NOISE 1.0x | 1729 | 21.2 | 3.65 | -1.09 | -0.081 | 0.99 | -1.75 | 20.63 | 0.62 | 25 |
| NOISE no trailing (fixed stop, exit at close) 1.0x | 1506 | 12.9 | 7.89 | -1.25 | -0.070 | 1.02 | 2.65 | 24.61 | 0.83 | 51 |
| NOISE 1.5x | 1729 | 19.6 | 3.84 | -1.19 | -0.208 | 0.88 | -17.00 | 34.14 | 0.65 | 25 |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 1506 | 12.8 | 7.84 | -1.38 | -0.199 | 0.93 | -10.70 | 32.75 | 0.87 | 51 |
| NOISE RANDOM seed1 1.0x | 1562 | 15.4 | 6.13 | -1.23 | -0.094 | 0.99 | -1.23 | 17.98 | 0.81 | 35 |
| NOISE RANDOM seed2 1.0x | 1557 | 14.9 | 7.17 | -1.23 | 0.023 | 1.07 | 11.18 | 16.68 | 0.93 | 41 |
| NOISE RANDOM seed3 1.0x | 1562 | 15.1 | 5.97 | -1.23 | -0.138 | 0.99 | -1.59 | 24.15 | 0.94 | 29 |

## In-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NOISE NO COSTS | 3573 | 21.6 | 3.48 | -0.86 | 0.076 | 1.20 | 55.77 | 14.16 | 0.84 | 28 |
| NOISE 1.0x | 3576 | 19.4 | 3.70 | -1.07 | -0.141 | 0.98 | -7.56 | 25.73 | 0.86 | 28 |
| NOISE no trailing (fixed stop, exit at close) 1.0x | 3168 | 12.9 | 8.44 | -1.21 | 0.036 | 1.05 | 16.75 | 21.46 | 1.21 | 38 |
| NOISE 1.5x | 3576 | 18.0 | 3.90 | -1.16 | -0.250 | 0.90 | -34.82 | 41.11 | 0.89 | 28 |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 3167 | 12.8 | 8.49 | -1.33 | -0.073 | 0.98 | -5.55 | 25.73 | 1.25 | 38 |
| NOISE RANDOM seed1 1.0x | 3277 | 16.0 | 5.48 | -1.19 | -0.122 | 1.00 | -0.72 | 29.37 | 1.05 | 25 |
| NOISE RANDOM seed2 1.0x | 3283 | 15.7 | 6.37 | -1.19 | -0.002 | 0.99 | -3.24 | 23.20 | 1.25 | 43 |
| NOISE RANDOM seed3 1.0x | 3280 | 16.2 | 6.11 | -1.18 | -0.001 | 1.08 | 28.88 | 28.96 | 1.05 | 34 |

## Monte Carlo (out-of-sample, 1.5x costs, 10000 runs, Step 1 target 8%)

| Config | Pass % | Firm breach % | Bot -7% stop % | Unfinished % | Median days to pass | Verdict |
|---|---:|---:|---:|---:|---:|---|
| NOISE 1.5x | 15.2 | 0.0 | 83.8 | 1.1 | 145 | NOT READY: PF 0.88 < 1.25; max DD 34.14% > 6.0% |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 28.7 | 0.0 | 70.5 | 0.8 | 129 | NOT READY: PF 0.93 < 1.25; max DD 32.75% > 6.0% |

## Real signal vs random direction (1x costs; real = 'NOISE no trailing (fixed stop, exit at close) 1.0x')

- Out-of-sample: real -0.070 R over 1506 trades; random -0.094, +0.023, -0.138 (mean -0.070); real beats 2 of 3.
- In-sample: real +0.036 R over 3168 trades; random -0.122, -0.002, -0.001 (mean -0.042); real beats 3 of 3.

## Robustness: parameters +-20% (IN-SAMPLE, 1x costs)

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BASE (defaults) | 3576 | 19.4 | 3.70 | -1.07 | -0.141 | 0.98 | -7.56 | 25.73 | 0.86 | 28 |
| NOISE_LOOKBACK_DAYS 14 -> 11 | 3680 | 19.2 | 3.59 | -1.07 | -0.175 | 0.95 | -15.72 | 32.20 | 0.98 | 34 |
| NOISE_LOOKBACK_DAYS 14 -> 17 | 3520 | 18.6 | 3.81 | -1.07 | -0.163 | 0.99 | -3.36 | 22.60 | 0.86 | 27 |
| NOISE_BAND_MULT 1.0 -> 0.8 | 4029 | 18.7 | 3.95 | -1.08 | -0.135 | 0.95 | -18.07 | 33.13 | 0.85 | 32 |
| NOISE_BAND_MULT 1.0 -> 1.2 | 3158 | 19.8 | 5.17 | -1.08 | 0.161 | 0.98 | -7.00 | 19.86 | 0.97 | 26 |
| NOISE_MIN_STOP_PCT 0.1 -> 0.08 | 3581 | 19.0 | 4.01 | -1.13 | -0.158 | 0.98 | -6.51 | 23.67 | 0.86 | 28 |
| NOISE_MIN_STOP_PCT 0.1 -> 0.12 | 3569 | 19.8 | 3.49 | -1.03 | -0.132 | 0.97 | -9.87 | 28.18 | 0.86 | 28 |

## Exit reasons and trades per day (full period, 1x costs)

- **NOISE NO COSTS**: 5302 trades on 2054 days (2.6 per trading day); DAILY_STOP 1, NOISE_EXIT 178, SESSION_END 530, STOP 4180, STOP_IN_FILL_BAR 369, WEEKEND 44; median hold 29 min; 369 adjusted for stop-in-fill-bar
- **NOISE 1.0x**: 5305 trades on 2054 days (2.6 per trading day); NOISE_EXIT 178, SESSION_END 531, STOP 4183, STOP_IN_FILL_BAR 369, WEEKEND 44; median hold 29 min; 369 adjusted for stop-in-fill-bar

## Acceptance (OOS, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, MC breach < 15%)

- NOISE 1.5x: **NOT READY: PF 0.88 < 1.25; max DD 34.14% > 6.0%**
- NOISE no trailing (fixed stop, exit at close) 1.5x: **NOT READY: PF 0.93 < 1.25; max DD 32.75% > 6.0%**
## Position size

Planned risk per trade (1x costs, full period): median $3.78, average $6.26 (target 0.35% of $5,000 = $17.50). Lower than target means the margin cap or the minimum lot limited the position.

