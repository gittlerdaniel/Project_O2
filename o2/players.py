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
     +/-SWING[personality]: Steady 5, Reserved 3, Bold 7 (Clutch and Tilty swing like Steady).
  4. series effects (Dan, Dec 15; elimination games ruled Dec 20): Clutch +2.4 to every skill in an elimination game
     (losing the series knocks the team out of that event: play-ins, lower-bracket matches, knockout rounds) and in
     every grand final; Tilty -2.4 to every skill for the rest of a series after losing a game in it. The game
     function sets player["_series_mod"] from series_mod() on a per-game copy of the player.
Without a player a game plays exactly as before (every skill = the Hero's rating).
"""
import json
import os
import random

SKILLS = ("last_hit", "aim", "dodge", "fighting", "positioning")
COMFORT_COST = 0.15                   # per comfort point below 100 (Design Decisions)
COMFORT_IN_POSITION = 75.0            # a Hero in the player's position that isn't in his pool (Dan, Dec 29; was 70)
COMFORT_OFF_POSITION = 50.0           # a Hero outside his position (Design Decisions)
AFFINITY_SKILL = 0.2                  # Dan, Dec 14: skill points per affinity point (+/-10 = +/-2)
SWING = {"Steady": 5.0, "Reserved": 3.0, "Bold": 7.0, "Clutch": 5.0, "Tilty": 5.0}     # Dan, Dec 15
FLEX_COVERS = ("Tank", "Support")   # Dan, Dec 29: Flex is always a second Tank or Support, as in the draft (Jungle was here too)

CLUTCH_BONUS = 2.4                    # Dan, Dec 15
TILTY_PENALTY = 2.4                   # Dan, Dec 15


def series_mod(player, ctx, team_name):
    """Clutch / Tilty shift for this game. ctx: the game's ctx from o2/season.py (elim, series_lost)."""
    p = player.get("personality")
    if p == "Clutch" and ctx.get("elim"):
        return CLUTCH_BONUS
    if p == "Tilty" and (ctx.get("series_lost") or {}).get(team_name, 0) > 0:
        return -TILTY_PENALTY
    return 0.0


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
    """Comfort on this Hero: the pool value, else his comfort_extra value, else 75 in his position, else 50. Never
    under 75 in his position."""
    if player.get("public"):                     # public players: no pools (o2/public.py, Dan, Dec 16)
        from .public import PUBLIC_COMFORT
        return PUBLIC_COMFORT
    pool = player.get("pool", {})
    if hero in pool:
        return float(pool[hero])
    pos = player.get("pos")
    covers = FLEX_COVERS if pos == "Flex" else (pos,)
    low = COMFORT_IN_POSITION if pos is None or any(p in covers for p in hero_positions(hero)) else COMFORT_OFF_POSITION
    extra = player.get("comfort_extra", {})     # Heroes worked on outside the pool (o2/comfort.py, Dec 20)
    return max(low, float(extra.get(hero, low)))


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
    form = form_roll(player, seed) + float(player.get("_series_mod", 0.0))
    sk = {s: round(max(1.0, min(100.0, float(player["skills"][s]) + shift + form)), 2) for s in SKILLS}
    return sk, round(shift, 4), form


def start_shift(player):
    return START_SHIFT.get(player.get("personality"), 0.0) if player else 0.0


def stay_shift(player):
    return STAY_SHIFT.get(player.get("personality"), 0.0) if player else 0.0
