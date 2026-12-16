"""Public games (Dan, Dec 16; Systems Add-on item 1): real Dragnarok games played by generated public players, so
public win rates come from games, not a formula. Same kits and rules as pro play; only the players and the fight
lines differ (w.public: start 0.87, stay 0.64 early; o2/fights.py).

A public player: each of the five skills is its public average +/- up to PUBLIC_SPREAD (uniform, rolled per skill);
a personality drawn at the pro shares (Dan, Dec 16: public players get personalities too). Public players have no
Hero pools: they play every Hero at PUBLIC_COMFORT (their skills already are their level on what they pick) and
with no affinity. No macro or coordination skill for now (Dan, Dec 16).
"""
import random

PUBLIC_SKILLS = {"last_hit": 41.6, "aim": 36.8, "dodge": 38.4, "fighting": 43.2, "positioning": 39.7}  # Dan, Dec 16
PUBLIC_SPREAD = 8.0
PUBLIC_COMFORT = 100.0
PERSONALITY_SHARES = (("Steady", 0.624), ("Reserved", 0.117), ("Bold", 0.117), ("Clutch", 0.071), ("Tilty", 0.071))


def public_player(seed, team, slot):
    rng = random.Random(f"public-{seed}-{team}-{slot}")
    skills = {k: round(v + rng.uniform(-PUBLIC_SPREAD, PUBLIC_SPREAD), 1) for k, v in PUBLIC_SKILLS.items()}
    r, acc, pers = rng.random(), 0.0, "Steady"
    for name, share in PERSONALITY_SHARES:
        acc += share
        if r < acc:
            pers = name
            break
    return {"handle": f"Public{team}{slot + 1}", "personality": pers, "skills": skills, "public": True,
            "pool": {}, "affinity": {}}


def public_players(seed, size=6):
    """{"A": [6 players], "B": [6 players]} in lineup slot order, fixed by the seed."""
    return {t: [public_player(seed, t, i) for i in range(size)] for t in ("A", "B")}
