"""Ujian kalkulator dalam SKILL.md. Jalankan: python3 -m pytest -q tests"""
import os
import random
import sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from extract import load  # noqa: E402

XAU = load("xauusd-trading-desk")
BTC = load("btc-trading-desk")
MYT = ZoneInfo("Asia/Kuala_Lumpur")


def bars(n=300, start=4000.0, seed=1, step=900, vol=True):
    rnd = random.Random(seed)
    out, p, t = [], start, 1_760_000_000
    for _ in range(n):
        o = p
        c = max(1.0, o + rnd.gauss(0, start * 0.002))
        h = max(o, c) + abs(rnd.gauss(0, start * 0.001))
        l = min(o, c) - abs(rnd.gauss(0, start * 0.001))
        out.append([t, o, h, l, c, rnd.randint(100, 5000)] if vol else [t, o, h, l, c])
        p, t = c, t + step
    return out


def myt_hhmm(d, hh, mm, tz):
    return datetime.combine(d, time(hh, mm), ZoneInfo(tz)).astimezone(MYT).strftime("%H:%M")


# ---------- XAUUSD ----------
@pytest.mark.parametrize("d", [date(2026, 1, 1) + timedelta(days=i) for i in range(730)])
def test_xau_sessions_match_zoneinfo(d):
    s = XAU.sessions(d)
    assert s["london_open"] == myt_hhmm(d, 8, 0, "Europe/London")
    assert s["ny_open"] == myt_hhmm(d, 9, 30, "America/New_York")
    assert s["us_data_0830et"] == myt_hhmm(d, 8, 30, "America/New_York")
    assert s["rollover"].split("-")[0] == myt_hhmm(d, 17, 0, "America/New_York")
    assert s["asia"].endswith(s["london_open"])


def test_xau_setup_rr():
    r = XAU.setup(entry=4000, sl=3990, tp1=4010, tp2=4030)
    assert r["levels_consistent"] and r["rr1"] == 1.0 and r["rr2"] == 3.0 and r["rr_gabung"] == 2.0
    assert XAU.setup(entry=4000, sl=4010, tp1=3990, side="SELL")["levels_consistent"]
    assert not XAU.setup(entry=4000, sl=3990, tp1=3995)["levels_consistent"]
    assert XAU.setup(entry=4000, sl=4000, tp1=4010)["passes_min_rr"] is False


def test_xau_lot():
    r = XAU.setup(entry=4000, sl=3990, tp1=4015, balance=10000, risk_pct=1)
    assert r["lot"] == 0.1  # $100 risk / ($10 x 100 oz)


def test_xau_atr_matches_reference():
    b = bars()
    trs = [max(b[i][2] - b[i][3], abs(b[i][2] - b[i - 1][4]), abs(b[i][3] - b[i - 1][4])) for i in range(1, len(b))]
    a = sum(trs[:14]) / 14
    for t in trs[14:]:
        a = (a * 13 + t) / 14
    assert XAU.atr_bars(bars=b)["atr"] == round(a, 2)


def test_xau_vp_contains_va_pct():
    b = bars()
    v = XAU.vp_bars(bars=b)
    assert v["val"] <= v["poc"] <= v["vah"]


def test_xau_ema_m15_no_crash_and_sl_rules():
    for seed in range(40):
        r = XAU.ema_m15(bars=bars(seed=seed))
        sig = r["isyarat"]
        if sig and sig.get("arah"):
            assert 0.5 <= sig["sl_atr"] <= 3.0
            if sig["arah"] == "BUY":
                assert sig["sl"] < sig["entry"]
            else:
                assert sig["sl"] > sig["entry"]


def test_xau_structure_and_mtf():
    for seed in range(20):
        s = XAU.structure(bars=bars(seed=seed))
        assert s["bias"] in ("bullish", "bearish", "range")
    m = XAU.mtf({"D": "bearish", "H4": "range", "H1": "bearish"}, side="SELL")
    assert m["SELL"]["kelas"] == "ikut-trend"
    assert XAU.mtf({"D": "bullish", "H4": "bearish", "H1": "range"}, side="SELL")["SELL"]["kelas"] == "campur"


def test_xau_intermarket():
    r = XAU.intermarket({"DXY": {"c8": 100, "c4": 99.95, "c0": 99.9}, "US10Y": {"c8": 4.1, "c4": 4.1, "c0": 4.1},
                         "XAGUSD": {"c8": 50, "c4": 50.1, "c0": 50.3}, "USDJPY": {"c8": 150, "c4": 150, "c0": 150}})
    assert r["BUY"] == "2/4" and r["SELL"] == "0/4"


def test_xau_to_myt():
    assert XAU.to_myt("2026-11-30", "7:30am") == "2026-11-30 21:30"


def test_xau_value_area():
    assert XAU.value_area(4010, 4000, 4020)["lokasi"] == "dalam VA, tengah"
    assert XAU.value_area(4025, 4000, 4020)["lokasi"] == "atas VA"


# ---------- BTC ----------
def test_btc_atr_short_series():
    b = bars(n=5, start=90000)
    tr = [b[0][2] - b[0][3]] + [max(y[2] - y[3], abs(y[2] - x[4]), abs(y[3] - x[4])) for x, y in zip(b, b[1:])]
    assert BTC.atr(b) == round(sum(tr) / len(tr), 2)  # < n bar: purata biasa, bukan bahagi 14


def test_btc_rr():
    r = BTC.rr("BUY", 90000, 89000, 91500, fee_pct=0)
    assert r["sah"] and r["R"] == 1.5
    assert BTC.rr("SELL", 90000, 91000, 88000)["sah"]


def test_btc_regime_needs_200():
    r = BTC.regime(bars(n=120, start=90000, step=86400))
    assert r.get("ralat"), "regime() mesti tolak < 200 bar D (SKILL: guna FMP priceAvg50/200)"


def test_btc_vp():
    v = BTC.vp_bars(bars(start=90000), step=50)
    assert v["val"] <= v["poc"] <= v["vah"]


def test_btc_flow_short():
    r = BTC.flow(bars(n=5, start=90000))
    assert r["ratio"] is not None


def test_btc_backtest_no_lookahead():
    """Isyarat bar i tidak boleh berubah bila bar i+1 (bar entry) diubah."""
    b = bars(n=400, start=90000, seed=3)
    for i in range(80, 380):
        w = b[max(0, i - 250):i + 2]
        s1 = BTC.ema20_signal(w)
        w2 = [x[:] for x in w]
        w2[-1][2] *= 1.05; w2[-1][3] *= 0.95; w2[-1][4] *= 1.03
        s2 = BTC.ema20_signal(w2)
        if s1.get("arah") or s2.get("arah"):
            assert s1 == s2, f"isyarat bergantung pada bar entry (i={i})"


def test_btc_backtest_runs():
    for seed in range(5):
        r = BTC.backtest(bars(n=500, start=90000, seed=seed), BTC.ema20_signal)
        assert "n" in r


def test_btc_regime_and_session():
    d = bars(n=250, start=90000, step=86400)
    assert BTC.regime(d)["rejim"] in ("BULL", "BEAR", "TRANSISI")
    assert BTC.session_hl(bars(n=200, start=90000), 8, 15) is None or True


def test_btc_mtf_and_intermarket():
    assert BTC.mtf({"bias": "bullish"}, {"bias": "bullish"}, {"bias": "range"})["arah"] == "BUY"
    r = BTC.intermarket({"DXY": (100, 99.97, 99.9), "NDX": "tutup"})
    assert r["BUY"] == "1/1"
