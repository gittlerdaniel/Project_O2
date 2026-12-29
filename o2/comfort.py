"""Comfort over the season (Dan, Dec 20 spec section 3; Design Decisions "Hero pools and comfort", comfort rates).

Comfort (50-100) is read in games by o2/players.py comfort(): the player's pool first, then "comfort_extra" (Heroes he
has worked on that aren't in his pool), then 75 in his position or 50 outside it (75 since Dec 29; was 70). A Hero joins the pool at 85 and
leaves below 80.

Gains: official game +0.62; BvT-TV game +0.31; monthly practice of 2 Heroes, +1.7 each.
Multipliers on every gain: age 21 and under x1.25, 22-25 x1.0, 26+ x0.8; coach Development x(1 + (Dev - 64) / 100)
(no coach: x1.0); a new Hero x3 for its first two months after release.
Cap: 92 + 0.8 x affinity (84 at -10, 100 at +10); gains halve within 5 of the cap; comfort above the cap stays but
doesn't grow.
Decay, monthly: an unplayed Hero (no official, BvT-TV or practice game that month) loses 1, never below 75 for a Hero
in the player's position; with more than 5 Heroes in his pool, every unplayed Hero past his top 5 loses 2.3 instead.
Decay applies above the cap too.
New Heroes: every player rolls an affinity with it (the Year 0 roll: about normal, spread 4.5, kept within -10..+10).
Players in a matching position get a real start, like the Year 0 Heroes had (Dan, Dec 29: a flat 70 meant hardly anyone
ever learned a new Hero): 84.6 + 1.2 x affinity + 0.3 x (overall - the average player on a team), between 75 and the
player's cap. 85+ joins his pool at once. Players out of position start at 50.
Hiatus rust: 1 per month away on every Hero, with the same floors.

Practice pick (Claude's reading of "weighted toward pool Heroes with lower comfort, new Heroes x3, Heroes strong on
the patch x1.4", flagged for Dan): candidates are the player's pool Heroes and every other Hero in his position; a pool
Hero weighs 1 + (100 - comfort) / 10, any other candidate 1; x3 for a Hero in its first two months, x1.4 for a Hero
whose public win rate this month is above 50%; two different Heroes are drawn.
"""
import random

from .players import COMFORT_IN_POSITION, COMFORT_OFF_POSITION, FLEX_COVERS, comfort, hero_positions

OFFICIAL_GAIN, BVT_GAIN, PRACTICE_GAIN, PRACTICE_HEROES = 0.62, 0.31, 1.7, 2
JOIN, LEAVE = 85.0, 80.0
NEW_HERO_X, NEW_HERO_MONTHS = 3.0, 2
CAP_BASE, CAP_PER_AFFINITY, HALF_WITHIN = 92.0, 0.8, 5.0
DECAY, SOFT_DECAY, SOFT_CAP = 1.0, 2.3, 5
STRONG_X, STRONG_LINE = 1.4, 50.0
AFFINITY_SPREAD = 4.5
START_BASE, START_AFFINITY, START_SKILL = 84.6, 1.2, 0.3     # a new Hero's first comfort (Dan, Dec 29)


def in_position(player, hero):
    pos = player.get("pos")
    covers = FLEX_COVERS if pos == "Flex" else (pos,)
    return any(p in covers for p in hero_positions(hero))


def floor(player, hero):
    return COMFORT_IN_POSITION if in_position(player, hero) else COMFORT_OFF_POSITION


def cap(player, hero):
    return CAP_BASE + CAP_PER_AFFINITY * float(player.get("affinity", {}).get(hero, 0.0))


def age_x(player):
    a = player["age"]
    return 1.25 if a <= 21 else 1.0 if a <= 25 else 0.8


def set_comfort(player, hero, value):
    """Store a comfort value and move the Hero in or out of the pool (joins at 85, leaves below 80)."""
    pool = player.setdefault("pool", {})
    extra = player.setdefault("comfort_extra", {})
    value = round(max(COMFORT_OFF_POSITION, min(100.0, value)), 2)
    if hero in pool:
        if value < LEAVE:
            pool.pop(hero)
            extra[hero] = value
        else:
            pool[hero] = value
    elif value >= JOIN:
        extra.pop(hero, None)
        pool[hero] = value
    else:
        extra[hero] = value


def gain(player, hero, base, coach_dev=None, new_hero=False):
    """Add one gain to a player's comfort on a Hero, with every multiplier, the cap and the halving."""
    c = comfort(player, hero)
    top = cap(player, hero)
    if c >= top:
        return c
    g = base * age_x(player) * (1.0 + ((coach_dev if coach_dev is not None else 64.0) - 64.0) / 100.0)
    if new_hero:
        g *= NEW_HERO_X
    if c >= top - HALF_WITHIN:
        g *= 0.5
    set_comfort(player, hero, min(top, c + g))
    return comfort(player, hero)


def decay(player, played, months=1):
    """Monthly decay of every Hero he holds comfort on that he didn't play (played: set of Heroes)."""
    pool = player.get("pool", {})
    top5 = set(sorted(pool, key=lambda h: -pool[h])[:SOFT_CAP]) if len(pool) > SOFT_CAP else set(pool)
    for hero in list(pool) + list(player.get("comfort_extra", {})):
        if hero in played:
            continue
        step = SOFT_DECAY if hero in pool and hero not in top5 else DECAY
        c = comfort(player, hero)
        set_comfort(player, hero, max(floor(player, hero), c - step * months))
    extra = player.get("comfort_extra", {})
    for hero in [h for h, v in extra.items() if v <= floor(player, h) + 1e-9]:
        extra.pop(hero)                          # back at the default: nothing to remember


def roll_affinity(rng):
    return round(max(-10.0, min(10.0, rng.gauss(0.0, AFFINITY_SPREAD))), 1)


def release(players, hero, year):
    """A new Hero: every player rolls an affinity with it (its start comfort comes from give_start)."""
    for h, p in players.items():
        p.setdefault("affinity", {})
        if hero not in p["affinity"]:
            p["affinity"][hero] = roll_affinity(random.Random(f"affinity-{year}-{hero}-{h}"))


def new_hero_start(player, hero, average):
    """The comfort a player in position starts a new Hero with (see the module note)."""
    x = START_BASE + START_AFFINITY * float(player.get("affinity", {}).get(hero, 0.0)) \
        + START_SKILL * (float(player.get("overall", average)) - average)
    return max(COMFORT_IN_POSITION, min(cap(player, hero), x))


def give_start(players, hero, average):
    """Give every player in position his start on a new Hero; anyone who already knows it better keeps what he has."""
    for p in players.values():
        if in_position(p, hero):
            x = new_hero_start(p, hero, average)
            if x > comfort(p, hero):
                set_comfort(p, hero, x)


def drop_flex_junglers(players):
    """Flex counted Jungle too until Dec 29, so some Flex players hold comfort on Heroes they can never draft: remove it."""
    for p in players.values():
        if p.get("pos") == "Flex":
            for held in (p.get("pool", {}), p.get("comfort_extra", {})):
                for h in [h for h in held if "Jungle" in hero_positions(h) and not in_position(p, h)]:
                    held.pop(h)


def practice_pick(player, heroes, new_heroes, strong, rng):
    """Two different Heroes to practice this month (see the module note)."""
    pool = player.get("pool", {})
    cands = {}
    for h in heroes:
        if h in pool:
            w = 1.0 + (100.0 - pool[h]) / 10.0
        elif in_position(player, h):
            w = 1.0
        else:
            continue
        if h in new_heroes:
            w *= NEW_HERO_X
        if h in strong:
            w *= STRONG_X
        cands[h] = w
    out = []
    for _ in range(min(PRACTICE_HEROES, len(cands))):
        names = sorted(cands)
        pick = rng.choices(names, weights=[cands[n] for n in names])[0]
        out.append(pick)
        cands.pop(pick)
    return out
