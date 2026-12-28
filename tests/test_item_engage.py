"""Patch 1.2 items (Dan, Dec 28): Blink, Shadow Cloak and Warhorn also go in; Backstabber's Blade counts any hit."""
import math

import pytest

from o2.brain import Brain
from o2.gamemap import GameMap
from o2.item_fit import BLINK_ENGAGE, HEALERS, ITEM_FIT, fit
from o2.items import ITEMS
from o2.kits_o2 import KITS_O2
from o2.nav import Nav
from tests.test_phase5 import arena, hero, lost, run


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


@pytest.fixture(autouse=True)
def always_right(monkeypatch):
    import o2.jobs as J
    monkeypatch.setattr(J, "right_chance", lambda u: 1.0)


def setup(gm, nav, name, gap, item="Blink", ally=True, foes=1, mates=1):
    """The Hero at (170, 220) and enemies `gap` m away, in the open middle of the arena."""
    w = arena(gm, nav)
    u = hero(w, "A", name, (170.0, 220.0), items=(item,))
    fs = [hero(w, "B", n, (170.0 + gap, 220.0 + 2.0 * k), dummy=True)
          for k, n in enumerate(("Captain", "Warden", "Diplomat")[:foes])]
    ms = [hero(w, "A", n, (166.0 if ally else 100.0, 222.0 + k), dummy=True)
          for k, n in enumerate(("Mara", "Vaelos")[:mates])]
    b = Brain(w, {x.uid: "mid" for x in [u] + fs + ms})
    w.update_vision(force=True)
    b._protected = lambda team, p, margin=0.0: False
    return w, b, u, fs, ms


@pytest.mark.parametrize("name", sorted(BLINK_ENGAGE))
def test_blink_in_sets_up_the_move(gm, nav, name):
    w, b, u, fs, ms = setup(gm, nav, name, 11.0)
    assert b.item_engage(u, fs[0], fs, ms) == "Blink"
    ev = [e for e in w.log if e["e"] == "blink_engage"]
    assert len(ev) == 1 and ev[0]["caught"] == 1
    assert math.hypot(u.pos[0] - fs[0].pos[0], u.pos[1] - fs[0].pos[1]) < 7.0


def test_ormund_taunts_the_group_he_blinks_into(gm, nav):
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 12.0, foes=3)
    assert b.item_engage(u, fs[0], fs, ms) == "Blink"
    run(w, 1.5)
    assert all(lost(f) > 0 for f in fs)


def test_blink_is_kept_when_going_in_is_wrong(gm, nav):
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 11.0)
    u.hp = 0.4 * u.max_hp                                       # low: kept for getting out
    assert b.item_engage(u, fs[0], fs, ms) is None
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 11.0, ally=False)   # nobody to follow
    assert b.item_engage(u, fs[0], fs, ms) is None
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 4.0)             # already in reach
    assert b.item_engage(u, fs[0], fs, ms) is None
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 22.0)            # too far even with Blink
    assert b.item_engage(u, fs[0], fs, ms) is None
    w, b, u, fs, ms = setup(gm, nav, "Ormund", 11.0)
    b._protected = lambda team, p, margin=0.0: True             # under their tower
    assert b.item_engage(u, fs[0], fs, ms) is None


def test_vaelos_and_lilith_only_escape_with_it(gm, nav):
    for name in ("Vaelos", "Qadir", "Lilith"):
        w, b, u, fs, ms = setup(gm, nav, name, 14.0)
        assert b.item_engage(u, fs[0], fs, ms) is None
    w, b, u, fs, ms = setup(gm, nav, "Vaelos", 5.0)
    u.ab = [dict(a, tier=None) if isinstance(a, dict) else a for a in u.ab]
    b.exit_defence = lambda u: None
    b.escape_ability = lambda u, f, away: None
    assert b._escape(u, fs[0], (150.0, 220.0)) == "Blink"


def test_syrelle_sneaks_in_and_warhorn_brings_the_team(gm, nav):
    w, b, u, fs, ms = setup(gm, nav, "Syrelle", 13.0, item="Shadow Cloak")
    assert b.item_engage(u, fs[0], fs, ms) == "Shadow Cloak" and w.invisible(u)
    w, b, u, fs, ms = setup(gm, nav, "Nia", 20.0, item="Shadow Cloak")
    assert b.item_engage(u, fs[0], fs, ms) is None              # hers is for escaping
    w, b, u, fs, ms = setup(gm, nav, "Uma", 15.0, item="Warhorn of Marching", mates=2)
    assert b.item_engage(u, fs[0], fs, ms) == "Warhorn of Marching"
    w, b, u, fs, ms = setup(gm, nav, "Uma", 15.0, item="Warhorn of Marching", mates=1)
    assert b.item_engage(u, fs[0], fs, ms) is None


def ambushes(w):
    return [e for e in w.log if e["e"] == "item_trigger" and e["item"] == "Backstabber's Blade"]


def test_backstabbers_blade_lands_with_an_ability_opener(gm, nav):
    got = []
    for items in ((), ("Backstabber's Blade",)):
        w = arena(gm, nav)
        u = hero(w, "A", "Lilith", (170.0, 220.0), items=items)
        v = hero(w, "B", "Warden", (174.0, 220.0), dummy=True)
        v.hp = v.max_hp = 10 ** 6
        u.hero_hits.clear()
        slot = next(i for i, a in enumerate(u.kit) if a["name"].startswith("Ambush"))
        assert w.order_cast(u.uid, slot, target=v.uid)
        run(w, 0.8)
        got.append((lost(v), len(ambushes(w)), u.damage, w.resist(v, "ad", src=u)))
    assert got[0][1] == 0 and got[1][1] == 1
    assert got[1][0] - got[0][0] >= 0.8 * got[1][2] * (1 - got[1][3]) - 1e-6


def test_backstabbers_blade_needs_five_quiet_seconds(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Lilith", (170.0, 220.0), items=("Backstabber's Blade",))
    v = hero(w, "B", "Warden", (172.0, 220.0), dummy=True)
    v.hp = v.max_hp = 10 ** 6
    w.order_attack(u.uid, v.uid)
    run(w, 4.0)
    assert len(ambushes(w)) == 1


def test_fit_table_names_real_items_and_heroes():
    for item, grades in ITEM_FIT.items():
        assert item in ITEMS
        for names in grades.values():
            assert all(n.startswith("#") or n in KITS_O2 or n in ("Bluffstone", "Lorelei") for n in names), names
    assert fit("Blink", "Ormund") == "insane" and fit("Blink", "Puck") == "good" and fit("Blink", "Uma") == "fine"
    assert fit("Duelist's Sash", "Rhomir", role="Caster") == "wasted"
    assert fit("Longbow of the Marches", "Lilith", melee=True) == "wasted"


def test_blink_stats_suit_any_hero():
    b = ITEMS["Blink"]
    assert (b["health"], b["move"], b["cdr"], b.get("ad", 0)) == (420, 1.0, 0.10, 0)


def scorch(w, src, v, secs):
    """Health lost to the Staff's burn over `secs`, with no regen and no resist."""
    v.data = dict(v.data, health_regen=0.0)
    hp0 = v.hp
    run(w, secs)
    return hp0 - v.hp


def ability_hit(w, u, v):
    """A 1-damage ability hit that lands on the next tick."""
    w.carry.append({"src": u, "tgt": v, "amt": 1.0, "type": "sd", "basic": False, "ability": "Orb", "heal_frac": 0.0})


def staff_duel(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Captain", (170.0, 220.0), items=("Scorching Staff",))
    v = hero(w, "B", "Warden", (180.0, 220.0), dummy=True)
    w.resist = lambda *a, **k: 0.0
    v.hp = v.max_hp = 4000.0
    return w, u, v


def test_scorching_staff_burns_max_health_once(gm, nav):
    from o2.world import SOFT_HITS
    w, u, v = staff_duel(gm, nav)
    ability_hit(w, u, v)
    got = scorch(w, u, v, 8.0)
    assert math.isclose(got, (1.0 + ITEMS["Scorching Staff"]["scorch"] * 4000) * (1 - SOFT_HITS), rel_tol=0.02)


def test_scorching_staff_refreshes_and_never_stacks(gm, nav):
    from o2.world import SOFT_HITS
    w, u, v = staff_duel(gm, nav)
    got = 0.0
    for _ in range(6):                                          # six hits, one a second, then the full burn
        ability_hit(w, u, v)
        got += scorch(w, u, v, 1.0)
    got += scorch(w, u, v, 8.0)
    ticks = (got / (1 - SOFT_HITS) - 6.0) / (ITEMS["Scorching Staff"]["scorch"] / ITEMS["Scorching Staff"]["scorch_time"] * 4000)
    assert math.isclose(ticks, 5 + ITEMS["Scorching Staff"]["scorch_time"], abs_tol=0.05)


def test_scorching_staff_ignores_basic_attacks_and_troopers(gm, nav):
    from tests.test_phase5 import trooper
    w, u, v = staff_duel(gm, nav)
    w.order_attack(u.uid, v.uid)
    run(w, 3.0)
    assert not v.scorched
    t = trooper(w, "B", (175.0, 220.0))
    ability_hit(w, u, t)
    run(w, 0.3)
    assert not getattr(t, "scorched", None)


def fester_team(gm, nav, enemy, sup="Kairon", flex="Nadaar", flex_pos="Tank"):
    w = arena(gm, nav)
    line = [(flex, "left", flex_pos), ("Mara", "left", "ADC"), ("Vaelos", "mid", "SDC"), ("Uma", "right", "Tank"),
            (sup, "right", "Support"), ("Nia", "jungle", "Jungle")]
    us, lanes = {}, {}
    for n, lane, pos in line:
        us[n] = hero(w, "A", n, (170.0, 220.0))
        us[n].position, lanes[us[n].uid] = pos, lane
    for n in enemy:
        lanes[hero(w, "B", n, (200.0, 220.0)).uid] = "mid"
    b = Brain(w, lanes)
    w.farmers = {us["Mara"].uid, us["Uma"].uid}
    names = [n for uid in b.fester_buyers("A") for n, u in us.items() if u.uid == uid]
    return names, b, us


def test_wound_fester_buyers(gm, nav):
    assert fester_team(gm, nav, ("Seira", "Rev"))[0] == []
    for healer in HEALERS:
        assert fester_team(gm, nav, (healer, "Rev"))[0] == ["Kairon"]
    assert fester_team(gm, nav, ("Allegro", "Miyabi"))[0] == ["Kairon", "Nadaar"]
    assert fester_team(gm, nav, ("Allegro", "Miyabi", "Torvar"))[0] == ["Kairon", "Nadaar"]
    assert fester_team(gm, nav, ("Allegro",), flex="Elowen", flex_pos="Support")[0] == ["Kairon"]   # the Support, not the Flex
    assert fester_team(gm, nav, ("Allegro",), sup="Dorla")[0] == ["Nadaar"]        # she already cuts healing


def test_wound_fester_is_the_second_big_item(gm, nav):
    _, b, us = fester_team(gm, nav, ("Allegro",))
    big = [n for n in b.buy_list(us["Kairon"]) if ITEMS[n]["tier"] == 2]
    assert big[1] == "Wound Fester" and big.count("Wound Fester") == 1
    for n in ("Nadaar", "Mara", "Vaelos", "Uma", "Nia"):
        assert "Wound Fester" not in b.buy_list(us[n])
    f = ITEMS["Wound Fester"]
    assert (f["health"], f["move"], f["cdr"], f.get("ad"), f["heal_cut"]) == (450, 1.0, 0.15, None, 0.40)


def furies(w):
    return [e for e in w.log if e["e"] == "item_trigger" and e["item"] == "Focused Fury"]


def fury_duel(gm, nav):
    w = arena(gm, nav)
    u = hero(w, "A", "Vaelos", (170.0, 220.0), items=("Focused Fury",))
    v = hero(w, "B", "Warden", (178.0, 220.0), dummy=True)
    x = hero(w, "B", "Diplomat", (178.0, 221.0), dummy=True)
    w.resist = lambda *a, **k: 0.0
    for h in (v, x):
        h.data = dict(h.data, health_regen=0.0)
        h.hp = h.max_hp = 10 ** 5
    return w, u, v, x


def test_focused_fury_adds_a_quarter_of_sd_to_one_target(gm, nav):
    w, u, v, x = fury_duel(gm, nav)
    ability_hit(w, u, v)
    ability_hit(w, u, x)                                         # one cast that catches two Heroes
    run(w, 0.3)
    assert math.isclose(lost(v) + lost(x), 2.0 + ITEMS["Focused Fury"]["fury"] * w.spirit(u), rel_tol=1e-6) and len(furies(w)) == 1
    assert w.spirit(u) >= 200


def test_focused_fury_needs_five_quiet_seconds_and_an_ability(gm, nav):
    w, u, v, x = fury_duel(gm, nav)
    ability_hit(w, u, v)
    run(w, 2.0)
    ability_hit(w, u, v)
    run(w, 0.3)
    assert len(furies(w)) == 1                                   # still fighting
    run(w, 5.2)
    ability_hit(w, u, v)
    run(w, 0.3)
    assert len(furies(w)) == 2                                   # quiet again
    w, u, v, x = fury_duel(gm, nav)
    w.order_attack(u.uid, v.uid)
    run(w, 1.0)
    ability_hit(w, u, v)
    run(w, 0.3)
    assert lost(v) > 0 and not furies(w)                         # a basic attack first uses the quiet up
