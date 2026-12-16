"""Players (Dan, Dec 14; rewritten Dec 16 for the official five skills and personalities).

A player record (Year 0 format, data/year0_pool.json): handle, pos, region, personality, overall, skills
{last_hit, aim, dodge, fighting, positioning} (0-100; pros about 55-95), age, potential, signature, pool
{Hero: comfort}, affinity {Hero: -10..+10}.

How a player's skills reach the engine for one game:
  1. comfort (Design Decisions, "Hero pools and comfort"): every skill drops by COMFORT_COST per point of comfort
     below 100 on the Hero played. Pool Heroes use their pool comfort; any other Hero in the player's position
     starts at 70, a Hero outside it at 50.
  2. affinity: every skill moves by AFFINITY_SKILL per affinity point (Dan, Dec 14: +/-10 affinity = +/-2 points).
  3. personality swing (Dan, Dec 15): one seeded shift for the whole game, the same on every skill, uniform within
     +/-SWING[personality]: Steady 5, Reserved 3, Bold 7 (Clutch and Tilty swing like Steady; their own effects need
     a series and come with the season layer).
Without a player a game plays exactly as before (every skill = the Hero's rating).
"""
import json
import os
import random

SKILLS = ("last_hit", "aim", "dodge", "fighting", "positioning")
COMFORT_COST = 0.15                   # per comfort point below 100 (Design Decisions)
COMFORT_IN_POSITION = 70.0            # a Hero in the player's position that isn't in his pool (Design Decisions)
COMFORT_OFF_POSITION = 50.0           # a Hero outside his position (Design Decisions)
AFFINITY_SKILL = 0.2                  # Dan, Dec 14: skill points per affinity point (+/-10 = +/-2)
SWING = {"Steady": 5.0, "Reserved": 3.0, "Bold": 7.0, "Clutch": 5.0, "Tilty": 5.0}     # Dan, Dec 15
FLEX_COVERS = ("Tank", "Support", "Jungle")   # Year 0 data: every Flex pool is drawn from these (no ADC/SDC)

# Personal fight lines (Dan, Dec 15): added to the start line and the stay line
START_SHIFT = {"Reserved": 0.07, "Bold": -0.07}
STAY_SHIFT = {"Reserved": 0.06, "Bold": -0.06}

_POSITIONS = {}


def hero_positions(hero):
    if not _POSITIONS:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dragnarok_heroes.json")
        _POSITIONS.update({k: tuple(v.get("positions", ())) for k, v in json.load(open(p))["heroes"].items()})
    return _POSITIONS.get(hero, ())


def player_id(player):
    return player.get("id", player.get("handle"))


def comfort(player, hero):
    """Comfort on this Hero: the pool value, else 70 in the player's position, else 50."""
    if player.get("public"):                     # public players: no pools (o2/public.py, Dan, Dec 16)
        from .public import PUBLIC_COMFORT
        return PUBLIC_COMFORT
    pool = player.get("pool", {})
    if hero in pool:
        return float(pool[hero])
    pos = player.get("pos")
    covers = FLEX_COVERS if pos == "Flex" else (pos,)
    if pos is None or any(p in covers for p in hero_positions(hero)):
        return COMFORT_IN_POSITION
    return COMFORT_OFF_POSITION


def swing(player):
    return SWING.get(player.get("personality", "Steady"), SWING["Steady"])


def form_roll(player, seed):
    """The player's form for this game: one seeded shift within +/- his personality's swing."""
    r = swing(player)
    return random.Random(f"form-{seed}-{player_id(player)}").uniform(-r, r)


def skills_for(player, hero, seed):
    """Engine skills for this game: ({skill: value}, the shift from comfort and affinity, the form roll)."""
    shift = -COMFORT_COST * max(0.0, 100.0 - comfort(player, hero)) \
        + AFFINITY_SKILL * float(player.get("affinity", {}).get(hero, 0.0))
    form = form_roll(player, seed)
    sk = {s: round(max(1.0, min(100.0, float(player["skills"][s]) + shift + form)), 2) for s in SKILLS}
    return sk, round(shift, 4), form


def start_shift(player):
    return START_SHIFT.get(player.get("personality"), 0.0) if player else 0.0


def stay_shift(player):
    return STAY_SHIFT.get(player.get("personality"), 0.0) if player else 0.0
