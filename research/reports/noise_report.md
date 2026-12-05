# NOISE research report

Generated 2026-12-05 11:48 from 5094353 1-minute bars, 2010-11-14 23:02:00 to 2026-11-13 21:14:00 UTC. In-sample before 2022-01-25 NY, out-of-sample after. 14 backtests in 1502 s. Costs: 2.5 points round trip at NAS100 30,000 (scaled with price); 1.5x = 3.75 points. Each calendar year is a fresh $5,000 account.

Strategy: 5-minute bars. Noise area = average absolute move from the open at each time of day over the last 14 days, around max/min(open, previous close). Decisions at :00 and :30 only: long above the upper band and VWAP, short below the lower band and VWAP. Stop trails at max(upper band, VWAP) (min for shorts), at least 0.10% of price at entry; all closed at 16:00. Risk 0.35% ($17.50) per trade, at most 3 entries a day. RANDOM baseline: same moments, random side, fixed stop, exit at close - compare it with the 'no trailing' row.

Settings were fixed in advance (from the source / common practice); nothing was tuned on this data.

## Out-of-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NOISE NO COSTS | 1154 | 30.8 | 2.61 | -0.84 | 0.224 | 1.32 | 50.32 | 7.31 | 1.01 | 13 |
| NOISE 1.0x | 1154 | 29.5 | 2.67 | -0.88 | 0.165 | 1.20 | 33.79 | 9.93 | 1.07 | 13 |
| NOISE no trailing (fixed stop, exit at close) 1.0x | 982 | 26.7 | 3.59 | -1.04 | 0.192 | 1.14 | 24.12 | 8.17 | 1.16 | 18 |
| NOISE 1.5x | 1154 | 29.1 | 2.68 | -0.91 | 0.135 | 1.15 | 26.62 | 10.18 | 1.11 | 13 |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 982 | 26.7 | 3.57 | -1.08 | 0.163 | 1.10 | 17.82 | 12.03 | 1.20 | 18 |
| NOISE RANDOM seed1 1.0x | 1106 | 26.8 | 3.00 | -1.03 | 0.051 | 1.11 | 20.51 | 22.06 | 1.16 | 18 |
| NOISE RANDOM seed2 1.0x | 1125 | 23.3 | 3.09 | -1.03 | -0.068 | 0.87 | -24.68 | 29.25 | 1.13 | 18 |
| NOISE RANDOM seed3 1.0x | 1099 | 24.5 | 2.90 | -1.02 | -0.063 | 1.00 | 0.53 | 18.54 | 1.15 | 21 |

## In-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NOISE NO COSTS | 2788 | 31.9 | 2.41 | -0.81 | 0.214 | 1.42 | 149.90 | 9.09 | 1.03 | 34 |
| NOISE 1.0x | 2788 | 30.8 | 2.43 | -0.86 | 0.150 | 1.28 | 108.69 | 11.53 | 1.10 | 34 |
| NOISE no trailing (fixed stop, exit at close) 1.0x | 2319 | 26.9 | 3.58 | -1.04 | 0.199 | 1.29 | 116.13 | 10.36 | 1.19 | 20 |
| NOISE 1.5x | 2788 | 29.8 | 2.48 | -0.88 | 0.118 | 1.22 | 87.47 | 16.90 | 1.14 | 34 |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 2319 | 26.8 | 3.57 | -1.08 | 0.168 | 1.24 | 100.22 | 11.13 | 1.23 | 20 |
| NOISE RANDOM seed1 1.0x | 2692 | 26.0 | 3.16 | -1.03 | 0.062 | 1.07 | 33.12 | 16.82 | 1.16 | 23 |
| NOISE RANDOM seed2 1.0x | 2680 | 27.0 | 3.08 | -1.03 | 0.080 | 1.14 | 64.61 | 24.08 | 1.16 | 21 |
| NOISE RANDOM seed3 1.0x | 2708 | 27.0 | 3.03 | -1.02 | 0.069 | 1.15 | 69.63 | 18.26 | 1.14 | 20 |

## Monte Carlo (out-of-sample, 1.5x costs, 10000 runs, Step 1 target 8%)

| Config | Pass % | Firm breach % | Bot -7% stop % | Unfinished % | Median days to pass | Verdict |
|---|---:|---:|---:|---:|---:|---|
| NOISE 1.5x | 67.5 | 0.0 | 31.3 | 1.2 | 140 | NOT READY: PF 1.15 < 1.25; max DD 10.18% > 6.0% |
| NOISE no trailing (fixed stop, exit at close) 1.5x | 64.0 | 0.0 | 34.4 | 1.6 | 158 | NOT READY: PF 1.10 < 1.25; max DD 12.03% > 6.0% |

## Real signal vs random direction (1x costs; real = 'NOISE no trailing (fixed stop, exit at close) 1.0x')

- Out-of-sample: real +0.192 R over 982 trades; random +0.051, -0.068, -0.063 (mean -0.027); real beats 3 of 3.
- In-sample: real +0.199 R over 2319 trades; random +0.062, +0.080, +0.069 (mean +0.070); real beats 3 of 3.

## Robustness: parameters +-20% (IN-SAMPLE, 1x costs)

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BASE (defaults) | 2788 | 30.8 | 2.43 | -0.86 | 0.150 | 1.28 | 108.69 | 11.53 | 1.10 | 34 |
| NOISE_LOOKBACK_DAYS 14 -> 11 | 2854 | 30.3 | 2.39 | -0.86 | 0.125 | 1.24 | 94.90 | 16.98 | 1.15 | 35 |
| NOISE_LOOKBACK_DAYS 14 -> 17 | 2739 | 30.3 | 2.47 | -0.86 | 0.150 | 1.25 | 94.18 | 10.30 | 1.14 | 17 |
| NOISE_BAND_MULT 1.0 -> 0.8 | 3339 | 29.4 | 2.48 | -0.86 | 0.119 | 1.22 | 100.54 | 10.77 | 1.14 | 24 |
| NOISE_BAND_MULT 1.0 -> 1.2 | 2320 | 31.7 | 2.42 | -0.86 | 0.179 | 1.37 | 115.93 | 6.72 | 1.11 | 30 |
| NOISE_MIN_STOP_PCT 0.1 -> 0.08 | 2821 | 29.4 | 2.69 | -0.91 | 0.150 | 1.28 | 108.84 | 10.39 | 1.12 | 34 |
| NOISE_MIN_STOP_PCT 0.1 -> 0.12 | 2761 | 31.7 | 2.24 | -0.83 | 0.145 | 1.29 | 110.43 | 10.15 | 1.12 | 34 |

## Exit reasons and trades per day (full period, 1x costs)

- **NOISE NO COSTS**: 3942 trades on 2193 days (1.8 per trading day); NOISE_EXIT 221, SESSION_END 599, STOP 2983, STOP_IN_FILL_BAR 139; median hold 31 min; 139 adjusted for stop-in-fill-bar
- **NOISE 1.0x**: 3942 trades on 2193 days (1.8 per trading day); NOISE_EXIT 221, SESSION_END 599, STOP 2983, STOP_IN_FILL_BAR 139; median hold 31 min; 139 adjusted for stop-in-fill-bar

## Acceptance (OOS, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, MC breach < 15%)

- NOISE 1.5x: **NOT READY: PF 1.15 < 1.25; max DD 10.18% > 6.0%**
- NOISE no trailing (fixed stop, exit at close) 1.5x: **NOT READY: PF 1.10 < 1.25; max DD 12.03% > 6.0%**
