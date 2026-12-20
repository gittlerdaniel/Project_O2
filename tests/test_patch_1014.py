"""Patch 1.0.14 (Dan, Dec 20): Crucible and Perra buffs, Szaro nerfs; tier bonuses kept unless Dan changed them."""
import json
import os

from o2.kits_o2 import KITS_O2, T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


def test_1014_move_numbers():
    assert move("Crucible", "Searing Lava")["cd"] == T(10, 10, 10, 6)
    assert move("Crucible", "Molten Pour")["damage"] == T(170, 225, 225, 225)
    ts = move("Perra", "Talon Strike")
    assert ts["cd"] == T(16, 12, 12, 12) and ts["lifesteal"] == T(0.60)
    wb = move("Perra", "Wingbeat")
    assert wb["slow"] == T(0.35, 0.35, 0.45, 0.45) and wb["cd"] == T(11, 11, 11, 7)
    assert wb["slow_time"] == T(1.5, 1.5, 2.5, 2.5)
    pp = move("Szaro", "Pinpoint")
    assert pp["root"] == T(1.0, 1.0, 1.0, 1.5) and pp["range"] == T(8, 10, 10, 10)
    ss = move("Szaro", "Shed Skin")
    assert ss["cd"] == T(20, 16, 16, 16) and ss["barrier"] == T(0, 0, 95, 95) and ss["barrier_ad"] == T(0, 0, 0.20, 0.20)


def test_1014_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    c = h["Crucible"]
    assert (c["health"], c["health_per_level"], c["ad_resist"], c["attack_speed"]) == (745, 90, 0.13, 0.65)
    assert (h["Perra"]["health"], h["Perra"]["health_per_level"]) == (740, 83)
    assert (h["Szaro"]["health"], h["Szaro"]["health_per_level"]) == (580, 90)
