"""Patch 1.0.15 (Dan, Dec 20): the Year 1 release numbers. Tiny buffs to the Year 1 Heroes under 50%, tiny nerfs to
those over it; tier bonuses kept unless Dan changed them."""
import json
import os

from o2.kits_o2 import KITS_O2, MOUNT_O2, T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


def test_1015_move_numbers():
    assert move("Crucible", "Stoking Blaze")["cap"] == T(10, 12, 12, 12)
    assert move("Crucible", "Searing Lava")["damage"] == T(90)
    ts = move("Perra", "Talon Strike")
    assert ts["alone_ad"] == T(10) and ts["alone_as"] == T(0.10)
    assert move("Vyx", "Overcast")["damage"] == T(20)                    # 1.3 rework: many small bolts
    assert move("Hildy", "Mason's Mark")["range"] == T(10, 10, 13, 13)
    assert move("Szaro", "Fang Bullets")["barb"] == T(12, 15, 15, 15)
    assert move("Szaro", "Scout's Edge")["range_flat"] == T(2, 2, 4, 4)   # 1.3 (Dan, Dec 31): +2 m at T2
    assert MOUNT_O2["Flynn"]["foot_speed"] == 6.7


def test_1015_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    assert h["Flynn"]["move_speed"] == 7.3
    v = h["Vyx"]
    assert (v["health"], v["health_per_level"], v["ad_resist"], v["sd_resist"]) == (730, 75, 0.12, 0.105)
    assert (h["Hildy"]["health"], h["Hildy"]["health_per_level"]) == (620, 84)
    assert h["Szaro"]["attack_speed"] == 0.67
