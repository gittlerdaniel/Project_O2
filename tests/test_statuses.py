"""Phase 1 shared statuses (Ability Build Plan, Dan Dec 13): silence, nearsight, grounding, taunt, attack speed slow,
can't die, full dispel, cooldown resets on takedowns. Built before the Heroes who use them."""
import math

import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero, run


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def put(w, v, kind, value, dur, src, extra=None):
    w.cc(v, kind, value, dur, src, extra)
    w._apply_cc()


def test_silence_blocks_casts_not_attacks_or_items(gm, nav):
    w = arena(gm, nav)
    k = hero(w, "A", "Captain", (100.0, 220.0), tiers=(1, 1, 1, 0))
    e = hero(w, "B", "Diplomat", (105.0, 220.0))
    put(w, k, "silence", 1, 2.0, e)
    assert not w.order_cast(k.uid, 0, point=(110.0, 220.0)) and w.log[-1]["why"] == "silenced"
    assert w.can_attack(k) and w.can_move(k)
    run(w, 2.1)
    assert w.order_cast(k.uid, 0, point=(110.0, 220.0))


def test_silence_interrupts_a_cast_and_a_channel(gm, nav):
    w = arena(gm, nav)
    o = hero(w, "A", "Firefighter", (100.0, 220.0), tiers=(1, 1, 1, 0))
    e = hero(w, "B", "Diplomat", (106.0, 220.0))
    assert w.order_cast(o.uid, 2, point=(106.0, 220.0))           # Smoke Eater: a channel
    run(w, 0.3)
    assert o.channel is not None or o.cast is not None
    put(w, o, "silence", 1, 1.0, e)
    assert o.channel is None and o.cast is None


def test_grounding_blocks_movement_abilities_and_blink(gm, nav):
    w = arena(gm, nav)
    m = hero(w, "A", "Mara", (100.0, 220.0), tiers=(1, 1, 1, 0))
    m.souls = 10 ** 5
    assert w.buy(m.uid, "Blink", anywhere=True)
    e = hero(w, "B", "Diplomat", (106.0, 220.0))
    put(w, m, "ground", 1, 2.0, e)
    assert not w.order_cast(m.uid, 2, point=(95.0, 220.0)) and w.log[-1]["why"] == "grounded"   # Slip Roll
    assert not w.order_item(m.uid, "Blink", (95.0, 220.0))
    assert w.can_move(m)                                          # still walks
    assert w.order_cast(m.uid, 0, point=(106.0, 220.0))           # other casts still work


def test_nearsight_limits_sight_and_targets(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Allegro", (100.0, 220.0), tiers=(1, 1, 1, 0))
    e = hero(w, "B", "Diplomat", (114.0, 220.0))                      # beyond Allegro's 10.5 m range, inside 16 m Heckle
    put(w, a, "nearsight", 1, 3.0, e)
    assert not w.order_cast(a.uid, 0, target=e.uid) and w.log[-1]["why"] == "nearsighted"
    w.update_vision(force=True)
    assert not w.sees("A", e)                                     # Allegro is team A's only eye
    e.pos = (108.0, 220.0)
    w.update_vision(force=True)
    assert w.sees("A", e) and w.order_cast(a.uid, 0, target=e.uid)


def test_taunt_forces_attacks_on_the_taunter_and_blocks_casts(gm, nav):
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (100.0, 220.0), tiers=(1, 1, 1, 0))
    g = hero(w, "B", "Warden", (120.0, 220.0))                       # beyond her 11.5 m range
    other = hero(w, "B", "Captain", (102.0, 224.0))
    w.order_attack(z.uid, other.uid)
    put(w, z, "taunt", 1, 2.0, g)
    assert not w.order_cast(z.uid, 0) and w.log[-1]["why"] == "taunted"
    assert w.order_move(z.uid, (90.0, 220.0)) is False
    w.step()
    assert z.mode == "attack" and z.target == g.uid
    d0 = abs(z.pos[0] - g.pos[0])
    run(w, 0.5)
    assert abs(z.pos[0] - g.pos[0]) < d0                           # walks to the taunter
    run(w, 1.6)
    assert w.taunter(z) is None and w.order_cast(z.uid, 0)


def test_attack_speed_slow_strongest_only(gm, nav):
    w = arena(gm, nav)
    z = hero(w, "A", "Diplomat", (100.0, 220.0))
    e = hero(w, "B", "Captain", (106.0, 220.0))
    base = w.eff_attack_speed(z)
    put(w, z, "as_slow", 0.40, 3.0, e)
    put(w, z, "as_slow", 0.20, 3.0, e)
    assert math.isclose(w.eff_attack_speed(z), base * 0.60)


def test_cant_die_holds_at_one_health(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (100.0, 220.0))
    w.add_status(u, "no_die", 1, 2.0, u)
    w.deal(None, u, 10 ** 5, "pure")
    w._resolve({})
    assert u.alive and u.hp == 1.0
    run(w, 2.1)
    w.deal(None, u, 10 ** 5, "pure")
    w._resolve({})
    assert not u.alive


def test_full_dispel_removes_non_ultimate_enemy_debuffs(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (100.0, 220.0))
    e = hero(w, "B", "Diplomat", (106.0, 220.0))
    mate = hero(w, "A", "Captain", (96.0, 220.0))
    put(w, u, "stun", 1, 3.0, e)
    put(w, u, "slow", 0.3, 3.0, e)
    put(w, u, "shred", 0.1, 3.0, e, {"type": "ad"})
    put(w, u, "silence", 1, 3.0, e, {"ult": True})               # from an ultimate: stays
    put(w, u, "slow", 0.2, 3.0, mate)                              # put on by an ally: not an enemy debuff
    u.dots = [{"src": e.uid, "dps": 10, "ad": 0, "type": "ad", "name": "x", "until": w.t + 3}]
    w.full_dispel(u)
    assert not w.stunned(u) and not w._has(u, "shred") and not u.dots
    assert w.silenced(u) and [s[0] for s in w._st(u, "slow")] == [0.2]


def test_ultimate_debuffs_are_tagged(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Warden", (100.0, 220.0))
    e = hero(w, "B", "Diplomat", (106.0, 220.0))
    w._ult_ctx = True
    put(w, u, "root", 1, 2.0, e)
    w._ult_ctx = False
    put(w, u, "stun", 1, 2.0, e)
    assert w._st(u, "root")[0][3].get("ult") and not w._st(u, "stun")[0][3].get("ult")


def test_cooldown_resets_on_takedowns(gm, nav):
    w = arena(gm, nav)
    a = hero(w, "A", "Diplomat", (100.0, 220.0), tiers=(1, 1, 1, 0))
    v = hero(w, "B", "Warden", (104.0, 220.0))
    a.kit = [dict(a.kit[0], takedown_reset=(5, 5, 5, 5))] + a.kit[1:]       # test only: a 5 s window, like Ivar's Gloaming
    a.ab[0]["cd_until"] = w.t + 10.0
    v.hero_hits[a.uid] = w.t - 6.0                                  # hit 6 s ago: outside the window
    w.on_takedown(a, v)
    assert a.ab[0]["cd_until"] > w.t
    v.hero_hits[a.uid] = w.t - 2.0
    w.on_takedown(a, v)
    assert a.ab[0]["cd_until"] == round(w.t, 6)
    a.kit = [dict(a.kit[0], takedown_reset=(0, 0, 0, 0))] + a.kit[1:]         # 0: any kill or assist, like Thalia's Wild Gallop
    a.ab[0]["cd_until"] = w.t + 10.0
    w.on_takedown(a, v)
    assert a.ab[0]["cd_until"] == round(w.t, 6)
