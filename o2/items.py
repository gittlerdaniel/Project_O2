"""Dragnarok items: 25 Tier 1 and 25 Tier 2 items (Dan, Dec 9; names are Dan's).

Source of truth: the doc "Dragnarok: Items" (all 25 of each tier are built; 16-25 added Dec 13). Costs and rules (Dan, Dec 8-9): Tier 1 2,400 souls,
Tier 2 4,800; at most 5 items; no duplicates; sell for half; no upgrade path; cooldown reduction adds up,
capped at 40%; no limit on items with an active.

Stat keys: ad (added to every basic attack hit), attack_speed (+%), spirit (spirit power), health (max health),
regen (health per second), ad_resist / sd_resist (% resist, each item a separate source that multiplies),
ad_lifesteal / sd_lifesteal, move (m/s), range (+% attack range), cdr (cooldown reduction).
"""

TIER_COST = {0: 500, 1: 2400, 2: 4800}      # tier 0 = starter items (Dan, Dec 14)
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

# Dec 12 item rework (Dan: Tier 1 worth about 60% of a finished League item, Tier 2 about 120-125%; a main stat plus
# a few smaller ones). Standard (Dan, Dec 12); O2_ITEMS_V2=0 restores the old numbers.
ITEMS_V2 = {
    "Squire's Sword":   {"ad": 35, "health": 200},
    "Hip Dagger":       {"attack_speed": 0.35, "ad": 15, "move": 0.5},
    "Crystal Essence":  {"spirit": 60, "health": 150, "cdr": 0.05},
    "Hearty Charm":     {"health": 450, "regen": 2.0, "ad_resist": 0.05, "sd_resist": 0.05},
    "Chainmail":        {"ad_resist": 0.18, "health": 300, "regen": 2.0},
    "Magic Talisman":   {"sd_resist": 0.18, "health": 300, "regen": 3.0},
    "Leech Fang":       {"ad_lifesteal": 0.12, "ad": 20, "health": 150},
    "Spell Siphon":     {"sd_lifesteal": 0.12, "spirit": 35, "health": 150},
    "Flowing Cape":     {"move": 1.0, "health": 300},
    "Long Sight":       {"range": 0.12, "attack_speed": 0.20, "ad": 15, "move": 0.3},
    "Focus Charm":      {"cdr": 0.15, "spirit": 25, "health": 150},
    "Mender's Band":    {"regen": 6.0, "health": 350, "ad_resist": 0.06, "sd_resist": 0.06},
    "Hunter's Knife":   {"ad": 15, "health": 150},
    "Blessed Boots":    {"move": 0.5, "ad": 12, "health": 200},
    "Armor Cracker":    {"ad": 20, "attack_speed": 0.10, "health": 150},
    "Giant's Blade":    {"ad": 55, "attack_speed": 0.20, "health": 250},
    "Storm Gauntlet":   {"attack_speed": 0.45, "ad": 40, "health": 300, "move": 0.5},
    "Archmage's Orb":   {"spirit": 110, "health": 300, "cdr": 0.10},
    "Titan Carapace":   {"health": 1000, "regen": 6.0, "ad_resist": 0.08, "sd_resist": 0.08},
    "Resilience":       {"ad_resist": 0.30, "health": 450, "regen": 4.0, "cdr": 0.10},
    "Warded Bulwark":   {"sd_resist": 0.30, "health": 400, "regen": 4.0, "cdr": 0.05, "barrier": 0, "barrier_pct": 0.15},
    "Bloodthirst":      {"ad": 50, "ad_lifesteal": 0.15, "health": 300, "attack_speed": 0.10},
    "Soul Drinker":     {"spirit": 80, "sd_lifesteal": 0.15, "health": 350, "cdr": 0.05},
    "Wound Fester":     {"ad": 45, "attack_speed": 0.20, "health": 300, "move": 0.3},
    "Echo Stone":       {"spirit": 80, "cdr": 0.20, "health": 250},
    "Duelist's Sash":   {"attack_speed": 0.30, "ad": 25, "health": 400},
    "Blink":            {"move": 1.0, "ad": 25, "health": 300, "cdr": 0.05},
    "Spellshredder":    {"spirit": 80, "health": 300, "cdr": 0.05, "shred": 0.15},
    "Last Stand":       {"spirit": 75, "ad_resist": 0.18, "health": 150},
    "Guardian Banner":  {"health": 450, "ad_resist": 0.12, "sd_resist": 0.12, "cdr": 0.10, "regen": 3.0,
                         "barrier": 0, "barrier_pct": 0.10},
}
import os as _os
if _os.environ.get("O2_ITEMS_V2", "1") not in ("", "0"):   # standard (Dan, Dec 12)
    for _n, _v in ITEMS_V2.items():
        ITEMS[_n].update(_v)

# Items 16-25 of each tier (drafted Dec 9 for the Support, Assassin, Marksman, Bruiser and jungle gaps; Dan approved
# building them and their rules Dec 9 and asked for them in the engine Dec 13). Every name and number is the Items
# doc's placeholder until Dan renames or tunes it. New keys:
#   heal_power   +% to heals and barriers the Hero grants from abilities and item actives (not lifesteal, regen or
#                passive item heals; PICK)
#   pen_ad/pen_sd ignore this share of the target's resist; different items add, capped at PEN_CAP
#   soul_rate    souls per second (souls only, no XP; PICK), always, alive or dead (PICK)
#   ally_regen   the nearest living allied Hero within ally_radius regains this much health per second
#   low_dmg      +% damage to Heroes below 50% health
#   hobble       basic attacks on Heroes slow by this much for hobble_time
#   thorns       Heroes that basic-attack the holder take thorns + thorns_pct x the holder's max health (Spell
#                damage, PICK, like League's Thornmail), landing the next tick
#   tenacity     stuns, roots, disarms and silences on the holder last this much less (not slows, knock-ups, tethers)
#   trooper_dmg / monster_dmg  +% damage to troopers / monsters
#   far_dmg      +% basic attack damage from beyond far_at x attack range
#   maxhp_hit    basic attacks deal this share of the target's max health as extra AD (not structures; capped at
#                maxhp_cap per hit on troopers and monsters)
#   ambush       the first basic attack on a Hero after ambush_quiet s without hitting or being hit by a Hero deals
#                this much extra AD (share of AD)
#   takedown_heal heal this share of max health on a Hero kill or assist; monster_heal the same on a monster kill
#   belt         hitting a Hero gives +belt AD and Spell Resist for belt_time, stacking belt_stacks (one stack a tick)
ITEMS_16 = {
    # ---------------- Tier 1 ----------------
    "Healer's Charm":   {"tier": 1, "heal_power": 0.12, "health": 200, "cdr": 0.05, "move": 0.3},
    "Field Rations":    {"tier": 1, "ally_regen": 4.0, "ally_radius": 12.0, "health": 300, "regen": 3.0, "cdr": 0.05},
    "Beggar's Purse":   {"tier": 1, "soul_rate": 3.0, "health": 200, "move": 0.3},
    "Stiletto":         {"tier": 1, "pen_ad": 0.10, "ad": 25, "move": 0.5},
    "Witchbane Needle": {"tier": 1, "pen_sd": 0.10, "spirit": 35, "health": 150},
    "Finisher's Edge":  {"tier": 1, "low_dmg": 0.08, "ad": 25, "move": 0.4},
    "Hobbling Bolt":    {"tier": 1, "hobble": 0.15, "hobble_time": 1.0, "attack_speed": 0.20, "ad": 15, "move": 0.3},
    "Barbed Gauntlet":  {"tier": 1, "thorns": 20.0, "thorns_pct": 0.02, "health": 300, "ad_resist": 0.10},
    "Iron Will":        {"tier": 1, "tenacity": 0.20, "health": 300, "sd_resist": 0.08, "regen": 2.0},
    "Kobold Cleaver":   {"tier": 1, "trooper_dmg": 0.30, "ad": 12, "spirit": 15, "attack_speed": 0.10, "health": 150},
    # ---------------- Tier 2 ----------------
    "Saint's Reliquary":     {"tier": 2, "heal_power": 0.15, "spirit": 40, "health": 300, "cdr": 0.10,
                              "active": "relic", "radius": 10.0, "heal_pct": 0.10, "cd": 60.0},
    "Shepherd's Crook":      {"tier": 2, "health": 450, "cdr": 0.15, "move": 0.5, "ad_resist": 0.06, "sd_resist": 0.06,
                              "active": "crook", "reach": 12.0, "move_pct": 0.20, "duration": 2.0,
                              "cd": 75.0},
    "Warhorn of Marching":   {"tier": 2, "health": 500, "move": 1.0, "ad_resist": 0.08, "sd_resist": 0.08, "cdr": 0.05,
                              "active": "warhorn", "radius": 12.0, "move_pct": 0.25, "duration": 3.0, "cd": 60.0},
    "Backstabber's Blade":   {"tier": 2, "ad": 50, "pen_ad": 0.12, "health": 200, "move": 0.5,
                              "ambush": 0.80, "ambush_quiet": 5.0},
    "Shadow Cloak":          {"tier": 2, "spirit": 65, "pen_sd": 0.15, "health": 200, "move": 0.5,
                              "active": "cloak", "duration": 2.0, "cd": 75.0},
    "Reaper's Scythe":       {"tier": 2, "ad": 50, "health": 250, "move": 0.5, "low_dmg": 0.12, "takedown_heal": 0.10},
    "Longbow of the Marches": {"tier": 2, "attack_speed": 0.40, "range": 0.15, "ad": 25, "health": 150, "move": 0.3,
                               "far_dmg": 0.15, "far_at": 0.70},
    "Trollhunter's Edge":    {"tier": 2, "ad": 35, "attack_speed": 0.30, "health": 300,
                              "maxhp_hit": 0.03, "maxhp_cap": 40.0},
    "Pit Fighter's Belt":    {"tier": 2, "ad": 40, "health": 450, "attack_speed": 0.10, "regen": 2.0, "move": 0.3,
                              "belt": 0.03, "belt_time": 4.0, "belt_stacks": 5},
    "Beastbane Harness":     {"tier": 2, "health": 450, "ad": 20, "spirit": 30, "move": 0.5,
                              "monster_dmg": 0.35, "monster_heal": 0.08},
}
ITEMS.update(ITEMS_16)
PEN_CAP = 0.25                                            # penetration from different items adds, capped at 25%
TENACITY_KINDS = ("stun", "root", "disarm", "silence")   # Items doc ruling (Dec 13): not slows, knock-ups, tethers or shreds

# Starter items (Dan, Dec 14; Items doc "Starter items"). Every Hero starts with 600 souls and buys one starter (500)
# and the Vital Tonic (100) before leaving base. Hunter's Knife and Beggar's Purse moved here from Tier 1: they start
# at 20% of their full numbers and grow evenly to full at 20:00 ("grows"); junglers and supports keep them all game.
# Blade, Ring and Shield are flat; laners sell them (and the flask) when their slots are full and they want an item.
# New keys:
#   grows        every number on the item is scaled by grow_frac(t) (20% at 0:00 -> 100% at 20:00)
#   npc_damage / npc_heal  +% damage to troopers and monsters / heal this share of that damage (Hunter's Knife)
#   flask        Vital Tonic: an active that heals flask_heal over flask_time (keeps healing through damage);
#                flask_charges charges, refilled in base
#   guard        Safeguard: when the holder's nearest allied Hero within guard_radius drops below guard_below, that
#                ally gets a barrier of guard + guard_pct x the holder's max health for guard_time (guard_cd cooldown)
#   prowl        Prowler: the first basic attack on a Hero after prowl_quiet s without hitting or being hit by a Hero
#                slows it by prowl for prowl_time
STARTERS = {
    "Blade":          {"tier": 0, "ad": 7, "ad_lifesteal": 0.04, "health": 40},
    "Ring":           {"tier": 0, "spirit": 12, "sd_lifesteal": 0.04, "health": 40},
    "Shield":         {"tier": 0, "health": 180, "ad_resist": 0.04, "sd_resist": 0.04},
    "Hunter's Knife": {"tier": 0, "grows": True, "npc_damage": 0.20, "npc_heal": 0.10, "ad": 15, "health": 150,
                       "camp_souls": 0.25},              # 1.1 (Dan, Dec 27): +25% souls from camps, flat all game
    "Beggar's Purse": {"tier": 0, "grows": True, "soul_rate": 3.0, "health": 200, "move": 0.3},
}
FLASK = "Vital Tonic"
ITEMS.pop("Hunter's Knife", None)
ITEMS.pop("Beggar's Purse", None)
ITEMS.update(STARTERS)
ITEMS[FLASK] = {"tier": 0, "cost": 100, "active": "flask", "flask_heal": 75.0, "flask_time": 5.0,
                "flask_charges": 2, "cd": 5.0}
ITEMS["Safeguard"] = {"tier": 1, "guard": 120.0, "guard_pct": 0.05, "guard_radius": 12.0, "guard_below": 0.30,
                      "guard_time": 3.0, "guard_cd": 30.0, "health": 250, "cdr": 0.05}
ITEMS["Prowler"] = {"tier": 1, "prowl": 0.25, "prowl_time": 1.5, "prowl_quiet": 5.0, "ad": 12, "spirit": 15,
                    "health": 150}
GROW_FROM, GROW_FULL_AT = 0.20, 1200.0
GROW_KEYS = ("npc_damage", "npc_heal", "ad", "health", "soul_rate", "move")
KEEPS = ("Hunter's Knife", "Beggar's Purse")              # never sold (Dan, Dec 14: kept all game for now)


def grow_frac(t):
    return GROW_FROM + (1.0 - GROW_FROM) * min(1.0, max(0.0, t) / GROW_FULL_AT)


for _n, _it in ITEMS.items():
    _it.setdefault("cost", TIER_COST[_it["tier"]])

assert sum(1 for i in ITEMS.values() if i["tier"] == 1) == 25
assert sum(1 for i in ITEMS.values() if i["tier"] == 2) == 25

# Dec 15 rebalance (Dan): ADC items lose about a quarter of their AD and attack speed, SD on items about triples, so a full
# build multiplies an ADC's and an SDC's damage by about x3 (was ADC x4.1, SDC x1.6 at level 13; tools/o2_dps_lab.py).
# Numbers are Dan's (whole AD, attack speed in halves). O2_ITEMS_DEC15=0 restores the earlier numbers.
ITEMS_DEC15 = {
    "Archmage's Orb": {"spirit": 330}, "Backstabber's Blade": {"ad": 35}, "Beastbane Harness": {"ad": 15, "spirit": 90},
    "Blink": {"ad": 18}, "Bloodthirst": {"ad": 35, "attack_speed": 0.075}, "Duelist's Sash": {"ad": 18, "attack_speed": 0.225},
    "Echo Stone": {"spirit": 240}, "Giant's Blade": {"ad": 40, "attack_speed": 0.15}, "Last Stand": {"spirit": 225},
    "Longbow of the Marches": {"ad": 18, "attack_speed": 0.30}, "Pit Fighter's Belt": {"ad": 30, "attack_speed": 0.075},
    "Reaper's Scythe": {"ad": 35}, "Saint's Reliquary": {"spirit": 120}, "Shadow Cloak": {"spirit": 195},
    "Soul Drinker": {"spirit": 240}, "Spellshredder": {"spirit": 240}, "Storm Gauntlet": {"ad": 30, "attack_speed": 0.325},
    "Trollhunter's Edge": {"ad": 25, "attack_speed": 0.225}, "Wound Fester": {"ad": 32, "attack_speed": 0.15},
    "Armor Cracker": {"ad": 15, "attack_speed": 0.075}, "Blessed Boots": {"ad": 10}, "Crystal Essence": {"spirit": 180},
    "Finisher's Edge": {"ad": 18}, "Focus Charm": {"spirit": 75}, "Hip Dagger": {"ad": 12, "attack_speed": 0.25},
    "Hobbling Bolt": {"ad": 12, "attack_speed": 0.15}, "Kobold Cleaver": {"ad": 10, "attack_speed": 0.075, "spirit": 45},
    "Leech Fang": {"ad": 15}, "Long Sight": {"ad": 12, "attack_speed": 0.15}, "Prowler": {"ad": 10, "spirit": 45},
    "Spell Siphon": {"spirit": 105}, "Squire's Sword": {"ad": 25}, "Stiletto": {"ad": 18}, "Witchbane Needle": {"spirit": 105},
    "Blade": {"ad": 5}, "Hunter's Knife": {"ad": 12}, "Ring": {"spirit": 35},
}
import os as _os15
if _os15.environ.get("O2_ITEMS_DEC15", "1") not in ("", "0"):
    for _n, _v in ITEMS_DEC15.items():
        ITEMS[_n].update(_v)

# Patch 1.2 (Dan, Dec 28): Blink trades its AD (was 18) for health (300) and cooldown reduction (5%), so any Hero can use it.
ITEMS["Blink"].update(health=420, cdr=0.10)
ITEMS["Blink"].pop("ad", None)
# Echo Stone (Dan, Dec 28): 240 -> 210 SD. It stays the cooldown item (20%), not the best at everything too.
ITEMS["Echo Stone"].update(spirit=210)
# Scorching Staff (Dan, Dec 28): the 26th Tier 2 item. An ability that damages an enemy Hero burns it for 3.5% of its max
# health as Spell Damage over 4 s; hitting it again restarts the 4 s, it never stacks with itself. Heroes only.
ITEMS["Scorching Staff"] = {"tier": 2, "cost": TIER_COST[2], "spirit": 160, "health": 375, "cdr": 0.05,
                            "scorch": 0.035, "scorch_time": 4}
# Wound Fester (Dan, Dec 28): a Support and Flex answer to healing, not a carry item. No AD or attack speed (was 32, 15%,
# 300 health, 0.3 move); the 40% healing cut for 3 s on any damage stays. Who buys it, and when: brain.fester_buyers.
ITEMS["Wound Fester"].update(health=450, move=1.0, cdr=0.15)
for _k in ("ad", "attack_speed"):
    ITEMS["Wound Fester"].pop(_k, None)
# Focused Fury (Dan, Dec 28): the 27th Tier 2 item, an SD Backstabber's Blade. After 5 s without fighting an enemy Hero, the
# first ability hit deals bonus Spell Damage equal to 25% of the holder's SD. One target, once per opening.
ITEMS["Focused Fury"] = {"tier": 2, "cost": TIER_COST[2], "spirit": 200, "pen_sd": 0.10, "health": 250, "move": 0.5,
                         "fury": 0.25, "fury_quiet": 5.0}
# After the build lab (Dan, Dec 28; numbers his): Spellshredder beat both new SD items even against Tanks, and Trollhunter's
# Edge was the best AD damage item even against carries.
ITEMS["Spellshredder"].update(spirit=190)                              # was 240
ITEMS["Scorching Staff"].update(spirit=200, scorch=0.04, scorch_time=5)  # was 160 SD, 3.5% over 4 s
ITEMS["Focused Fury"].update(fury=0.45)                                # was 0.25; SD stays 200
ITEMS["Trollhunter's Edge"].update(maxhp_hit=0.02)                     # was 0.03
