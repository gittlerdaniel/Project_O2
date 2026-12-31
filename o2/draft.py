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
POSITION_BUILDS = {                       # Hero Roster, second positions (Dec 15 sync; see kits_o2.BUILDS_O2)
    ("Elowen", "SDC"): ["Kobold Cleaver", "Crystal Essence", "Echo Stone", "Warhorn of Marching", "Archmage's Orb",
        "Spellshredder", "Last Stand"],
    ("Ivar", "ADC"): ["Long Sight", "Backstabber's Blade", "Giant's Blade", "Longbow of the Marches", "Reaper's Scythe", "Storm Gauntlet"],
    ("Maelyn", "Support"): ["Hearty Charm", "Focus Charm", "Echo Stone", "Shepherd's Crook", "Guardian Banner", "Warded Bulwark"],
    ("Miyabi", "Jungle"): ["Beastbane Harness", "Trollhunter's Edge", "Duelist's Sash", "Bloodthirst"],
    ("Seira", "ADC"): ["Hip Dagger", "Long Sight", "Giant's Blade", "Storm Gauntlet", "Trollhunter's Edge", "Bloodthirst",
        "Longbow of the Marches"],                    # 1.3 (Dan, Dec 30): Trollhunter's third, Longbow last
}
POSITION_SKILL_ORDER = {
    ("Elowen", "SDC"): ["Skipping Stone", "Backing Choir", "Traveling Tune"],   # Roster (Dec 15)
    ("Seira", "ADC"): ["Pact's Power", "Phase Shot", "Mind's Eye"],             # Roster (Dec 15)
    ("Ivar", "ADC"): ["Barbed Bolt", "Gloaming", "Murk Flask"],             # Dan, Dec 15: ADC is his second position
    ("Miyabi", "Jungle"): ["Echo Strike", "Flash Draw", "Stillness"],       # Dan, Dec 15: Jungle is his second position
}

# Hybrid Heroes (Dan, Dec 16): each game rolls the build, 50/50, fixed by the game's seed, the team and the Hero. The
# lists follow the Roster's "Build and skill order" table (early buys, core, finish) for each position and build.
STYLE_BUILDS = {
    # 1.3 (Dan, Dec 31): as a Tank she rushes one damage item, then builds tank items the rest of the game
    ("Perra", "Tank", "AD"): ["Squire's Sword", "Hearty Charm", "Pit Fighter's Belt", "Titan Carapace", "Resilience",
        "Guardian Banner", "Warded Bulwark"],
    ("Perra", "Tank", "SD"): ["Crystal Essence", "Iron Will", "Soul Drinker", "Titan Carapace", "Resilience",
        "Guardian Banner", "Warded Bulwark"],
    ("Perra", "Jungle", "AD"): ["Squire's Sword", "Hip Dagger", "Beastbane Harness", "Bloodthirst", "Trollhunter's Edge",
        "Duelist's Sash"],
    ("Perra", "Jungle", "SD"): ["Squire's Sword", "Hip Dagger", "Beastbane Harness", "Archmage's Orb", "Soul Drinker",
        "Duelist's Sash"],
}
STYLE_SKILL_ORDER = {
    ("Perra", "AD"): ["Talon Strike", "Chi Guardian", "Wingbeat"],     # Roster: Talon Strike (AD) first
    ("Perra", "SD"): ["Chi Guardian", "Talon Strike", "Wingbeat"],     # Roster: Chi Guardian (SD) first
}
HYBRIDS = sorted({k[0] for k in STYLE_BUILDS})


def roll_style(name, pos, seed, team):
    """A hybrid Hero's build for one game: (style, build list, skill order names), or None for everyone else.
    Its own random stream, so no other roll in the game changes. Test switch O2_STYLE=AD or SD (Dan, Dec 31): every
    hybrid plays that build, to compare the two on the same games."""
    if name not in HYBRIDS:
        return None
    style = random.Random(f"style-{seed}-{team}-{name}").choice(("AD", "SD"))
    if os.environ.get("O2_STYLE") in ("AD", "SD"):
        style = os.environ["O2_STYLE"]
    return style, STYLE_BUILDS.get((name, pos, style)), STYLE_SKILL_ORDER.get((name, style))


def unlocked_for_test():
    """Test switch O2_UNLOCK (Dan, Dec 16): Heroes that play as if released, for launch batches before their patch,
    e.g. O2_UNLOCK=Flynn,Crucible,Hildy. data/live_roster.json is never changed by it."""
    return {h.strip() for h in os.environ.get("O2_UNLOCK", "").split(",") if h.strip()}


def locked_heroes():
    """Heroes in the engine but not released yet (data/live_roster.json), less any unlocked by O2_UNLOCK."""
    lr = os.path.join(ROOT, "data", "live_roster.json")
    locked = set(json.load(open(lr)).get("locked", [])) if os.path.exists(lr) else set()
    return locked - unlocked_for_test()


def built_heroes(include_locked=False):
    from .kits import KITS
    data = json.load(open(os.path.join(ROOT, "data", "o2_heroes.json")))
    dummies = json.load(open(os.path.join(ROOT, "data", "test_dummies.json")))
    locked = set() if include_locked else locked_heroes()       # Dec 16: Heroes in the engine but not released yet
    return [n for n in data if n != "_source" and n in KITS and n not in dummies   # dummies never picked (Dec 14)
            and n not in locked]


SECOND_POSITION_WEIGHT = 0.6     # Dan, Dec 15: draft weight of a Hero in their second position (first = 1)


_FIRST = {}
_ALL_POS = {}


def _first_position(name):
    if not _FIRST:
        roster = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
        _FIRST.update({n: (r.get("positions") or [None])[0] for n, r in roster.items()})
    return _FIRST.get(name)


def _positions(name):
    """Every Roster position of a Hero, in Roster order (Dec 19)."""
    if not _ALL_POS:
        roster = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
        _ALL_POS.update({n: list(r.get("positions") or [None]) for n, r in roster.items()})
    return _ALL_POS.get(name) or [None]


def pools():
    """Position -> built Heroes who can play it (Roster positions)."""
    roster = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
    out = {}
    for n in built_heroes():
        for p in roster.get(n, {}).get("positions", []):
            out.setdefault(p, []).append(n)
    return {p: sorted(v) for p, v in out.items()}


def roll_team(seed, team, exclude=(), force=()):
    """One team's lineup: [(name, lane, position)], fixed by the game's seed and the team. exclude: Heroes the other
    team already has (Dan, Dec 14: no mirror picks). force (Dec 16, featured Heroes): Heroes this team must play,
    each in one of its Roster positions when that slot comes up (one that can't be placed is left out). Dec 19 (Dan,
    Year 1 release check): a featured Hero with two positions takes either one at random, so both get tested (Perra
    was always forced in as a Tank)."""
    rng = random.Random(f"draft-{seed}-{team}")
    pl = pools()
    taken = set()
    force = [h for h in force if h not in exclude]
    fpos = {}
    for h in force:
        ps = _positions(h)
        fpos[h] = random.Random(f"featpos-{seed}-{team}-{h}").choice(ps) if len(ps) > 1 else _first_position(h)
        if os.environ.get("O2_FEATURE_POS") in ps:         # test switch (Dan, Dec 31): featured Heroes play here
            fpos[h] = os.environ["O2_FEATURE_POS"]

    def weighted(cands, pos):
        """Dan, Dec 15: a Hero in their second Roster position counts SECOND_POSITION_WEIGHT of a full pick."""
        ws = [1.0 if _first_position(c) == pos else SECOND_POSITION_WEIGHT for c in cands]
        return rng.choices(cands, weights=ws)[0]

    def pick(pos):
        f = next((h for h in force if h not in taken and fpos[h] == pos), None)
        if f is not None:
            taken.add(f)
            return f
        choices = [n for n in pl.get(pos, []) if n not in taken and n not in force]
        n = weighted(choices, pos)
        if n in exclude:                      # a mirror: re-pick from the Heroes the other team doesn't have
            n = weighted([c for c in choices if c not in exclude], pos)
        taken.add(n)
        return n

    jungle, sdc, adc = pick("Jungle"), pick("SDC"), pick("ADC")
    flex = rng.choice(("Tank", "Support"))
    if force:                                 # a featured second Tank or Support decides the flex slot
        want = [fpos[h] for h in force if h not in taken and fpos[h] in ("Tank", "Support")]
        if want.count("Tank") > 1:            # two featured Tanks need the 2-Tank lineup (and two Supports the other)
            flex = "Tank"
        elif want.count("Support") > 1:
            flex = "Support"
    if flex == "Tank":
        t1, t2, sup = pick("Tank"), pick("Tank"), pick("Support")
        return [(t1, "left", "Tank"), (adc, "left", "ADC"), (sdc, "mid", "SDC"), (t2, "right", "Tank"),
                (sup, "right", "Support"), (jungle, "jungle", "Jungle")], {adc, t2}
    tank, s1, s2 = pick("Tank"), pick("Support"), pick("Support")
    return [(s1, "left", "Support"), (adc, "left", "ADC"), (sdc, "mid", "SDC"), (tank, "right", "Tank"),
            (s2, "right", "Support"), (jungle, "jungle", "Jungle")], {adc, tank}


FEATURE_SHARE = 0.5    # Dan, Dec 16: a featured Hero (changed or new this patch) is in about half the batch games


def roll_game(seed, featured=None):
    """Both teams' lineups for a game (Dan, Dec 14: no mirror picks, as in a pro draft). Team A rolls as before;
    Team B rolls from the Heroes Team A didn't take. {"A": (lineup, farmers), "B": (lineup, farmers)}.
    featured (Dec 16; O2_FEATURE): each listed Hero joins this game with chance FEATURE_SHARE, on a random team."""
    duel = [h for h in os.environ.get("O2_DUEL", "").split(",") if h.strip()]
    if len(duel) == 2:                          # Dan, Dec 27: two Heroes face each other every game, the rest random;
        x, y = duel if seed % 2 else duel[::-1]                                     # they trade sides by seed
        a = roll_team(seed, "A", exclude={y}, force=[x])
        return {"A": a, "B": roll_team(seed, "B", exclude={n for n, _, _ in a[0]}, force=[y])}
    if not featured:
        a = roll_team(seed, "A")
        return {"A": a, "B": roll_team(seed, "B", exclude={n for n, _, _ in a[0]})}
    frng = random.Random(f"feature-{seed}")
    force = {"A": [], "B": []}
    share = float(os.environ.get("O2_FEATURE_SHARE", FEATURE_SHARE))   # Dan, Dec 17: 1 = in every game (focused batch)
    side = os.environ.get("O2_FEATURE_TEAM", "")                     # "A" or "B" pins the side; empty = random side
    for h in sorted(featured):
        if h in built_heroes() and frng.random() < share:
            t = frng.choice("AB")
            force[side if side in ("A", "B") else t].append(h)
    a = roll_team(seed, "A", exclude=set(force["B"]), force=force["A"])     # Dec 31: A can't roll B's featured Hero
    return {"A": a, "B": roll_team(seed, "B", exclude={n for n, _, _ in a[0]}, force=force["B"])}
