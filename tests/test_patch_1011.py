"""Patch 1.0.11 (Dan, Dec 19): the numbers as Dan set them, tier bonuses kept."""
import json
import os

from o2.kits_o2 import KITS_O2, T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


def test_1011_move_numbers():
    assert move("Bluffstone", "Faultline")["second"] == T(80, 80, 80, 130)
    assert move("Bluffstone", "Quicksand Pit")["cd"] == T(15, 11, 11, 11)
    assert move("Lilith", "Vanish")["cd"] == T(14, 14, 14, 10)
    assert move("Puck", "Kinship")["range"] == T(12)
    assert move("Puck", "Respite")["radius"] == T(8, 10, 10, 10)
    assert move("Syrelle", "Soul Sentinels")["monster_bonus"] == T(1.4)
    assert move("Torvar", "Headlong")["damage"] == T(85, 85, 85, 130)
    assert move("Allegro", "Fanfare")["duration"] == T(5)
    assert move("Allegro", "Fan Favorite")["duration"] == T(5, 5, 5, 6)
    assert move("Nia", "Night Flight")["cd"] == T(23, 23, 23, 18)


def test_1011_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    assert h["Grimstag"]["health_regen"] == 1.8
    assert h["Uma"]["attack_speed_per_level"] == 0.026
    assert h["Hester"]["attack_speed"] == 0.63
