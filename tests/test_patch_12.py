"""Patch 1.2 Hero numbers (Dan, Dec 28)."""
import json
import os

import pytest

from o2.kits_o2 import KITS_O2, T

BASE = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "o2_heroes.json")))


@pytest.mark.parametrize("hero,name,key,want", [
    ("Jiao", "Still Point", "bonus", T(60, 85, 85, 85)),
    ("Jiao", "Still Point", "missing", T(0.08, 0.125, 0.125, 0.125)),
    ("Kairon", "Portrait Paint", "heal", T(60, 100, 100, 100)),
    ("Kairon", "Portrait Paint", "heal_sd", T(0.15, 0.15, 0.15, 0.45)),
    ("Qadir", "Starlit Chalice", "heal", T(90, 115, 115, 115)),
    ("Rev", "Warden's Veil", "duration", T(5, 5, 7, 7)),
    ("Rev", "Ascendant Form", "regen", T(25, 25, 30, 30)),
    ("Rev", "Ascendant Form", "cd", T(120, 120, 120, 75)),
    ("Syrelle", "Binding Curse", "cd", T(13, 11, 11, 11)),
    ("Syrelle", "Soul Sentinels", "cd", T(16, 12, 12, 12)),
    ("Vaelos", "Chain Lightning", "cd", T(12)),
    ("Yago", "Liquid Courage", "bonus", T(50, 50, 50, 65)),
    ("Jiao", "Still Point", "cd", T(13, 13, 13, 10)),
    ("Yago", "Cask Bomb", "damage", T(80, 130, 130, 130)),
    ("Grimstag", "Hook Drag", "damage", T(75, 110, 110, 110)),
    ("Grimstag", "Rally", "damage", T(125)),
    ("Rhomir", "Grand Salvo", "damage", T(55)),
    ("Rhomir", "Grand Salvo", "sd", T(0.25, 0.25, 0.25, 0.35)),
    ("Wickward", "Pepperbox", "cd", T(17, 17, 14, 14)),
    ("Allegro", "Lullaby", "cd", T(14, 12, 12, 12)),
    ("Allegro", "Lullaby", "self_share", T(0, 0.4, 0.4, 0.4)),
    ("Allegro", "Lullaby", "charges", T(1, 1, 1, 2)),
    ("Allegro", "Fan Favorite", "heal", T(110, 110, 160, 160)),
    ("Elowen", "Backing Choir", "duration", T(5, 5, 5, 7)),
    ("Mara", "Splitshot", "damage", T(80, 80, 105, 105)),
    ("Mara", "Quarry", "bonus", T(55, 55, 75, 75)),
    ("Mara", "Quarry", "ad", T(0.0)),
    ("Mara", "Quarry", "range", T(13)),
    ("Mara", "Quarry", "cd", T(14, 10, 10, 10)),
    ("Mara", "Quarry", "slow", T(0, 0, 0, 0.60)),
])
def test_12_move_numbers(hero, name, key, want):
    assert next(a for a in KITS_O2[hero] if a["name"] == name)[key] == want


@pytest.mark.parametrize("hero,key,want", [
    ("Bluffstone", "health", 660), ("Bluffstone", "ad_resist", 0.10), ("Kairon", "attack_damage", 52),
    ("Syrelle", "health", 630), ("Vaelos", "ad_resist", 0.105), ("Vaelos", "sd_resist", 0.115),
    ("Rhomir", "health", 680), ("Wickward", "move_speed", 6.6),
])
def test_12_base_stats(hero, key, want):
    assert BASE[hero][key] == want


# ---- 1.2.1 (Dan, Dec 28)
@pytest.mark.parametrize("hero,name,key,want", [
    ("Flynn", "Trap Net", "radius", T(5, 5, 5, 7)), ("Flynn", "Trap Net", "slow", T(0.50, 0.50, 0.65, 0.65)),
    ("Flynn", "Corral Herd", "cd", T(115, 90, 90, 90)), ("Flynn", "Corral Herd", "width", T(4.5)),
    ("Crucible", "Forge Drop", "damage", T(125)), ("Crucible", "Forge Drop", "stun", T(1.25, 1.25, 1.25, 1.75)),
    ("Crucible", "Molten Pour", "duration", T(8, 8, 10, 10)),
    ("Syrelle", "Soul Sentinels", "damage", T(8, 8, 8, 17)), ("Syrelle", "Hexfall", "charge_move", T(0.30)),
    ("Syrelle", "Hexfall", "width_min", T(2.5, 2.5, 2.5, 4.0)), ("Syrelle", "Hexfall", "width_max", T(5, 5, 5, 6.5)),
    ("Bluffstone", "Faultline", "first", T(50, 50, 50, 85)), ("Bluffstone", "Faultline", "second", T(80, 80, 80, 130)),
    ("Bluffstone", "Quicksand Pit", "slow", T(0.40, 0.40, 0.40, 0.50)),
    ("Bluffstone", "Quicksand Pit", "cd", T(15, 11, 11, 11)),
    ("Vaelos", "Cinder Burst", "damage", T(70, 70, 95, 95)), ("Vaelos", "Cinder Burst", "second", T(0, 0, 0, 0.75)),
    ("Vaelos", "Chain Lightning", "range", T(13)), ("Vaelos", "Chain Lightning", "jumps", T(4, 5, 5, 5)),
    ("Vaelos", "Chain Lightning", "minion_more", T(0.75)), ("Vaelos", "Skyfall", "cd", T(125, 125, 125, 105)),
    ("Vaelos", "Skyfall", "sd", T(0.6, 0.6, 0.85, 0.85)), ("Vaelos", "Skyfall", "max_hp", T(0, 0, 0, 0.01)),
])
def test_121_move_numbers(hero, name, key, want):
    from o2.kits import KITS
    assert next(a for a in KITS[hero] if a["name"] == name)[key] == want


def _flynn():
    from o2.gamemap import GameMap
    from o2.nav import Nav
    from tests.test_phase4 import arena, hero
    gm = GameMap()
    w = arena(gm, Nav(gm))
    return w, hero(w, "A", "Flynn", (100.0, 220.0), tiers=(0, 0, 0, None)), hero


def test_outrun_heals_the_first_hurt_ally_marcy_touches():
    from tests.test_phase4 import run
    w, u, hero = _flynn()
    full = hero(w, "A", "Mara", (101.0, 220.0), tiers=(None,) * 4)       # touching, but unhurt: doesn't use it up
    m = hero(w, "A", "Vaelos", (110.0, 220.0), tiers=(None,) * 4)
    m.hp, m.regen = 215.0, 0.0
    assert w.order_cast(u.uid, 2)
    run(w, 0.5)
    assert u.outrun and m.hp < 217 and full.hp == full.max_hp
    m.pos = (101.5, 220.0)
    run(w, 0.3)
    assert u.outrun is None and abs(m.hp - (215 + 0.10 * (m.max_hp - 215))) < 2.5
    assert not w.order_cast(u.uid, 2, recast=True)                       # used up


def test_outrun_recast_heals_flynn_instead_and_the_window_ends():
    from tests.test_phase4 import run
    w, u, hero = _flynn()
    u.hp = u.max_hp - 200.0
    u.mount["flynn_hp"] -= 100.0
    hp = u.hp
    assert w.order_cast(u.uid, 2)
    run(w, 0.2)
    assert w.order_cast(u.uid, 2, recast=True)
    run(w, 0.2)
    assert abs(u.hp - (hp + 15.0)) < 2.0 and u.outrun is None            # 5% of the 300 missing
    u.ab[2]["cd_until"] = 0.0
    assert w.order_cast(u.uid, 2)
    run(w, 5.2)
    assert u.outrun is None and not w.order_cast(u.uid, 2, recast=True)


def test_flynn_runs_marcy_to_a_hurt_ally_in_a_fight():
    from o2.brain import Brain
    w, u, hero = _flynn()
    m = hero(w, "A", "Vaelos", (107.0, 224.0), tiers=(None,) * 4)
    f = hero(w, "B", "Maelyn", (112.0, 220.0), tiers=(None,) * 4)
    m.hp = 0.4 * m.max_hp
    b = Brain(w, {x.uid: "mid" for x in (u, m, f)})
    w.step()                                                             # so the teams see each other
    b._outrun_upkeep(u)
    w.step()
    assert getattr(u, "outrun", None)
    b.state[u.uid]["fight"] = {"call": "fight", "target": f.uid, "start": u.pos, "kind": "fight"}
    for _ in range(40):
        if not getattr(u, "outrun", None):
            break
        b.fight_act(u)
        w.step()
    assert any(e["e"] == "outrun_heal" and e["on"] == "Vaelos" for e in w.log)


def test_flynn_heals_himself_with_no_hurt_ally_near():
    from o2.brain import Brain
    w, u, hero = _flynn()
    f = hero(w, "B", "Maelyn", (112.0, 220.0), tiers=(None,) * 4)
    u.hp = 0.4 * u.max_hp
    b = Brain(w, {x.uid: "mid" for x in (u, f)})
    assert w.order_cast(u.uid, 2)
    w.step()
    b._outrun_upkeep(u)
    assert any(e["e"] == "outrun_heal" and e["on"] == "Flynn" for e in w.log)


def _outrun_choice(ally_hp, gap=12.0, call="fight", ally_at=(94.0, 220.0), flynn_hp=1.0):
    """Does Flynn start Outrun, with an ally at this share of health and a foe `gap` m away?"""
    from o2.brain import Brain
    w, u, hero = _flynn()
    m = hero(w, "A", "Vaelos", ally_at, tiers=(None,) * 4)
    f = hero(w, "B", "Maelyn", (100.0 + gap, 220.0), tiers=(None,) * 4)
    m.hp, u.hp = ally_hp * m.max_hp, flynn_hp * u.max_hp
    b = Brain(w, {x.uid: "mid" for x in (u, m, f)})
    w.step()
    b.state[u.uid]["fight"] = {"call": call, "target": f.uid, "start": u.pos, "kind": "fight"}
    b._outrun_upkeep(u)
    w.step()
    return bool(getattr(u, "outrun", None))


def test_flynn_keeps_outrun_for_the_heal():
    assert _outrun_choice(1.0)                          # everyone healthy: the sprint opens the fight
    assert not _outrun_choice(0.75)                     # a teammate is getting low: he keeps it
    assert _outrun_choice(0.5)                          # now they need it
    assert not _outrun_choice(1.0, gap=5.0)             # already on them: no need to sprint
    assert not _outrun_choice(1.0, call="retreat")
    assert _outrun_choice(1.0, call="retreat", flynn_hp=0.3)   # hurt and leaving: sprint out, heal himself
