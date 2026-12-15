"""Jungle downtime (Dan, Dec 15): with its next camp a while off, the jungler hovers a lane, sets up an objective or
resets instead of standing at the camp. Behind O2_JG_DOWNTIME (default off), so the test flips the switch."""
import sys
sys.path.insert(0, "tools")


def test_downtime_hover_is_used_and_off_by_default(monkeypatch):
    import o2.teamplan as TP
    from phase6a import run_laning
    assert TP.JG_DOWNTIME == "0"                     # off unless switched on
    monkeypatch.setattr(TP, "JG_DOWNTIME", "B")
    w, b, _ = run_laning(46, minutes=8, jungle=True)
    dts = [b.stats[uid].get("downtime") for uid, ln in b.lanes.items() if ln == "jungle"]
    assert all(d is not None for d in dts), dts
    assert sum(d["hover"] for d in dts) > 0.0, dts
    assert not any(e["e"] == "gank" and e["t"] < TP.DOWNTIME_FROM for e in w.log)
