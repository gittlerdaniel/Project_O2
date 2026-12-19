"""Patch 1.0.12 (Dan, Dec 19): the numbers as Dan set them, tier bonuses kept."""
import json
import os

from o2.kits_o2 import KITS_O2, T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def move(hero, name):
    return next(a for a in KITS_O2[hero] if a["name"] == name)


def test_1012_move_numbers():
    assert move("Nadaar", "Iron Scales")["cd"] == T(14, 14, 10, 10)
    pact = move("Seira", "Pact's Power")
    assert pact["attack_speed"] == T(0.25, 0.25, 0.25, 0.40) and pact["bonus"] == T(25, 35, 35, 35)
    chug = move("Yago", "Liquid Courage")
    assert chug["window"] == T(6) and chug["bonus"] == T(40, 40, 40, 55)
    assert move("Yago", "Cask Bomb")["ad"] == T(0.5, 0.5, 0.5, 0.8)
    lull = move("Allegro", "Lullaby")
    assert lull["heal"] == T(70, 100, 100, 100) and lull["sd"] == T(0.35, 0.35, 0.5, 0.5)


def test_1012_base_stats():
    h = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    assert h["Seira"]["attack_speed_per_level"] == 0.033
    assert h["Nia"]["attack_speed"] == 0.65
