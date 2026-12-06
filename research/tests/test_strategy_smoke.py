"""Mechanical checks of TLPropBot on synthetic data: does every trade obey the
prop rules? (Says nothing about profitability.)"""
import datetime as dt

import pytest

from harness_core import resample, run_bot, synthetic_bars


@pytest.fixture(scope="module")
def bars5():
    return synthetic_bars(days=150, seed=11)


def check_rules(strat, label, max_per_day=3):
    recs = strat.trade_records
    assert recs, label + ": expected some trades on synthetic data"
    g = strat.guard
    assert g.firm_breach is None, g.firm_breach
    per_day = {}
    for r in recs:
        ny_in, ny_out = r["entry_time_ny"], r["exit_time_ny"]
        assert ny_in is not None and r["stop"] is not None
        assert r["held_min"] >= 2.0, (label, r)                       # min hold
        assert ny_in.weekday() < 5
        t_in = ny_in.hour * 60 + ny_in.minute
        first = 9 * 60 + 35 if label.startswith("ORB") else 9 * 60 + 45
        assert first <= t_in <= 15 * 60 + 15, (label, r)              # entry window (+1 bar)
        t_out = ny_out.hour * 60 + ny_out.minute
        assert t_out <= 16 * 60, (label, r)                           # flat by session end
        assert not (ny_in.weekday() == 4 and t_in >= 14 * 60), r      # Friday last 3h
        assert r["lots"] <= strat.cfg["MAX_LOT"] + 1e-9
        risk = abs(r["entry"] - r.get("initial_stop", r["stop"])) * r["lots"] * 10.0
        assert risk <= strat.cfg["RISK_PER_TRADE_PCT"] * strat.cfg["INITIAL_BALANCE"] / 100.0 * 1.05 + 1e-9, (label, r)   # (+gap at fill)
        per_day[r["day"]] = per_day.get(r["day"], 0) + 1
    assert max(per_day.values()) <= max_per_day
    assert g.worst_day_pct > -4.0
    return recs


def test_rsi2_15m(bars5):
    strat = run_bot(resample(bars5, 15), 15, {"STRATEGY": "RSI2"})
    recs = check_rules(strat, "RSI2")
    reasons = set(r["reason"] for r in recs)
    assert reasons <= {"EMA_EXIT", "RSI_EXIT", "TIME_STOP", "STOP", "SESSION_END",
                       "DAILY_STOP", "TOTAL_STOP", "TARGET_LOCK", "NEWS_FLATTEN", "WEEKEND"}


def test_rsi2_1h_with_slow_trend(bars5):
    strat = run_bot(resample(bars5, 60), 60, {"STRATEGY": "RSI2", "USE_SLOW_TREND": True,
                                               "SLOW_TREND_EMA": 200, "TREND_EMA": 50})
    if strat.trade_records:
        check_rules(strat, "RSI2-1H")


@pytest.mark.parametrize("extra", [{}, {"ORB_STOP_MODE": "atr"}, {"ORB_TARGET_R": 2.0},
                                   {"RANDOM_DIRECTION": True}])
def test_orb_5m(bars5, extra):
    s = {"STRATEGY": "ORB"}
    s.update(extra)
    strat = run_bot(bars5, 5, s)
    recs = check_rules(strat, "ORB " + str(extra))
    assert len(set(r["day"] for r in recs)) == len(recs)              # one trade per day


def test_orb_random_is_seeded(bars5):
    a = run_bot(bars5, 5, {"STRATEGY": "ORB", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    b = run_bot(bars5, 5, {"STRATEGY": "ORB", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    c = run_bot(bars5, 5, {"STRATEGY": "ORB", "RANDOM_DIRECTION": True, "RANDOM_SEED": 4})
    da = [r["direction"] for r in a.trade_records]
    assert da == [r["direction"] for r in b.trade_records]
    assert da != [r["direction"] for r in c.trade_records]


def test_news_blackout_blocks_entries(bars5):
    base = run_bot(bars5, 5, {"STRATEGY": "ORB"})
    first = base.trade_records[0]["entry_time_ny"]
    news = [first.strftime("%Y-%m-%d %H:%M")]
    blocked = run_bot(bars5, 5, {"STRATEGY": "ORB"}, news=news)
    ev = dt.datetime.strptime(news[0], "%Y-%m-%d %H:%M")
    for r in blocked.trade_records:
        assert not (ev - dt.timedelta(minutes=20) <= r["entry_time_ny"] <= ev + dt.timedelta(minutes=10))


def test_daily_stop_with_huge_risk(bars5):
    # 2% per trade and 3 entries/day: the internal 2.5% daily stop must hold
    strat = run_bot(resample(bars5, 15), 15, {"STRATEGY": "RSI2", "RISK_PER_TRADE_PCT": 2.0,
                                               "MAX_LOT": 5.0})
    assert strat.guard.firm_breach is None
    assert strat.guard.worst_day_pct > -4.0


def test_target_lock_stops_trading(bars5):
    strat = run_bot(bars5, 5, {"STRATEGY": "ORB", "USE_TARGET_LOCK": True, "STEP_TARGET_PCT": 0.5,
                               "TARGET_BUFFER_PCT": 0.0})
    g = strat.guard
    if not g.target_locked:
        pytest.skip("synthetic run never reached +0.5%")
    lock_eq = g.target_level
    # after the lock no new trade may start
    eq = 5000.0
    locked_at = None
    for r in strat.trade_records:
        if locked_at is not None:
            assert r["entry_time_ny"] < locked_at
        eq += r["pnl"]
        if eq >= lock_eq and locked_at is None:
            locked_at = r["exit_time_ny"]


@pytest.mark.parametrize("minutes,extra", [(15, {}), (60, {}), (15, {"SR_TREND_FILTER": True}),
                                           (15, {"RANDOM_DIRECTION": True})])
def test_sr(bars5, minutes, extra):
    s = {"STRATEGY": "SR"}
    s.update(extra)
    strat = run_bot(resample(bars5, minutes), minutes, s)
    recs = check_rules(strat, "SR " + str(extra))
    reasons = set(r["reason"] for r in recs)
    assert reasons <= {"STOP", "TARGET", "TARGET_PASSED", "SESSION_END", "DAILY_STOP", "TOTAL_STOP",
                       "TARGET_LOCK", "NEWS_FLATTEN", "WEEKEND"}, reasons


def test_sr_random_is_seeded(bars5):
    d = resample(bars5, 15)
    a = run_bot(d, 15, {"STRATEGY": "SR", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    b = run_bot(d, 15, {"STRATEGY": "SR", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    assert [r["direction"] for r in a.trade_records] == [r["direction"] for r in b.trade_records]


def test_sr_with_minute_execution(bars5):
    # same harness mode as the research runs: signals on 15m, orders on 1m
    from harness_core import synthetic_bars
    one = synthetic_bars(days=40, seed=11, minutes=1)
    strat = run_bot(resample(one, 15), 15, {"STRATEGY": "SR"}, exec_df=one)
    if strat.trade_records:
        check_rules(strat, "SR-1m")


@pytest.fixture(scope="module")
def bars1():
    return synthetic_bars(days=30, seed=5, minutes=1)


def test_scalp_1m(bars1):
    strat = run_bot(bars1, 1, {"STRATEGY": "SCALP", "INITIAL_BALANCE": 5000.0})
    recs = check_rules(strat, "SCALP", max_per_day=10)
    assert len(recs) > 10
    days = {}
    for r in recs:
        days[r["day"]] = days.get(r["day"], 0) + 1
        assert r["reason"] in {"STOP", "TARGET", "TARGET_PASSED", "TIME_STOP", "SESSION_END",
                               "DAILY_STOP", "TOTAL_STOP", "TARGET_LOCK", "NEWS_FLATTEN", "WEEKEND"}
        if r["reason"] == "TIME_STOP":
            assert r["held_min"] <= 15 + 2
    assert max(days.values()) <= 10                       # SCALP_MAX_ENTRIES_PER_DAY
    # 0.25% risk: never more than $12.50 planned risk (plus stop slippage)
    assert min(r["pnl"] for r in recs) > -12.5 * 2


def test_scalp_cooldown(bars1):
    strat = run_bot(bars1, 1, {"STRATEGY": "SCALP", "SCALP_COOLDOWN_MIN": 5})
    recs = strat.trade_records
    for a, b in zip(recs, recs[1:]):
        if a["day"] == b["day"]:
            gap = (b["entry_time_ny"] - a["exit_time_ny"]).total_seconds() / 60.0
            assert gap >= 5 - 1e-9, (a, b)


def test_scalp_random_is_seeded(bars1):
    a = run_bot(bars1, 1, {"STRATEGY": "SCALP", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    b = run_bot(bars1, 1, {"STRATEGY": "SCALP", "RANDOM_DIRECTION": True, "RANDOM_SEED": 3})
    assert [r["direction"] for r in a.trade_records] == [r["direction"] for r in b.trade_records]


def test_every_setting_is_read_from_studio_params():
    # Studio blocks getattr, so __init__ lists each parameter by hand.
    # This fails if a new setting is added to SETTINGS but not to that list.
    import os
    import tl_prop_bot as tb
    src = open(os.path.join(os.path.dirname(tb.__file__), "tl_prop_bot.py")).read()
    for k, v in tb.SETTINGS.items():
        if not isinstance(v, list):
            assert 'cfg["{0}"] = p.{0}\n'.format(k) in src, k
    for bad in ("getattr(", "setattr(", "hasattr(", "eval(", "exec(", '"""'):
        assert bad not in src, bad


def test_studio_params_override_settings():
    from harness_core import synthetic_bars
    one = synthetic_bars(days=10, seed=3, minutes=1)
    strat = run_bot(resample(one, 5), 5, {"STRATEGY": "ORB", "RISK_PER_TRADE_PCT": 0.2, "PAUSE_DAYS": 3})
    assert strat.cfg["RISK_PER_TRADE_PCT"] == 0.2 and strat.cfg["PAUSE_DAYS"] == 3
    assert strat.guard.s["RISK_PER_TRADE_PCT"] == 0.2


@pytest.fixture(scope="module")
def bars1_long():
    return synthetic_bars(days=45, seed=8, minutes=1)


def test_noise_5m(bars1_long):
    strat = run_bot(resample(bars1_long, 5), 5, {"STRATEGY": "NOISE"}, exec_df=bars1_long)
    recs = strat.trade_records
    if recs:                                   # synthetic data may or may not leave the noise area
        check_rules(strat, "NOISE")
        for r in recs:
            m = r["entry_time_ny"].minute
            assert m in (0, 1, 30, 31), r      # decisions only at :00 / :30 (fill on the next 1m bar)
            assert r["reason"] in {"STOP", "NOISE_EXIT", "SESSION_END", "DAILY_STOP", "TOTAL_STOP",
                                   "TARGET_LOCK", "NEWS_FLATTEN", "WEEKEND", "STOP_IN_FILL_BAR"}


def test_noise_bands_need_history(bars1_long):
    # no trades before NOISE_LOOKBACK_DAYS full sessions exist
    strat = run_bot(resample(bars1_long, 5), 5, {"STRATEGY": "NOISE", "NOISE_LOOKBACK_DAYS": 40},
                    exec_df=bars1_long)
    days = sorted(set(r["entry_time_ny"].date() for r in strat.trade_records))
    first = sorted(set(t.date() for t in bars1_long.index))
    assert not days or days[0] > first[35]


def test_vwapmr_1m(bars1):
    strat = run_bot(bars1, 1, {"STRATEGY": "VWAPMR", "INITIAL_BALANCE": 5000.0})
    recs = check_rules(strat, "VWAPMR", max_per_day=10)
    for r in recs:
        assert r["reason"] in {"STOP", "TARGET", "TARGET_PASSED", "TIME_STOP", "SESSION_END",
                               "DAILY_STOP", "TOTAL_STOP", "TARGET_LOCK", "NEWS_FLATTEN", "WEEKEND"}
        if r["reason"] == "TIME_STOP":
            assert r["held_min"] <= 30 + 2
        assert abs(r["entry"] - r["initial_stop"]) * r["lots"] * 10.0 <= 12.5 * 1.05 + 1e-9


def test_orb_on_wrong_timeframe_refuses_to_trade(bars5):
    # Studio run on a 15-minute chart used to crash in __init__ ("no attribute ny_now")
    strat = run_bot(resample(bars5, 15), 15, {"STRATEGY": "ORB"})
    assert strat.config_error is not None and "ORB needs bars" in strat.config_error
    assert strat.trade_records == []
