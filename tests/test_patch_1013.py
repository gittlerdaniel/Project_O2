"""Patch 1.0.13 (Dan, Dec 20): the Year 1 Heroes' release numbers as Dan set them, tier bonuses kept."""
import json
import os

from o2.kits_o2 import KITS_O2, T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


def test_1013_move_numbers():
    assert move("Szaro", "Pinpoint")["cd"] == T(18, 18, 18, 15)
    assert move("Szaro", "Fang Bullets")["cd"] == T(14, 14, 14, 10)
    assert move("Szaro", "Scout's Edge")["cd"] == T(85, 85, 85, 55)   # 1.3 (Dan, Dec 31)
    sh = move("Hildy", "Shatter")
    assert sh["damage"] == T(60, 60, 95, 95) and sh["cd"] == T(10, 10, 10, 8)
    rr = move("Hildy", "Runic Ritual")
    assert rr["monster_bonus"] == T(0.30) and rr["cd"] == T(11)
    assert move("Flynn", "Lasso")["cd"] == T(15, 11, 11, 11)
    tn = move("Flynn", "Trap Net")
    assert tn["radius"] == T(5, 5, 5, 7) and tn["slow"] == T(0.50, 0.50, 0.65, 0.65)
    assert move("Flynn", "Corral Herd")["cd"] == T(115, 90, 90, 90)
    fd = move("Crucible", "Forge Drop")
    assert fd["damage"] == T(125) and fd["stun"] == T(1.25, 1.25, 1.25, 1.75)
    oc = move("Vyx", "Overcast")
    assert oc["cd"] == T(19, 17, 17, 17)                            # damage changed again in 1.0.15   # 1.3 rework (Dan, Dec 31)
    el = move("Vyx", "Electrocution")
    assert el["sd"] == T(0.65) and el["dmg_min"] == T(80, 95, 95, 95) and el["dmg_max"] == T(100, 130, 130, 130)
    assert move("Perra", "Chi Guardian")["cd"] == T(14, 14, 12, 12)


def test_1013_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    assert (h["Szaro"]["health_regen"], h["Szaro"]["attack_damage_per_level"]) == (1.0, 4.1)
    assert h["Crucible"]["health_regen"] == 2.0                  # health changed again in 1.0.14
    assert h["Vyx"]["health_regen"] == 1.5                       # health changed again in 1.0.15
    assert h["Perra"]["ad_resist"] == 0.131                      # health per level changed again in 1.0.14
