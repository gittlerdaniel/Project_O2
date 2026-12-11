"""Project O2 items: the starting set of 15 Tier 1 and 15 Tier 2 items (Dan, Dec 9; names are Dan's).

Source of truth: the doc "Project O2: Items" (items 1-15 of each tier are built; 16-25 not yet). Costs and rules (Dan, Dec 8-9): Tier 1 2,400 souls,
Tier 2 4,800; at most 5 items; no duplicates; sell for half; no upgrade path; cooldown reduction adds up,
capped at 40%; no limit on items with an active.

Stat keys: ad (added to every basic attack hit), attack_speed (+%), spirit (spirit power), health (max health),
regen (health per second), ad_resist / sd_resist (% resist, each item a separate source that multiplies),
ad_lifesteal / sd_lifesteal, move (m/s), range (+% attack range), cdr (cooldown reduction).
"""

TIER_COST = {1: 2400, 2: 4800}
MAX_ITEMS = 5
CDR_CAP = 0.40
SELL_SHARE = 0.5

ITEMS = {
    # ---------------- Tier 1 ----------------
    "Squire's Sword":   {"tier": 1, "ad": 14},
    "Hip Dagger":       {"tier": 1, "attack_speed": 0.18},
    "Crystal Essence":  {"tier": 1, "spirit": 16},
    "Hearty Charm":     {"tier": 1, "health": 150},
    "Chainmail":        {"tier": 1, "ad_resist": 0.12},
    "Magic Talisman":   {"tier": 1, "sd_resist": 0.12},
    "Leech Fang":       {"tier": 1, "ad_lifesteal": 0.10},
    "Spell Siphon":    {"tier": 1, "sd_lifesteal": 0.10},
    "Flowing Cape":     {"tier": 1, "move": 0.75},
    "Long Sight":       {"tier": 1, "range": 0.10},
    "Focus Charm":      {"tier": 1, "cdr": 0.10},
    "Mender's Band":    {"tier": 1, "regen": 4.0},
    "Hunter's Knife":   {"tier": 1, "effect": "hunter", "npc_damage": 0.20, "npc_heal": 0.10},
    "Blessed Boots":    {"tier": 1, "active": "haste", "move_pct": 0.30, "duration": 3.0, "cd": 30.0},
    "Armor Cracker":    {"tier": 1, "effect": "cracker", "shred": 0.04, "shred_time": 3.0, "stacks": 3},
    # ---------------- Tier 2 ----------------
    "Giant's Blade":    {"tier": 2, "ad": 30, "effect": "giant", "every": 3, "bonus_ad": 0.50},
    "Storm Gauntlet":   {"tier": 2, "attack_speed": 0.35, "ad": 10},
    "Archmage's Orb":   {"tier": 2, "spirit": 40},
    "Titan Carapace":   {"tier": 2, "health": 450, "regen": 3.0},
    "Resilience":       {"tier": 2, "ad_resist": 0.25, "health": 200},
    "Warded Bulwark":   {"tier": 2, "sd_resist": 0.25, "effect": "bulwark", "below": 0.30, "barrier": 300,
                         "duration": 5.0, "cd": 60.0},
    "Bloodthirst":      {"tier": 2, "ad": 22, "ad_lifesteal": 0.18},
    "Soul Drinker":     {"tier": 2, "spirit": 28, "sd_lifesteal": 0.18},
    "Wound Fester":     {"tier": 2, "ad": 20, "effect": "fester", "heal_cut": 0.40, "duration": 3.0},
    "Echo Stone":       {"tier": 2, "spirit": 20, "cdr": 0.20},
    "Duelist's Sash":   {"tier": 2, "attack_speed": 0.15, "health": 200, "active": "cleanse", "duration": 2.0,
                         "cd": 75.0},
    "Blink":            {"tier": 2, "move": 0.5, "active": "blink", "distance": 12.0, "cd": 45.0},
    "Spellshredder":    {"tier": 2, "spirit": 25, "effect": "spellshred", "shred": 0.12, "duration": 4.0},
    "Last Stand":       {"tier": 2, "spirit": 30, "ad_resist": 0.12, "active": "stasis", "duration": 2.5,
                         "cd": 90.0},
    "Guardian Banner":  {"tier": 2, "health": 300, "ad_resist": 0.08, "sd_resist": 0.08, "active": "banner",
                         "radius": 10.0, "barrier": 250, "duration": 4.0, "cd": 60.0},
}

for _n, _it in ITEMS.items():
    _it["cost"] = TIER_COST[_it["tier"]]

assert sum(1 for i in ITEMS.values() if i["tier"] == 1) == 15
assert sum(1 for i in ITEMS.values() if i["tier"] == 2) == 15
