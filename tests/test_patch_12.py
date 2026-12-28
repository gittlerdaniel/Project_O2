"""Patch 1.2 Hero numbers (Dan, Dec 28)."""
import json
import os

import pytest

from o2.kits_o2 import KITS_O2, T

BASE = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data", "o2_heroes.json")))


@pytest.mark.parametrize("hero,name,key,want", [
    ("Jiao", "Still Point", "bonus", T(35, 60, 60, 60)),
    ("Jiao", "Still Point", "missing", T(0.08, 0.125, 0.125, 0.125)),
    ("Kairon", "Portrait Paint", "heal", T(60, 80, 80, 80)),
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
    ("Mara", "Quarry", "bonus", T(55, 65, 65, 65)),
    ("Mara", "Quarry", "ad", T(0.0)),
    ("Mara", "Quarry", "range", T(13, 13, 17, 17)),
    ("Mara", "Quarry", "cd", T(14, 14, 14, 9)),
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
