"""Game scores (Dan, Dec 20 spec section 2; Pro Play "Awards and records", award formula).

Every player gets a 0-100 game score in every official game (regional events with their play-ins, Masters, Regional
Finals, Worlds; not BvT-TV or the ARC). Each stat becomes a percentile against every official game at the same
position this season, then the position's weights add them up:

  ADC, SDC  damage to Heroes 31.4, kill participation 24.6, few deaths 16.2, souls 14.1, structure damage 13.7
  Jungle    kill participation 30.2, damage to Heroes 24.8, few deaths 16.2, souls 14.1, objective participation 14.7
  Tank      damage absorbed 33.8, kill participation 23.1, engage ultimates 15.2, few deaths 14.6, damage to Heroes 13.3
  Support   utility 43.3 (the higher of healing-and-barriers and engage ultimates), kill participation 30.4,
            few deaths 15.9, damage to Heroes 10.4
  Flex      the weights of the Hero's class that game (Marksman, Caster -> ADC/SDC; Bruiser, Assassin -> Jungle;
            Frontliner -> Tank; Support -> Support), compared only against Flex players

Damage, absorbed (taken + mitigated), healing and barriers given and structure damage are per minute; souls are the
share of the team's souls; engage ultimates = enemy Heroes killed within 6 s of the player's engage-ultimate casts;
objective participation = Manticore and Tarrasque takes present / team takes.

A Hero with no engage ultimate: a Tank's 15.2 is spread over his other four stats in proportion; a Support's utility is
his healing-and-barriers percentile (Dan, Dec 20). Claude's reading, flagged: a Jungler whose team took no objective
that game has the 14.7 spread the same way.

Seeding (Dan, Dec 20): games in Year 1's first event are compared against the p113 balance batch (data/score_seed.json,
Flex seeded from its Tank and Support rows); from then on against the season's own official games.

Season averages weight each game by its event: streamer x0.87, company x1.00, Masters x1.38, Regional Finals x1.62,
Worlds x1.62.
"""
import bisect
import json
import os

from .season import INTERNATIONALS, REGIONAL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WEIGHTS = {
    "ADC": {"dmg_heroes": 31.4, "kp": 24.6, "deaths": 16.2, "souls": 14.1, "structure": 13.7},
    "Jungle": {"kp": 30.2, "dmg_heroes": 24.8, "deaths": 16.2, "souls": 14.1, "objectives": 14.7},
    "Tank": {"absorbed": 33.8, "kp": 23.1, "engage": 15.2, "deaths": 14.6, "dmg_heroes": 13.3},
    "Support": {"utility": 43.3, "kp": 30.4, "deaths": 15.9, "dmg_heroes": 10.4},
}
WEIGHTS["SDC"] = WEIGHTS["ADC"]
CLASS_WEIGHTS = {"Marksman": "ADC", "Caster": "ADC", "Bruiser": "Jungle", "Assassin": "Jungle",
                 "Frontliner": "Tank", "Support": "Support"}
EVENT_WEIGHT = {"Streamer": 0.87, "Company": 1.00, "Masters": 1.38, "Finals": 1.62, "Worlds": 1.62}
STATS = ("dmg_heroes", "absorbed", "heal_barrier", "structure", "kp", "deaths", "souls", "engage", "objectives")

_ROLE = {}


def hero_class(hero):
    if not _ROLE:
        d = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
        role = {"Frontliner": "Frontliner", "Bruiser": "Bruiser", "Caster": "Caster", "Marksman": "Marksman",
                "Support": "Support", "Assassin": "Assassin"}
        _ROLE.update({h: role.get(v["role"], v["role"]) for h, v in d.items()})
    return _ROLE.get(hero, "Frontliner")


def event_kind(ctx):
    m, region = ctx.get("month"), ctx.get("region")
    if m in INTERNATIONALS:
        return "Worlds" if m == 11 else "Masters"
    return REGIONAL[m][region][2]


def is_official(ctx):
    return ctx.get("event") not in ("BvT-TV", "ARC")


def percentile(sorted_vals, x):
    """Share of values below x, ties counted half, as 0-100. No values: 50."""
    n = len(sorted_vals)
    if not n:
        return 50.0
    lo = bisect.bisect_left(sorted_vals, x)
    hi = bisect.bisect_right(sorted_vals, x)
    return 100.0 * (lo + 0.5 * (hi - lo)) / n


def game_stats(game, slots=None):
    """Per player: side, handle, Hero, position and stats for one game record. slots: {handle: roster position}
    (the engine labels a Flex player by the lane he plays, Tank or Support; his roster position is Flex)."""
    minutes = max(float(game["end"]), 1.0)
    rows = game["rows"]
    souls = {s: sum(r["souls"] for r in rows if r["team"] == s) for s in "AB"}
    takes = {s: sum(1 for o in game.get("objectives", []) if o["team"] == s) for s in "AB"}
    out = []
    for r in rows:
        s = r["team"]
        pos = (slots or {}).get(r["handle"]) or r["position"]
        out.append({"side": s, "handle": r["handle"], "hero": r["name"], "position": pos,
                    "k": r["k"], "d": r["d"], "a": r["a"], "win": r["win"],
                    "stats": {"dmg_heroes": r["hero_dmg"] / minutes,
                              "absorbed": (r["dmg_taken"] + r["dmg_mitigated"]) / minutes,
                              "heal_barrier": (r["heal_ally"] + r["barrier_absorbed"]) / minutes,
                              "structure": r["dmg_structure"] / minutes,
                              "kp": r["kp"], "deaths": r["d"],
                              "souls": r["souls"] / souls[s] if souls[s] else 0.0,
                              "engage": r["engage_kills"] if r.get("engage_ults") is not None else None,
                              "objectives": (r.get("objectives_present") or 0) / takes[s] if takes[s] else None}})
    return out


class ScoreBook:
    """Every official game score this season, the per-position stat pools behind the percentiles, and the BvT-TV
    pool kept apart. Lives on the League, so it is saved with the year."""

    def __init__(self, year, seed_path=None):
        self.year = year
        self.pools = {}                          # position -> stat -> sorted list (this season's official games)
        self.seed = {}
        p = seed_path or os.path.join(ROOT, "data", "score_seed.json")
        if os.path.exists(p):
            raw = json.load(open(p))
            key = {"dmg_heroes": "dmg_heroes", "absorbed": "absorbed", "heal_barrier": "heal_barrier",
                   "structure": "structure", "kp": "kp", "deaths": "deaths", "souls": "souls", "engage": "engage"}
            for pos in ("ADC", "SDC", "Tank", "Jungle", "Support"):
                if pos in raw:
                    self.seed[pos] = {k: sorted(raw[pos].get(v, [])) for k, v in key.items()}
            if "Tank" in self.seed and "Support" in self.seed:
                self.seed["Flex"] = {k: sorted(self.seed["Tank"][k] + self.seed["Support"][k]) for k in key}
        self.use_seed = True                      # until the first event is over
        self.games = []                           # one entry per player per official game
        self.bvt = []                             # BvT-TV rows (separate pool; never in season stats)

    def _pool(self, pos, stat):
        if self.use_seed:
            return self.seed.get(pos, {}).get(stat, [])
        return self.pools.get(pos, {}).get(stat, [])

    def pct(self, pos, stat, value):
        if value is None:
            return None
        if stat == "deaths":
            return 100.0 - percentile(self._pool(pos, stat), value)
        return percentile(self._pool(pos, stat), value)

    def score(self, pos, hero, stats):
        """Game score from one player's stats at his position (Flex: his Hero's class weights)."""
        wpos = CLASS_WEIGHTS[hero_class(hero)] if pos == "Flex" else pos
        weights = dict(WEIGHTS[wpos])
        p = {k: self.pct(pos, k, stats.get(k)) for k in STATS}
        if "utility" in weights:
            hb, en = p["heal_barrier"], p["engage"]
            p["utility"] = hb if en is None else max(hb, en)
        for stat in ("engage", "objectives"):            # a stat that doesn't apply this game: spread its weight
            if stat in weights and p.get(stat) is None:
                w = weights.pop(stat)
                total = sum(weights.values())
                weights = {k: v + w * v / total for k, v in weights.items()}
        return round(sum(p[k] * w for k, w in weights.items()) / 100.0, 2)

    def add_game(self, game, teams, month, week, slots=None):
        """Score one official game record. teams: {"A": blue team name, "B": red team name}; slots: {handle: roster
        position}."""
        ctx = game["ctx"]
        kind = event_kind(ctx)
        gid = game.get("seed", len(self.games))
        new = []
        for row in game_stats(game, slots):
            s = self.score(row["position"], row["hero"], row["stats"])
            e = {"handle": row["handle"], "hero": row["hero"], "position": row["position"], "team": teams[row["side"]],
                 "event": ctx["event"], "region": ctx.get("region"), "kind": kind, "weight": EVENT_WEIGHT[kind],
                 "month": month, "week": week, "stage": ctx.get("stage"), "score": s, "k": row["k"], "d": row["d"],
                 "a": row["a"], "win": row["win"], "minutes": game["end"], "game": (ctx.get("event"), gid)}
            self.games.append(e)
            new.append((row["position"], row["stats"]))
        for pos, stats in new:                     # the pools grow after the game is scored
            pool = self.pools.setdefault(pos, {})
            for k, v in stats.items():
                if v is not None:
                    bisect.insort(pool.setdefault(k, []), v)
        return new

    def add_bvt(self, game, teams, month, week, slots=None):
        for row in game_stats(game, slots):
            self.bvt.append({"handle": row["handle"], "hero": row["hero"], "position": row["position"],
                             "team": teams[row["side"]], "month": month, "week": week, "k": row["k"], "d": row["d"],
                             "a": row["a"], "win": row["win"],
                             "score": self.score(row["position"], row["hero"], row["stats"])})

    # ---------------- reading ----------------
    def season_average(self, handle, games=None):
        """Event-weighted average game score; None with no games."""
        gs = [g for g in (games if games is not None else self.games) if g["handle"] == handle]
        w = sum(g["weight"] for g in gs)
        return round(sum(g["score"] * g["weight"] for g in gs) / w, 2) if w else None

    def event_games(self, event, region=None):
        return [g for g in self.games if g["event"] == event and (region is None or g["region"] == region)]
