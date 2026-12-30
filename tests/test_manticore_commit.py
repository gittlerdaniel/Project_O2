"""Dan, Dec 29 (1.2 hotfix, six late June games): a team with the Manticore at a third of its health or less fully commits,
and Heroes who can kill it don't wait for a teammate who is far away."""
import o2.teamplan as tp
from tests.test_phase4 import gm, level, nav  # noqa: F401
from tests.test_standoff import SNAP, hurt, pit


def named(w, name):
    return next(u for u in w.units.values() if u.kind == "hero" and u.name == name)


def low(gm, nav, share=0.2, foe_y=-120.0):
    w, b, ob, us = hurt(gm, nav, foe_y)
    m = ob["unit"]
    m.hp = share * m.max_hp
    for u in us:
        u.hp = u.max_hp
    return w, b, m, us


def test_nobody_leaves_it_to_chase(gm, nav):
    w, b, m, us = low(gm, nav)
    ivar = named(w, "Ivar")
    ivar.hp, ivar.pos = ivar.max_hp, (m.pos[0], m.pos[1] - 12.0)
    w.update_vision(force=True)
    for u in us:
        b.state[u.uid]["fight"] = {"call": "fight", "kind": "pick", "target": ivar.uid, "ratio": 3.0, "start": u.pos}
        b._decide(u)
    assert [u.name for u in us if u.target != m.uid] == []


def test_only_from_a_third_of_its_health(gm, nav, monkeypatch):
    monkeypatch.setattr(tp, "AHEAD_STAY", False)            # well ahead has its own rule (Dec 30)
    for share, on in ((0.34, False), (0.33, True)):
        w, b, m, us = low(gm, nav, share)
        assert (b.committed("B") is m) is on and b.committed("A") is None


def test_a_clean_kill_is_still_taken(gm, nav):
    w, b, m, us = low(gm, nav)
    thalia, ivar = named(w, "Thalia"), named(w, "Ivar")
    ivar.pos, ivar.hp = (thalia.pos[0], thalia.pos[1] - 5.0), 1.0
    w.update_vision(force=True)
    assert b.commits(thalia) is None
    ivar.hp = ivar.max_hp
    assert b.commits(thalia) is m


def test_low_heroes_stay_unless_it_hits_them_or_an_enemy_is_near(gm, nav):
    w, b, m, us = low(gm, nav)
    seira, tank = named(w, "Seira"), named(w, "Ormund")
    seira.hp, tank.hp = 0.2 * seira.max_hp, 0.2 * tank.max_hp
    assert b.commits(seira) is m and b.commits(tank) is None
    named(w, "Ivar").pos = (m.pos[0], m.pos[1] - 10.0)
    w.update_vision(force=True)
    assert b.commits(seira) is None


def test_a_losing_fight_still_calls_it_off(gm, nav):
    w, b, m, us = low(gm, nav, foe_y=-6.0)
    for u in us:
        u.hp = 0.15 * u.max_hp
    assert b.committed("B") is None


def start(gm, nav, away, secs=12.0):
    """B alone at a full Manticore, Grimstag `away` m behind; did they start it?"""
    w, b = pit(gm, nav, [s for s in SNAP if s[0] == "B"])
    while w.manticore.get("uid") is None:
        w.step()
    m = w.units[w.manticore["uid"]]
    for u in w.units.values():
        if u.kind == "hero":
            level(w, u, 14)
            u.hp, u.pos = u.max_hp, (99.0, 233.0)
    late = named(w, "Grimstag")
    end = w.t + secs
    while w.t < end:
        late.pos = (99.0, 233.0 + away)                      # held there: still on his way
        b.tick()
        w.step()
    return m.hp < m.max_hp, [e for e in w.log if e["e"] == "start_without"]


def test_they_start_without_a_far_teammate(gm, nav, monkeypatch):
    hit, ev = start(gm, nav, 120.0)
    assert hit and ev[0]["late"] == ["Grimstag"]
    monkeypatch.setattr(tp, "NO_WAIT", False)
    assert not start(gm, nav, 120.0)[0]


def test_they_wait_for_one_who_is_seconds_away(gm, nav):
    assert start(gm, nav, 25.0)[1] == []


# Dan, Dec 30 (year1h #1398): well ahead, they finish it early and they start it
def test_two_more_at_the_pit_stay_on_it_at_any_health(gm, nav, monkeypatch):
    w, b, m, us = low(gm, nav, 0.6)
    assert b.committed("B") is m
    w, b, m, us = low(gm, nav, 0.6)
    monkeypatch.setattr(tp, "AHEAD_STAY", False)
    assert b.committed("B") is None


def test_an_even_fight_keeps_the_third(gm, nav):
    w, b, m, us = low(gm, nav, 0.6)
    monkey = [u for u in w.units.values() if u.kind == "hero" and u.team == "A"]
    for u in monkey[:max(1, len(us) - 1)]:
        u.hp, u.pos, u.alive = u.max_hp, (m.pos[0], m.pos[1] - 10.0), True
    w.update_vision(force=True)
    assert len(us) - len(b._at_pit("B", m.pos)) < 2 and b.committed("B") is None


def test_two_enemies_dead_means_go(gm, nav, monkeypatch):
    w, b, m, us = low(gm, nav, 1.0)
    ob = next(o for o in b.objectives() if o["key"] == "manticore")
    monkeypatch.setattr(w, "men_up", lambda team: 2)
    assert b.men_ahead("B", ob, us)
    monkeypatch.setattr(w, "men_up", lambda team: 1)
    assert not b.men_ahead("B", ob, us)
