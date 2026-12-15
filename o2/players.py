"""Players (Dan, Dec 14; design handoff "player, coach and season systems", section 1-2).

A player carries five ratings (0-100; pros mostly 55-95): Mechanics, Laning, Teamfighting, Game sense and
Consistency, plus per-Hero comfort (50-100) and a hidden per-Hero affinity (about -10 to +10).

How a player's ratings reach the engine for one game (step 1, Dec 14):
  1. comfort: every rating drops by COMFORT_COST per point of comfort below 100 on the Hero played (design value).
  2. affinity: every rating moves by AFFINITY_SKILL per affinity point (PICK: the design says "a small direct
     bonus or penalty"; +/-10 affinity = +/-2 points).
  3. consistency: one seeded shift for the whole game, the same on every skill, uniform within +/-form_range(c)
     (PICK, Dan agreed Dec 14: +/-1.6 at Consistency 95, +/-6.8 at 55).
  4. the engine's skills: Mechanics -> aim and dodge; Laning -> last_hit; Teamfighting -> fighting (reading a
     fight) and positioning (backing off in time). Game sense drives nothing yet (flagged: rotations, roams and
     objective timing are fixed team rules until the coach and player AI make them decisions).

Without players a game plays exactly as before (every skill = the team rating).
"""
import random

RATINGS = ("mechanics", "laning", "teamfighting", "game_sense", "consistency")
SKILL_FROM = {"aim": "mechanics", "dodge": "mechanics", "last_hit": "laning",
              "fighting": "teamfighting", "positioning": "teamfighting"}
NOT_LIVE = ("game_sense",)            # stored and shown, drives nothing in a game yet (Dan's rule: flag, don't fake)
COMFORT_COST = 0.15                   # per comfort point below 100 (design handoff)
COMFORT_DEFAULT = 70.0                # a Hero in the player's position that isn't in the pool (design handoff)
AFFINITY_SKILL = 0.2                  # PICK: skill points per affinity point
FORM_AT_95, FORM_AT_55 = 1.6, 6.8     # PICK (Dan, Dec 14): half-width of the per-game shift


def form_range(consistency):
    """Half-width of the per-game shift: 1.6 at Consistency 95, 6.8 at 55, straight line between (and beyond,
    never below 0)."""
    c = float(consistency)
    return max(0.0, FORM_AT_95 + (95.0 - c) * (FORM_AT_55 - FORM_AT_95) / 40.0)


def form_roll(player, seed):
    """The player's form for this game: one seeded shift, fixed by the game's seed and the player."""
    r = form_range(player["ratings"]["consistency"])
    return random.Random(f"form-{seed}-{player['id']}").uniform(-r, r)


def game_ratings(player, hero, seed):
    """The five ratings as they play this game on this Hero (comfort, affinity, then the form roll)."""
    comfort = float(player.get("comfort", {}).get(hero, COMFORT_DEFAULT))
    aff = float(player.get("affinity", {}).get(hero, 0.0))
    shift = -COMFORT_COST * max(0.0, 100.0 - comfort) + AFFINITY_SKILL * aff
    form = form_roll(player, seed)
    out = {}
    for k in RATINGS:
        v = float(player["ratings"][k]) + shift + (form if k != "consistency" else 0.0)
        out[k] = max(1.0, min(100.0, v))
    return out, form


def skills_for(player, hero, seed):
    """Engine skills for this game: {skill: value}, plus the game ratings and the form roll (for the log)."""
    gr, form = game_ratings(player, hero, seed)
    return {s: round(gr[r], 2) for s, r in SKILL_FROM.items()}, gr, form
