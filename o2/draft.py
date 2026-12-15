"""Random test lineups (Dan, Dec 13): each team rolls a random Hero for each position from the Heroes built so far:
1 Jungle, 1 SDC, 1 ADC, 1 Tank, 1 Support, and a flex slot that rolls Tank or Support (so 2 Tanks + 1 Support or
1 Tank + 2 Supports). No Hero twice on one team; both teams may have the same Hero. Positions come from the Hero Roster
export (data/dragnarok_heroes.json).

Lanes (Claude's picks, following the six-Hero lineup): SDC mid; the ADC takes the left lane and farms it, with the other
Tank (2 Tanks) or the other Support (2 Supports); the right lane is a Tank, who farms it, with a Support.

Second positions: a Hero rolled into a position the Roster gives it a separate build or skill order for uses that one
(POSITION_BUILDS / POSITION_SKILL_ORDER, Claude's reading of the Roster's notes).
"""
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Roster: "start ... (as a Jungler, Hunter's Knife)", "finish ... (as a Jungler, Beastbane Harness first, in place of
# Resilience)", "core ... (as a Support, Shepherd's Crook in place of Titan Carapace)", etc.
POSITION_BUILDS = {
    ("Elowen", "SDC"): ["Kobold Cleaver", "Crystal Essence", "Echo Stone", "Warhorn of Marching", "Archmage's Orb",
                        "Spellshredder", "Last Stand"],                     # Roster (Dec 15)
    ("Nia", "SDC"): ["Crystal Essence", "Archmage's Orb", "Shadow Cloak", "Spellshredder", "Echo Stone", "Last Stand"],
    ("Seira", "ADC"): ["Hip Dagger", "Long Sight", "Giant's Blade", "Storm Gauntlet", "Longbow of the Marches",
                       "Bloodthirst", "Trollhunter's Edge"],                # Roster (Dec 15)
    ("Grimstag", "Jungle"): ["Hunter's Knife", "Magic Talisman", "Titan Carapace", "Warded Bulwark", "Guardian Banner",
                             "Beastbane Harness", "Duelist's Sash"],
    ("Ivar", "Jungle"): ["Hunter's Knife", "Beastbane Harness", "Backstabber's Blade", "Giant's Blade", "Reaper's Scythe",
                         "Storm Gauntlet"],
    ("Miyabi", "Tank"): ["Squire's Sword", "Pit Fighter's Belt", "Trollhunter's Edge", "Duelist's Sash", "Titan Carapace",
                         "Bloodthirst"],
    ("Maelyn", "Support"): ["Safeguard", "Focus Charm", "Echo Stone", "Shepherd's Crook", "Guardian Banner",
                            "Warded Bulwark", "Resilience"],
}
POSITION_SKILL_ORDER = {
    ("Elowen", "SDC"): ["Skipping Stone", "Backing Choir", "Traveling Tune"],   # Roster (Dec 15)
    ("Seira", "ADC"): ["Pact's Power", "Phase Shot", "Mind's Eye"],             # Roster (Dec 15)
    ("Ivar", "Jungle"): ["Gloaming", "Barbed Bolt", "Murk Flask"],
    ("Miyabi", "Tank"): ["Flash Draw", "Echo Strike", "Stillness"],
}


def built_heroes():
    from .kits import KITS
    data = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    dummies = json.load(open(os.path.join(ROOT, "data", "test_dummies.json")))
    return [n for n in data if n != "_source" and n in KITS and n not in dummies]   # dummies never picked (Dec 14)


def pools():
    """Position -> built Heroes who can play it (Roster positions)."""
    roster = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
    out = {}
    for n in built_heroes():
        for p in roster.get(n, {}).get("positions", []):
            out.setdefault(p, []).append(n)
    return {p: sorted(v) for p, v in out.items()}


def roll_team(seed, team, exclude=()):
    """One team's lineup: [(name, lane, position)], fixed by the game's seed and the team. exclude: Heroes the other
    team already has (Dan, Dec 14: no mirror picks)."""
    rng = random.Random(f"draft-{seed}-{team}")
    pl = pools()
    taken = set()

    def pick(pos):
        choices = [n for n in pl.get(pos, []) if n not in taken]
        n = rng.choice(choices)
        if n in exclude:                      # a mirror: re-pick from the Heroes the other team doesn't have, so a
            n = rng.choice([c for c in choices if c not in exclude])   # roll with no mirror stays as before
        taken.add(n)
        return n

    jungle, sdc, adc = pick("Jungle"), pick("SDC"), pick("ADC")
    flex = rng.choice(("Tank", "Support"))
    if flex == "Tank":
        t1, t2, sup = pick("Tank"), pick("Tank"), pick("Support")
        return [(t1, "left", "Tank"), (adc, "left", "ADC"), (sdc, "mid", "SDC"), (t2, "right", "Tank"),
                (sup, "right", "Support"), (jungle, "jungle", "Jungle")], {adc, t2}
    tank, s1, s2 = pick("Tank"), pick("Support"), pick("Support")
    return [(s1, "left", "Support"), (adc, "left", "ADC"), (sdc, "mid", "SDC"), (tank, "right", "Tank"),
            (s2, "right", "Support"), (jungle, "jungle", "Jungle")], {adc, tank}


def roll_game(seed):
    """Both teams' lineups for a game (Dan, Dec 14: no mirror picks, as in a pro draft). Team A rolls as before;
    Team B rolls from the Heroes Team A didn't take. {"A": (lineup, farmers), "B": (lineup, farmers)}."""
    a = roll_team(seed, "A")
    return {"A": a, "B": roll_team(seed, "B", exclude={n for n, _, _ in a[0]})}
