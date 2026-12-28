"""Dan, Dec 28 (1.2): after 20 s of both teams standing at the Manticore with nobody starting it, the stronger side attacks.
The line-up is year1h game 666 at 16:16: 4 of Yunxi ME against 6 of Nerf Jungle, who stood there for over a minute."""
import pytest

from o2.brain import Brain
from o2.world import World
from tests.test_phase4 import gm, level, nav  # noqa: F401

# team, Hero, position, health, level, (x, y), items
SNAP = [("A", "Allegro", "Support", 645, 2, (99, 204), ()),
        ("A", "Ivar", "ADC", 638, 10, (99, 208), ("Long Sight", "Backstabber's Blade")),
        ("A", "Vaelos", "SDC", 1537, 9, (99, 204), ("Crystal Essence", "Witchbane Needle")),
        ("A", "Nadaar", "Tank", 1372, 8, (99, 208), ("Chainmail", "Barbed Gauntlet")),
        ("A", "Dorla", "Support", 1650, 6, (102.7, 144.2), ("Focus Charm", "Field Rations")),
        ("A", "Lilith", "Jungle", 579, 7, (176, 22), ("Stiletto",)),
        ("B", "Ormund", "Tank", 1371, 4, (99, 232), ("Hearty Charm",)),
        ("B", "Thalia", "ADC", 1306, 9, (99, 236), ("Long Sight", "Hip Dagger")),
        ("B", "Seira", "SDC", 1490, 7, (99, 236), ("Crystal Essence", "Kobold Cleaver")),
        ("B", "Grimstag", "Tank", 1650, 6, (99, 232), ("Barbed Gauntlet",)),
        ("B", "Puck", "Support", 1617, 5, (99, 228.8), ("Hearty Charm",)),
        ("B", "Nia", "Jungle", 1519, 8, (99, 232), ("Beastbane Harness",))]


def pit(gm, nav, snap=SNAP):
    w = World(gm, nav, waves=False, structures=True, jungle=True)
    w.t, lanes, slot = 839.9, {}, {"A": 0, "B": 0}
    for team, name, pos, hp, lv, at, items in snap:
        u = w.add_hero(team, name, slot=slot[team])
        slot[team] += 1
        w.set_kit(u, [0, 0, 0, 0 if lv >= 6 else None])
        u.position = pos
        starter = {"Support": "Beggar's Purse", "Jungle": "Hunter's Knife"}.get(pos, "Shield")
        starter = {"Ormund": "Beggar's Purse", "Thalia": "Blade"}.get(name, starter)
        for it in (starter, "Regen Flask") + items:
            u.souls = 10 ** 6
            assert w.buy(u.uid, it, anywhere=True)
        level(w, u, lv)
        u.souls, u.hp, u.pos = 0, min(hp, u.max_hp), (float(at[0]), float(at[1]))
        lanes[u.uid] = {"Jungle": "jungle", "SDC": "mid", "ADC": "left" if team == "A" else "right"}.get(pos, "left")
    b = Brain(w, lanes)
    w.farmers = {u.uid for u in w.units.values() if u.kind == "hero" and u.position == "ADC"}
    w.update_vision(force=True)
    return w, b


def play(w, b, secs):
    end = w.t + secs
    while w.t < end:
        b.tick()
        w.step()
    return [e for e in w.log if e["e"] == "standoff_break"], \
        sum(u.stats["dmg_taken"] for u in w.units.values() if u.kind == "hero")


def test_the_stronger_side_breaks_it_after_twenty_seconds(gm, nav):
    w, b = pit(gm, nav)
    assert play(w, b, 19.0)[0] == []
    broke, dmg = play(w, b, 15.0)
    assert [(e["team"], e["objective"]) for e in broke] == [("B", "manticore")] and dmg > 500


def test_without_it_they_stand_there(gm, nav):
    w, b = pit(gm, nav)
    b.standoff_foes = lambda *a: []
    assert play(w, b, 45.0)[1] < 500


def test_one_hero_is_not_a_stand_off(gm, nav):
    w, b = pit(gm, nav, SNAP[:4] + SNAP[6:7])
    assert play(w, b, 30.0)[0] == []
