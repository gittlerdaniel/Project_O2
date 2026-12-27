"""Patch 1.1 (Dan, Dec 27): the numbers as Dan set them, tier bonuses kept, and the four system changes."""
import json
import os

import pytest

from o2.items import ITEMS
from o2.kits_o2 import KITS_O2, T
from o2.world import MANTICORE, STRAY, TARRASQUE, World

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


@pytest.mark.parametrize("hero,name,key,want", [
    ("Bluffstone", "Faultline", "first", T(50, 50, 50, 70)),
    ("Bluffstone", "Faultline", "second", T(80, 80, 80, 105)),
    ("Kairon", "Inkblot", "range", T(12)),
    ("Kairon", "Wet Paint", "damage", T(45)),
    ("Nadaar", "Quelling Roar", "damage", T(50)),
    ("Nadaar", "Draconic Dominion", "cd", T(120, 120, 80, 80)),
    ("Rev", "Warden's Veil", "cd", T(18, 13, 13, 13)),
    ("Syrelle", "Soulrend", "damage", T(40, 40, 40, 60)),
    ("Torvar", "Headlong", "ad", T(0.65, 0.65, 0.65, 0.85)),
    ("Torvar", "Warpath", "cd", T(120, 120, 75, 75)),
    ("Vaelos", "Chain Lightning", "damage", T(25, 25, 25, 35)),
    ("Vaelos", "Chain Lightning", "minion_more", T(0.5)),
    ("Vaelos", "Cold Cone", "cd", T(15, 15, 12, 12)),
    ("Vaelos", "Cold Cone", "sd", T(0.8)),
    ("Allegro", "Heckle", "range", T(8, 10, 10, 10)),
    ("Allegro", "Lullaby", "cd", T(14, 14, 14, 12)),
    ("Allegro", "Lullaby", "heal", T(65, 85, 85, 85)),
    ("Elowen", "Skipping Stone", "sd", T(0.6)),
    ("Ormund", "Thunderclap", "cd", T(18, 18, 14, 14)),
    ("Ormund", "Magnet Pull", "cd", T(125, 125, 105, 105)),
    ("Seira", "Phase Shot", "sd", T(0)),
    ("Seira", "Phase Shot", "ad", T(0.6)),
    ("Seira", "Phase Shot", "damage", T(50, 50, 50, 100)),        # second round, after the 1.1 batch
    ("Seira", "Mind's Eye", "sd", T(0.75, 0.75, 0.75, 1.0)),
    ("Lilith", "Infect", "dps", T(10, 10, 15, 15)),
    ("Jiao", "Crane Vault", "cd", T(16, 11, 11, 11)),
])
def test_11_move_numbers(hero, name, key, want):
    assert move(hero, name)[key] == want


def test_11_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    assert h["Jiao"]["attack_speed"] == 0.66
    assert (h["Rev"]["ad_resist"], h["Rev"]["sd_resist"]) == (0.11, 0.123)
    assert (h["Syrelle"]["attack_damage"], h["Syrelle"]["attack_speed"]) == (60, 0.65)
    assert h["Elowen"]["attack_speed"] == 0.65
    assert (h["Lilith"]["ad_resist"], h["Lilith"]["sd_resist"]) == (0.115, 0.11)
    assert h["Ormund"]["attack_damage"] == 58


def test_11_objectives():
    assert TARRASQUE["spawn"] == 1920.0 and MANTICORE["buff"] == 360.0
    assert ITEMS["Hunter's Knife"]["camp_souls"] == 0.25


@pytest.fixture(scope="module")
def maps():
    from o2.gamemap import GameMap
    from o2.nav import Nav
    gm = GameMap()
    return gm, Nav(gm)


def test_11_hunters_knife_pays_25_percent_more_from_camps(maps):
    """The holder's last hit on a Stray pays 125% and is tracked; nobody else's does."""
    from tests.test_phase5 import arena, hero
    got = {}
    for items in ((), ("Hunter's Knife",)):
        w = World(*maps, waves=False)
        k = hero(w, "A", "Torvar", (82.5, 97.0), items=items)
        w.run_until(121.0)
        v = next(u for u in w.units.values() if u.kind == "neutral" and u.role == "small")
        before = k.souls_earned
        w._monster_down(v, k)
        got[bool(items)] = k.souls_earned - before
        assert k.stats["camp_souls"] == pytest.approx(got[bool(items)])
    assert got[False] == pytest.approx(STRAY["small"]["souls"] + STRAY["small"]["grow"] * 121.0 / 60, abs=0.1)
    assert got[True] == pytest.approx(1.25 * got[False])


def test_11_flex_tank_starts_with_beggars_purse(maps):
    """The Tank who farms his lane keeps Shield; the Flex Tank beside the ADC gets the Purse."""
    from o2.brain import Brain
    from tests.test_phase5 import arena, hero
    w = arena(*maps)
    main, flex = hero(w, "A", "Ormund", (176.0, 220.0)), hero(w, "A", "Grimstag", (170.0, 220.0))
    main.position = flex.position = "Tank"
    w.farmers = {main.uid}
    b = Brain(w, {main.uid: "right", flex.uid: "left"})
    assert b.starter_of(main) == "Shield" and b.starter_of(flex) == "Beggar's Purse"


def test_11_purse_souls_are_tracked_apart_from_earned(maps):
    from tests.test_phase5 import arena, hero, run
    w = arena(*maps)
    u = hero(w, "A", "Puck", (176.0, 220.0), items=("Beggar's Purse",))
    before = (u.souls, u.souls_earned)
    run(w, 10.0)
    assert u.stats["purse_souls"] == pytest.approx(u.souls - before[0]) and u.stats["purse_souls"] > 0
    assert u.souls_earned == before[1]


def test_11_chain_lightning_deals_150_percent_to_troopers(maps):
    from tests.test_phase5 import arena, hero, trooper, run
    w = arena(*maps)
    u = hero(w, "A", "Vaelos", (176.0, 220.0), tiers=(1, 1, 1, 1))
    seen = []
    deal = w.deal
    w.deal = lambda a, v, amount, *r, **k: (seen.append((v.kind, amount, r)), deal(a, v, amount, *r, **k))[1]
    foe, t = hero(w, "B", "Rev", (184.0, 220.0), dummy=True), trooper(w, "B", (184.0, 223.0))
    ability = move("Vaelos", "Chain Lightning")
    w._fire_chain(u, ability, {"tier": 0, "target": foe.uid})
    run(w, 0.5)
    hits = {k: a for k, a, r in seen if "Chain Lightning" in r}
    assert hits["trooper"] == pytest.approx(1.5 * hits["hero"])
