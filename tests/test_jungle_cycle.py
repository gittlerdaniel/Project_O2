"""Dan, Dec 21: the jungle cycle - clear 2-3 camps, then make a play (a gank trip every 2-3 minutes in the laning
phase), and never stand waiting for camps (his Dec 12 and Dec 15 rules)."""
import pytest

from tools.phase6a import run_laning


@pytest.fixture(scope="module")
def game():
    return run_laning(seed=0, minutes=9.0, jungle=True)


def junglers(w, b):
    return [h for h in w.units.values() if h.kind == "hero" and b.lanes.get(h.uid) == "jungle"]


def test_every_jungler_makes_gank_trips(game):
    w, b, _ = game
    js = junglers(w, b)
    assert len(js) == 2
    for j in js:
        assert b.stats[j.uid].get("trips", 0) >= 2, j.name          # 2:30 to 9:00 at one every 2-3 min (or sooner)
    trips = [e for e in w.log if e.get("e") == "gank_trip"]
    assert min(e["t"] for e in trips) >= 150.0                        # not before the first full clear


def test_junglers_do_not_stand_waiting(game):
    w, b, _ = game
    for j in junglers(w, b):
        assert b.stats[j.uid].get("jg_idle", 0.0) <= 45.0, j.name     # idle away from base after the first clear


def test_switch_off_is_the_old_jungle(monkeypatch):
    import o2.teamplan as tp
    monkeypatch.setattr(tp, "JG_CYCLE", False)
    w, b, _ = run_laning(seed=0, minutes=4.0, jungle=True)
    assert not [e for e in w.log if e.get("e") == "gank_trip"]


def test_trips_and_fight_roams_run_through_the_mid_game():
    """Dan, Dec 22: the cycle runs 0-25 min, and from 14:00 the jungler roams to fights."""
    import o2.fights as fi
    import o2.teamplan as tp
    assert tp.TRIP_UNTIL == 25 * 60.0
    assert fi.JG_MID_ROAM


def test_every_jungler_has_a_move_for_camps():
    """Dan, Dec 30 (1.3): Yago, Torvar and Ivar only basic-attacked camps."""
    import inspect
    import json
    from o2 import jobs, kits_o2, teamplan
    src = inspect.getsource(teamplan.TeamPlan._camp_casts) if hasattr(teamplan, "TeamPlan") else open(teamplan.__file__).read()
    src += open(jobs.__file__).read().split('if u.mode == "camp"', 1)[1][:2600]
    heroes = json.load(open("data/dragnarok_heroes.json"))["heroes"]
    kits = next(v for v in vars(kits_o2).values() if isinstance(v, dict) and isinstance(v.get("Yago"), list)
                and isinstance(v["Yago"][0], dict))
    for h, x in heroes.items():
        if "Jungle" in x["positions"]:
            assert any(f'"{a["kind"]}"' in src for a in kits[h]), h
