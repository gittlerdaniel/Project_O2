"""The drafter (Dan, Dec 16; Pro Play "Bans", Design Decisions "Meta read"): bans and picks for a real lineup, then a
real engine game. Replaces the random lineup roll for season games (balance batches keep the random roll).

Order (official): 2 bans each (blue, red, blue, red), 3 picks each (blue, red, red, blue, blue, red), 1 ban each
(red, blue), last 3 picks each (red, blue, blue, red, red, blue). BvT-TV: 2 bans each, both in the first phase.

A team values a Hero by (Pro Play "Bans"):
  * its own meta read of the Hero's strength (win % in Dan's balance batch, lagging after a patch; MetaRead),
  * its player's comfort on the Hero in that position,
  * for bans: how much the opponent would want it, plus the opponent players' signature Heroes,
  * its coach's Drafting: better drafters pick and ban more sharply (a lower "temperature" on the choice) and read
    the meta closer to the truth (MetaRead's weekly catch-up).
Value is in win-% points: (read - 50) + COMFORT_W x (comfort - 100). The choice is a seeded weighted draw over the
team's 6 best options, weight exp(value / temperature), so drafts vary but lean hard toward the best options.

PICKS (Claude's numbers, flagged for Dan): COMFORT_W, SIGNATURE_BAN, the temperature range, and the Drafting scale
for the read's catch-up between the three points Dan gave (16.4% / 23.7% / 31.9%).
"""
import json
import math
import os
import copy
import random

from .meta import SIGNATURE_PICK, comp_fit
from .players import comfort, hero_positions

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSITIONS = ("ADC", "SDC", "Tank", "Jungle", "Support", "Flex")
OFFICIAL = [("ban", "B"), ("ban", "R"), ("ban", "B"), ("ban", "R"),
            ("pick", "B"), ("pick", "R"), ("pick", "R"), ("pick", "B"), ("pick", "B"), ("pick", "R"),
            ("ban", "R"), ("ban", "B"),
            ("pick", "R"), ("pick", "B"), ("pick", "B"), ("pick", "R"), ("pick", "R"), ("pick", "B")]
BVT = OFFICIAL[:10] + OFFICIAL[12:]
COMFORT_W = 0.12          # PICK: win-% points per comfort point below 100 (a 70-comfort Hero costs 3.6)
SIGNATURE_BAN = 1.7       # PICK: extra ban value on an opponent player's signature Hero
TEMP_AT = ((40, 1.2), (95, 0.45))         # PICK: choice temperature (win-% points) at Drafting 40 and 95
TOP_OPTIONS = 6           # PICK: a team chooses among its 6 best options (keeps long tails of poor options out)
READ_AT = ((40, 0.164), (64, 0.237), (95, 0.319))   # Dan, Dec 15: weekly catch-up at worst / average / best Drafting
MOVE_A_WEEK = 0.6          # Dan, Dec 25 ("a huge red flag"): with no patch to a Hero, a team's rating of him moves at most
                           # this many win-% points a week, so the meta drifts and never flips overnight (PICK: the number)
BVT_READ_BONUS = 0.068    # Dan, Dec 15: + to a week's catch-up per week the team has played the Hero in BvT-TV
PRIOR_GAMES = 300.0       # Dan, Dec 25: a poor run must not make a viable Hero unpickable, so batch win rates are pulled
                          # toward 50% as if they had this many 50% games (was 23.6; PICK: the number)


def _interp(points, x):
    x = max(points[0][0], min(points[-1][0], float(x)))
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def temperature(drafting):
    return _interp(TEMP_AT, drafting)


def catch_up(drafting):
    return _interp(READ_AT, drafting)


def fits(hero, pos):
    """Can this Hero fill this lineup position? Flex = a second Tank or Support (the engine's flex slot)."""
    hp = hero_positions(hero)
    return any(p in ("Tank", "Support") for p in hp) if pos == "Flex" else pos in hp


# ---------------- true strength and the meta read ----------------
def strength_from(record):
    """{Hero: {"games", "wins"}} from balance batches -> {Hero: win %}. New games move a Hero from his "prior" (his rating
    before them; 50 when he has none) as if that rating were worth PRIOR_GAMES games."""
    return {h: (100.0 * r["wins"] + r.get("prior", 50.0) * PRIOR_GAMES) / (r["games"] + PRIOR_GAMES)
            for h, r in record.items()}


START_ERROR_AT = ((40, 4.7), (64, 3.1), (95, 1.6))   # PICK (Dan, Dec 16: "a sense of what's strong, not 100%"):
                                                     # Year 1 starting read = truth +/- up to this, by Drafting


def start_read(truth, drafting, team_name, year=1):
    """A team's read at the start of a year: each Hero's true strength +/- a seeded error (uniform, up to
    START_ERROR_AT for its coach's Drafting). The weekly catch-up then shrinks the error."""
    import random as _r
    e = _interp(START_ERROR_AT, drafting)
    rng = _r.Random(f"start-read-{year}-{team_name}")
    return {h: t + rng.uniform(-e, e) for h, t in sorted(truth.items())}


class MetaRead:
    """One team's read of every Hero's strength (win %). week() closes part of the gap to the truth."""

    def __init__(self, truth, drafting, start=None):
        self.read = dict(start if start is not None else truth)
        self.drafting = drafting
        self.bvt_weeks = {}           # Hero -> weeks played in BvT-TV since its last change
        self.own, self.pro, self.trust = {}, {}, 0.0        # o2/meta.py, set before each week (o2/year.py)

    def rating(self, hero):
        """What the team thinks this Hero is worth (win %): the general meta + its own view + recent pro results."""
        return self.read.get(hero, 50.0) + getattr(self, "own", {}).get(hero, 0.0) + \
            getattr(self, "pro", {}).get(hero, 0.0)

    def patch(self, changed):
        """A patch: the changed Heroes' reads stay where they are (the old value) and their BvT count restarts."""
        for h in changed:
            self.bvt_weeks.pop(h, None)

    def week(self, truth, played_in_bvt=(), patched=()):
        """One week: each read closes catch_up(Drafting) of its gap, + BVT_READ_BONUS per BvT week on that Hero."""
        for h in played_in_bvt:
            self.bvt_weeks[h] = self.bvt_weeks.get(h, 0) + 1
        base = catch_up(self.drafting)
        for h, t in truth.items():
            r = self.read.get(h, t)
            k = min(1.0, base + BVT_READ_BONUS * self.bvt_weeks.get(h, 0))
            move = k * (t - r)
            if h not in patched:
                move = max(-MOVE_A_WEEK, min(MOVE_A_WEEK, move))
            self.read[h] = r + move


# ---------------- the draft ----------------
def _matching_ok(slots, pool):
    """Can every open slot (side, position) of both teams still get a different Hero from the shared pool?
    (small bipartite matching; both teams draw from one pool, no mirror picks)"""
    slots = list(slots)
    match = {}

    def try_slot(k, seen):
        for h in pool:
            if h in seen or not fits(h, slots[k][1]):
                continue
            seen.add(h)
            if h not in match or try_slot(match[h], seen):
                match[h] = k
                return True
        return False

    return all(try_slot(k, set()) for k in range(len(slots)))


def draft(blue, red, ctx, data, reads, legal):
    """blue, red: team records (o2/season.py). reads: {team name: MetaRead}. legal: Heroes allowed in this event.
    Returns {"bans": [(side, Hero)], "picks": [(side, Hero, position)], "B": {position: Hero}, "R": {...}}."""
    order = BVT if ctx.get("event") == "BvT-TV" else OFFICIAL
    rng = random.Random("draft-" + "|".join(str(ctx.get(k)) for k in ("year", "event", "stage", "week", "game_no"))
                        + f"|{blue['name']}|{red['name']}")
    teams = {"B": blue, "R": red}
    players = {s: {p: data["players"][h] for p, h in teams[s]["starters"].items()} for s in "BR"}
    drafting = {s: (data["coaches"].get(teams[s].get("coach")) or {}).get("drafting", 64.0) for s in "BR"}
    pool = set(legal)
    filled = {"B": {}, "R": {}}
    out = {"bans": [], "picks": []}

    def value(side, hero, pos, judge):
        r = reads[teams[judge]["name"]].rating(hero) if teams[judge]["name"] in reads else 50.0
        return (r - 50.0) + COMFORT_W * (comfort(players[side][pos], hero) - 100.0)

    faith = {s: getattr(reads[t["name"]], "trust", 0.0) if t["name"] in reads else 0.0 for s, t in teams.items()}

    def pick_value(side, hero, pos):
        """Dan, Dec 25: the rating and the player's comfort, + team comp, + a bonus on his signature."""
        sig = SIGNATURE_PICK * faith[side] if players[side][pos].get("signature") == hero else 0.0
        return value(side, hero, pos, side) + comp_fit(hero, pos, filled[side]) + sig

    def feasible(after_pool, after_filled):
        return _matching_ok([(s, p) for s in "BR" for p in POSITIONS if p not in after_filled[s]], after_pool)

    def choose(options, temp):
        options = sorted(options, key=lambda o: -o[1])[:TOP_OPTIONS]
        top = options[0][1]
        ws = [math.exp((v - top) / temp) for _, v in options]
        return options[rng.choices(range(len(options)), weights=ws)[0]][0]

    for act, side in order:
        other = "R" if side == "B" else "B"
        temp = temperature(drafting[side])
        opts = []
        if act == "ban":
            sig = {pl["signature"] for p, pl in players[other].items() if p not in filled[other]}
            for h in sorted(pool):
                if not feasible(pool - {h}, filled):
                    continue
                best = max((value(other, h, p, side) for p in POSITIONS if p not in filled[other] and fits(h, p)),
                           default=None)
                if best is None:
                    continue
                opts.append((h, best + (SIGNATURE_BAN if h in sig else 0.0)))
            if not opts:
                continue
            h = choose(opts, temp)
            pool.discard(h)
            out["bans"].append((side, h))
        else:
            for h in sorted(pool):
                for p in POSITIONS:
                    if p in filled[side] or not fits(h, p):
                        continue
                    nf = {s: dict(filled[s]) for s in "BR"}
                    nf[side][p] = h
                    if feasible(pool - {h}, nf):
                        opts.append(((h, p), pick_value(side, h, p)))
            h, p = choose(opts, temp)
            pool.discard(h)
            filled[side][p] = h
            out["picks"].append((side, h, p))
    out["B"], out["R"] = filled["B"], filled["R"]
    return out


def lineup(filled, team):
    """{position: Hero} + the team record -> the engine's lineup [(Hero, lane, position)], its farmers, and the
    players in slot order. Flex plays a second Tank or Support, laning with the ADC (as the random roll does)."""
    flex_hero = filled["Flex"]
    hp = hero_positions(flex_hero)
    flex_as = "Tank" if "Tank" in hp and ("Support" not in hp or hp.index("Tank") < hp.index("Support")) else "Support"
    st = team["starters"]
    if flex_as == "Tank":
        rows = [(filled["Flex"], "left", "Tank", st["Flex"]), (filled["ADC"], "left", "ADC", st["ADC"]),
                (filled["SDC"], "mid", "SDC", st["SDC"]), (filled["Tank"], "right", "Tank", st["Tank"]),
                (filled["Support"], "right", "Support", st["Support"]),
                (filled["Jungle"], "jungle", "Jungle", st["Jungle"])]
        farm = {filled["ADC"], filled["Tank"]}
    else:
        rows = [(filled["Flex"], "left", "Support", st["Flex"]), (filled["ADC"], "left", "ADC", st["ADC"]),
                (filled["SDC"], "mid", "SDC", st["SDC"]), (filled["Tank"], "right", "Tank", st["Tank"]),
                (filled["Support"], "right", "Support", st["Support"]),
                (filled["Jungle"], "jungle", "Jungle", st["Jungle"])]
        farm = {filled["ADC"], filled["Tank"]}
    return [(h, lane, pos) for h, lane, pos, _ in rows], farm, [handle for _, _, _, handle in rows]


# ---------------- who may be picked ----------------
def live_roster():
    """data/live_roster.json: {"locked": [Heroes in the engine but not released], "released": {Hero: {"year",
    "month"}}}. Missing file = every built Hero is live, none newly released."""
    from .draft import locked_heroes
    p = os.path.join(ROOT, "data", "live_roster.json")
    live = json.load(open(p)) if os.path.exists(p) else {"locked": [], "released": {}}
    live["locked"] = sorted(locked_heroes())                    # O2_UNLOCK test switch (Dan, Dec 16)
    return live


def legal_heroes(ctx, built, live=None):
    """Heroes allowed in this game. Locked Heroes never. A newly released Hero (Systems Add-on item 3): legal in
    BvT-TV and public right away; in regional events, Masters and Worlds only after the first regional event after
    its release is over (month granularity: released in month m -> the first regional event in month m or later)."""
    from .season import REGIONAL
    live = live or live_roster()
    out = []
    for h in built:
        if h in live.get("locked", []):
            continue
        rel = live.get("released", {}).get(h)
        if rel and ctx.get("event") != "BvT-TV":
            y, m = ctx.get("year"), ctx.get("month")
            if y == rel["year"]:
                first = min((mm for mm in REGIONAL if mm >= rel["month"]), default=13)
                if m is None or m <= first:
                    continue
            elif y is not None and y < rel["year"]:
                continue
        out.append(h)
    return out


# ---------------- a real game ----------------
CAP_MINUTES = 120.0       # Dan, Dec 20: a season game's cap; one that reaches it goes to structures, then souls


def cap_winner(w):
    """A game still running at the cap (Dan, Dec 20): the team that has destroyed more enemy structures wins, then the
    team with more total souls earned. Returns ("A" or "B", reason)."""
    dead = {"A": 0, "B": 0}
    souls = {"A": 0.0, "B": 0.0}
    for u in w.units.values():
        if u.kind == "structure" and not u.alive:
            dead["B" if u.team == "A" else "A"] += 1        # credited to the team that destroyed it
        elif u.kind == "hero":
            souls[u.team] += getattr(u, "souls_earned", 0.0)
    if dead["A"] != dead["B"]:
        return ("A" if dead["A"] > dead["B"] else "B"), f"structures {dead['A']}-{dead['B']}"
    return ("A" if souls["A"] >= souls["B"] else "B"), f"souls {souls['A']:.0f}-{souls['B']:.0f}"


def game_players(team, handles, data, ctx):
    """Per-game copies of a team's players with Clutch / Tilty set (o2/players.py series_mod)."""
    from .players import series_mod
    out = []
    for h in handles:
        p = copy.deepcopy(data["players"][h])      # Dec 21: a deep copy. A shallow one shared the pool, comfort
                                                    # and skills with the league, so the week's comfort gains changed
                                                    # the saved replay job after the game (replays didn't match)
        p["_series_mod"] = series_mod(p, ctx, team["name"])
        out.append(p)
    return out


def make_game_fn(data, reads, minutes=CAP_MINUTES, record=None, live=None, engine=None):
    """game_fn for o2/season.py: draft, then a real engine game with the two rosters' players. Blue = side A.
    record: a list that gets {"ctx", "blue", "red", "draft", "lineups", "winner", "end", "seed", "capped", "rows",
    "objectives"} per game. live: the year's {"locked", "released"} (o2/year.py); None reads data/live_roster.json.
    engine(job) -> result: o2/gamestats.run_engine by default (in-process); o2/year.py passes a process pool's.
    A game still going at the cap is decided by cap_winner and flagged "capped" (Dan, Dec 20)."""
    import zlib
    from .draft import built_heroes
    from .gamestats import run_engine
    run = engine or run_engine

    def game_fn(blue, red, ctx):
        lv = live() if callable(live) else live
        legal = legal_heroes(ctx, built_heroes(include_locked=lv is not None), lv)
        d = draft(blue, red, ctx, data, reads, legal)
        la, fa, pa = lineup(d["B"], blue)
        lb, fb, pb = lineup(d["R"], red)
        seed = zlib.crc32(json.dumps({k: ctx.get(k) for k in ("year", "event", "region", "stage", "week", "game_no")},
                                     sort_keys=True).encode() + blue["name"].encode() + red["name"].encode())
        players = {"A": {"team": blue["name"], "players": game_players(blue, pa, data, ctx)},
                   "B": {"team": red["name"], "players": game_players(red, pb, data, ctx)}}
        job = {"seed": seed, "roster": {"A": (la, fa), "B": (lb, fb)}, "players": players, "minutes": minutes}
        res = run(job)
        side, capped = res["winner"], None
        if side not in ("A", "B"):
            side, capped = res["cap"]
        win = blue if side == "A" else red
        if record is not None:
            record.append({"ctx": {k: v for k, v in ctx.items() if k != "seed"}, "blue": blue["name"],
                           "red": red["name"], "draft": d, "lineups": {"B": pa, "R": pb}, "winner": win["name"],
                           "end": res["end"], "seed": seed, "capped": capped, "rows": res["rows"],
                           "objectives": res["objectives"], "job": job,
                           "events": res.get("events")})   # job: replays (o2_season.py replay)
        return win

    return game_fn
