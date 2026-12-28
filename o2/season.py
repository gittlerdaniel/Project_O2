"""Season layer, step 1 (Dan, Dec 16): Year 0 data, the Year 1 calendar, series, event brackets, circuit points,
prize money and standings. Sources of truth: Dragnarok: Pro Play ("Season structure", "Calendar", "Regional
events", "Internationals") and Dragnarok: Design Decisions.

Games are played by a function the caller passes in:

    game_fn(blue, red, ctx) -> the winning team (blue or red)

blue and red are team records; ctx says which event, stage, series and game it is. The real one will run an
engine game with the two rosters once the drafter exists; this module has no win formula of its own, so nothing
here pretends to play a game.

Bracket and draw rules: approved by Dan Dec 16 and in Pro Play ("Bracket and draw rules"); Dec 19 he changed two:
the higher seed picks game 1's side and the loser of each game picks after (the picker takes blue), and Masters groups
are drawn at random within the rules. Pro Play is the source of truth for all of them.
"""
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGIONS = ("Korea", "China", "Europe", "Americas")
POSITIONS = ("ADC", "SDC", "Tank", "Jungle", "Support", "Flex")

# ---------------- Pro Play numbers (Dan, Dec 14) ----------------
POINTS = {"1st": 100.0, "2nd": 71.5, "3rd": 52.4, "4th": 39.8, "3rd-4th": None, "5th-6th": 27.3, "7th-8th": 16.9,
          "play-in loss": 7.2}
POINTS["3rd-4th"] = (POINTS["3rd"] + POINTS["4th"]) / 2      # Masters' shared 3rd-4th (no 3rd-place match)
EVENT_WEIGHT = {"Streamer": 0.87, "Company": 1.00, "Finals": 1.62, "Masters": 1.38}
PRIZES = {
    "Streamer": {"1st": 6000, "2nd": 3000, "3rd": 1500, "4th": 1000, "5th-6th": 500, "7th-8th": 250, "play-in loss": 100},
    "Company": {"1st": 8000, "2nd": 4000, "3rd": 2000, "4th": 1500, "5th-6th": 750, "7th-8th": 400, "play-in loss": 200},
    "Finals": {"1st": 10000, "2nd": 5000, "3rd": 2500, "4th": 1500, "5th-6th": 1000, "7th-8th": 500},
    "Masters": {"1st": 50000, "2nd": 25000, "3rd-4th": 12500, "5th-6th": 6000, "7th-8th": 3000},
    "Worlds": {"1st": 100000, "2nd": 50000, "3rd-4th": 25000, "5th-8th": 10000, "9th-12th": 5000},
}
ORGLESS_PRIZE = True        # PICK: orgless teams keep prize money (the docs only say they earn no circuit points)

# ---------------- Year 1 calendar (Pro Play, "Calendar" and "Regional events") ----------------
INTERNATIONALS = {4: ("Spring Masters", "Seoul, Korea"), 7: ("Summer Masters", "Berlin, Germany"),
                  11: ("Worlds", "Los Angeles, California")}
REGIONAL = {   # month -> region -> (event, host, type)
    1: {"Korea": ("Hanbit Winter Clash", "Hanbit Media", "Company"),
        "China": ("Golden Dragon Cup", "Tianhe Gaming Network", "Company"),
        "Europe": ("Frostbite Cup", "Nordhaven Events", "Company"),
        "Americas": ("New Year Brawl", "Redline Esports", "Company")},
    2: {"Korea": ("Lunar New Year Cup", "Nabii", "Streamer"), "China": ("Lantern Festival Cup", "xx77", "Streamer"),
        "Europe": ("Vortexx Couch Cup", "Vortexx", "Streamer"), "Americas": ("Couch Potato Cup", "Gravytrain", "Streamer")},
    3: {"Korea": ("Seoul Open", "Arcwave Esports", "Company"), "China": ("Shanghai Open", "Pearl River Esports", "Company"),
        "Europe": ("Continental Open", "Eurosphere Esports", "Company"),
        "Americas": ("Canyon Clash", "Mesa Events", "Company")},
    5: {"Korea": ("Sunrise Invitational", "GoMaDoRi", "Streamer"), "China": ("Panda Invitational", "DPanda", "Streamer"),
        "Europe": ("Midnight Sun Invitational", "Sunn!e", "Streamer"),
        "Americas": ("Carnaval Cup", "Rafinha", "Streamer")},
    6: {"Korea": ("Busan Harbor Showdown", "Bluewave Events", "Company"),
        "China": ("West Lake Classic", "Jade Gate Media", "Company"),
        "Europe": ("Iron Crown Series", "Ironcrown Gaming", "Company"),
        "Americas": ("Great Lakes Open", "Lakeshore Gaming", "Company")},
    8: {"Korea": ("Moonlight Cup", "Hanz", "Streamer"), "China": ("Summer Thunder Cup", "LeiG", "Streamer"),
        "Europe": ("kalc's Summer Showdown", "kalc", "Streamer"),
        "Americas": ("Heatwave Invitational", "Tex", "Streamer")},
    9: {"Korea": ("Pulse Arena Series", "Pulse Arena", "Company"), "China": ("Silk Road Series", "Silk Road Esports", "Company"),
        "Europe": ("Atlas Championship", "Atlas Live", "Company"),
        "Americas": ("Pacific Rim Series", "Coastline Esports", "Company")},
    10: {r: (f"{r} Regional Finals", "Dragnarok League", "Finals") for r in REGIONS},
}
MASTERS_WINDOW = {4: (1, 3), 7: (5, 6)}          # Spring counts January-March, Summer May-June (Pro Play)


# Elimination games for Clutch (Dan, Dec 20): losing the series knocks the team out of that event, plus every grand
# final. Group openers, winners' matches, upper-bracket matches and round-robin series are not elimination games.
ELIM_STAGES = {"Play-in", "Lower round 1", "Lower round 2", "Lower round 3", "Lower final", "Grand final",
               "Group elimination match", "Group decider", "Quarterfinal", "Semifinal", "Final", "Round of 8", "ARC final"}


def is_elimination(ctx):
    return ctx.get("stage") in ELIM_STAGES or (ctx.get("event") == "BvT-TV")   # BvT-TV is single elimination


# ---------------- Year 0 data ----------------
def load_year0(pool_path=None, rosters_path=None):
    """{"players": {handle: player}, "coaches": {handle: coach}, "teams": {region: [team]}, "orgless": {region: [team]},
    "unsigned": {region: [handle]}, "holdouts": {region: [handle]}}. A team: {"name", "region", "kind" ("pro" or
    "orgless"), "coach", "starters" {position: handle}, "sub"}."""
    pool = json.load(open(pool_path or os.path.join(ROOT, "data", "year0_pool.json")))
    ros = json.load(open(rosters_path or os.path.join(ROOT, "data", "year0_rosters.json")))
    out = {"players": {p["handle"]: p for p in pool["players"]}, "coaches": {c["handle"]: c for c in pool["coaches"]},
           "teams": {}, "orgless": {}, "unsigned": {}, "holdouts": {}}
    for region in REGIONS:
        d = ros[region]
        out["teams"][region] = [{"name": n, "region": region, "kind": "pro", "coach": t["coach"],
                                 "starters": dict(t["starters"]), "sub": t["sub"]}
                                for n, t in d.items() if not n.startswith("_")]
        out["unsigned"][region] = list(d.get("_unsigned", []))
        out["holdouts"][region] = list(d.get("_holdouts", []))
        out["orgless"][region] = [{"name": t["name"], "region": region, "kind": "orgless", "coach": None,
                                   "starters": dict(t["players"]), "sub": None}
                                  for t in ros["_orgless"].get(region, [])]
    return out


# ---------------- series ----------------
def play_series(a, b, best_of, game_fn, ctx):
    """a and b play until one wins best_of // 2 + 1 games. Sides (Dan, Dec 19): the higher seed picks the side of
    game 1, then the loser of each game picks for the next; a picking team takes blue. ctx["seed"] (team name -> rank,
    1 = best) says who the higher seed is; without it, a is.
    Returns {"a", "b", "best_of", "games": [winner names], "winner", "loser", "score"}."""
    need = best_of // 2 + 1
    wins = {a["name"]: 0, b["name"]: 0}
    games = []
    n = 0
    rank = ctx.get("seed") or {}
    big = float("inf")
    picker = b if rank.get(b["name"], big) < rank.get(a["name"], big) else a
    while max(wins.values()) < need:
        n += 1
        blue, red = (picker, b if picker is a else a)
        lost = {a["name"]: wins[b["name"]], b["name"]: wins[a["name"]]}          # games each side has lost so far
        w = game_fn(blue, red, dict(ctx, game_no=n, best_of=best_of, series_lost=lost, elim=is_elimination(ctx)))
        if w is not blue and w is not red:
            raise ValueError("game_fn must return one of the two teams it was given")
        wins[w["name"]] += 1
        games.append(w["name"])
        picker = red if w is blue else blue                  # the loser picks next game's side
    winner = a if wins[a["name"]] == need else b
    loser = b if winner is a else a
    return {"a": a["name"], "b": b["name"], "best_of": best_of, "games": games, "winner": winner["name"],
            "loser": loser["name"], "score": f"{wins[winner['name']]}-{wins[loser['name']]}", "stage": ctx.get("stage"),
            "_w": winner, "_l": loser}


PARALLEL = False          # o2/year.py turns this on for real seasons: independent series run at the same time


def run_all(fns):
    """Run independent calls (series, groups, regional events) together when PARALLEL is on; results in call order.
    Each series is seeded by its own ctx, so the outcome is the same either way."""
    if not PARALLEL or len(fns) < 2:
        return [f() for f in fns]
    with ThreadPoolExecutor(max_workers=len(fns)) as ex:
        return list(ex.map(lambda f: f(), fns))


def _rng(*key):
    return random.Random("season-" + "-".join(str(k) for k in key))


# ---------------- brackets ----------------
def double_elim_8(seeds, best_of, final_best_of, game_fn, ctx):
    """8-team double elimination (Pro Play): seeds in order 1..8. No bracket reset in the grand final (PICK).
    Returns (placements {team name: label}, series list). Matches in the same round run together (run_all)."""
    s = seeds
    out = []

    def m(x, y, stage, bo=best_of):
        return lambda: play_series(x, y, bo, game_fn, dict(ctx, stage=stage))

    def rnd(*calls):
        rs = run_all(list(calls))
        out.extend(rs)
        return [(r["_w"], r["_l"]) for r in rs]

    (w1, l1), (w2, l2), (w3, l3), (w4, l4) = rnd(m(s[0], s[7], "Upper round 1"), m(s[3], s[4], "Upper round 1"),
                                                  m(s[1], s[6], "Upper round 1"), m(s[2], s[5], "Upper round 1"))
    (ws1, ls1), (ws2, ls2), (lb1a, out7a), (lb1b, out7b) = rnd(
        m(w1, w2, "Upper semifinal"), m(w3, w4, "Upper semifinal"), m(l1, l2, "Lower round 1"), m(l3, l4, "Lower round 1"))
    (wf, lf), (lb2a, out5a), (lb2b, out5b) = rnd(      # lower round 2 crossed, so upper-half teams don't meet again at once
        m(ws1, ws2, "Upper final"), m(lb1a, ls2, "Lower round 2"), m(lb1b, ls1, "Lower round 2"))
    (lb3, out4), = rnd(m(lb2a, lb2b, "Lower round 3"))
    (lbf, out3), = rnd(m(lb3, lf, "Lower final"))
    (champ, second), = rnd(m(wf, lbf, "Grand final", final_best_of))
    place = {champ["name"]: "1st", second["name"]: "2nd", out3["name"]: "3rd", out4["name"]: "4th",
             out5a["name"]: "5th-6th", out5b["name"]: "5th-6th", out7a["name"]: "7th-8th", out7b["name"]: "7th-8th"}
    return place, out


def gsl_group(teams, best_of, game_fn, ctx):
    """Group of 4, double elimination (Masters groups): openers 1v4 and 2v3, winners' match, elimination match,
    decider. Returns ([1st, 2nd, 3rd, 4th] teams, series)."""
    out = []

    def m(x, y, stage):
        return lambda: play_series(x, y, best_of, game_fn, dict(ctx, stage=stage))

    def rnd(*calls):
        rs = run_all(list(calls))
        out.extend(rs)
        return [(r["_w"], r["_l"]) for r in rs]

    (a_w, a_l), (b_w, b_l) = rnd(m(teams[0], teams[3], "Group opener"), m(teams[1], teams[2], "Group opener"))
    (first, wl), (el_w, fourth) = rnd(m(a_w, b_w, "Group winners' match"), m(a_l, b_l, "Group elimination match"))
    (second, third), = rnd(m(wl, el_w, "Group decider"))
    return [first, second, third, fourth], out


def round_robin_3(teams, best_of, game_fn, ctx, seed_key):
    """Group of 3, each pair one series (Worlds groups). Ranked by series won, then game difference, then the
    head-to-head series, then a seeded draw (PICK). Returns (ranked teams, series)."""
    out = []
    won = {t["name"]: 0 for t in teams}
    diff = {t["name"]: 0 for t in teams}
    h2h = {}
    pairs = [(i, j) for i in range(3) for j in range(i + 1, 3)]
    for r in run_all([lambda i=i, j=j: play_series(teams[i], teams[j], best_of, game_fn,
                                                   dict(ctx, stage="Group round robin")) for i, j in pairs]):
        out.append(r)
        won[r["winner"]] += 1
        g_w, g_l = (int(x) for x in r["score"].split("-"))
        diff[r["winner"]] += g_w - g_l
        diff[r["loser"]] -= g_w - g_l
        h2h[frozenset((r["winner"], r["loser"]))] = r["winner"]
    draw = _rng(*seed_key)
    tieb = {t["name"]: draw.random() for t in teams}
    ranked = sorted(teams, key=lambda t: (-won[t["name"]], -diff[t["name"]], -tieb[t["name"]]))
    for k in range(2):                                   # a two-way tie on wins and difference: head-to-head
        x, y = ranked[k], ranked[k + 1]
        if won[x["name"]] == won[y["name"]] and diff[x["name"]] == diff[y["name"]]:
            if h2h.get(frozenset((x["name"], y["name"]))) == y["name"]:
                ranked[k], ranked[k + 1] = y, x
    return ranked, out


def single_elim(seeds, best_of, game_fn, ctx):
    """Single elimination for 4 or 8 teams, pairs in the given order (1v2, 3v4, ...). Returns (rounds of losers,
    champion, series)."""
    out = []
    alive = list(seeds)
    losers = []
    names = {4: ["Semifinal", "Final"], 8: ["Quarterfinal", "Semifinal", "Final"]}[len(seeds)]
    for stage in names:
        nxt, lost = [], []
        for r in run_all([lambda i=i, st=stage: play_series(alive[i], alive[i + 1], best_of, game_fn,
                                                            dict(ctx, stage=st, match=i // 2 + 1))
                          for i in range(0, len(alive), 2)]):
            out.append(r)
            nxt.append(r["_w"])
            lost.append(r["_l"])
        losers.append(lost)
        alive = nxt
    return losers, alive[0], out


# ---------------- the season ----------------
class Season:
    """One pro year: standings, events, prize money. Call play_month(month, game_fn) for months 1-11 in order."""

    def __init__(self, data, year=1):
        self.data, self.year = data, year
        self.points = {t["name"]: 0.0 for r in REGIONS for t in data["teams"][r]}
        self.money = {}
        self.log = []          # {"month", "team", "points", "event"}
        self.events = []
        self.region_of = {t["name"]: r for r in REGIONS for t in data["teams"][r]}

    # standings
    def standings(self, region, months=None):
        """Real teams of a region, best first: circuit points (only months in `months` when given), then a seeded
        draw for ties (the first event is a pure draw, Pro Play)."""
        pts = {t["name"]: 0.0 for t in self.data["teams"][region]}
        for e in self.log:
            if e["team"] in pts and (months is None or months[0] <= e["month"] <= months[1]):
                pts[e["team"]] += e["points"]
        n_region = sum(1 for e in self.log if e["team"] in pts)
        draw = _rng(self.year, "standings", region, n_region)
        tie = {n: draw.random() for n in sorted(pts)}
        return sorted(self.data["teams"][region], key=lambda t: (-round(pts[t["name"]], 6), -tie[t["name"]])), pts

    def _award(self, month, event, kind, place, weight_kind):
        for name, label in place.items():
            if name in self.points:                              # real teams only earn points
                p = POINTS[label] * EVENT_WEIGHT[weight_kind] if weight_kind in EVENT_WEIGHT else 0.0
                self.points[name] += p
                self.log.append({"month": month, "team": name, "points": p, "event": event})
            prize = PRIZES[kind].get(label, 0)
            if prize and (name in self.points or ORGLESS_PRIZE):
                self.money[name] = self.money.get(name, 0) + prize

    # events
    def regional_event(self, region, month, game_fn):
        name, host, kind = REGIONAL[month][region]
        order, _ = self.standings(region)
        ctx = {"event": name, "region": region, "month": month, "year": self.year,
               "seed": {t["name"]: i + 1 for i, t in enumerate(order)}}      # orgless teams rank below every real team
        series = []
        if kind == "Finals":                                     # top 8 by points, Bo5 throughout, no orgless
            place, s = double_elim_8(order[:8], 5, 5, game_fn, ctx)
            series += s
        else:
            orgless = pick_orgless(self.data["orgless"][region], self.year, month, region)
            place = {}
            seeds = list(order[:6])
            if len(order) > 8:                                   # Dan, Dec 20: 9+ real teams
                won, lost, s = play_in_open(order[6:] + orgless, game_fn, dict(ctx, stage="Play-in"))
                series += s
                seeds += won
                for t in lost:
                    if t.get("kind") == "pro":
                        place[t["name"]] = "play-in loss"
                p, s = double_elim_8(seeds, 3, 5, game_fn, ctx)
                place.update(p)
                series += s
                self._award(month, name, kind, place, kind)
                ev = {"event": name, "host": host, "type": kind, "region": region, "month": month, "placements": place,
                      "series": [{k: v for k, v in r.items() if not k.startswith("_")} for r in series]}
                self.events.append(ev)
                return ev
            pairs = ((order[6], orgless[0]), (order[7], orgless[1]))
            results = run_all([lambda a=a, b=b: play_series(a, b, 3, game_fn, dict(ctx, stage="Play-in")) for a, b in pairs])
            for (real, org), r in zip(pairs, results):
                series.append(r)
                seeds.append(r["_w"])
                if r["_l"] is real:
                    place[real["name"]] = "play-in loss"
            p, s = double_elim_8(seeds, 3, 5, game_fn, ctx)
            place.update(p)
            series += s
        self._award(month, name, kind, place, kind)
        ev = {"event": name, "host": host, "type": kind, "region": region, "month": month, "placements": place,
              "series": [{k: v for k, v in r.items() if not k.startswith("_")} for r in series]}
        self.events.append(ev)
        return ev

    def masters(self, month, game_fn):
        name, city = INTERNATIONALS[month]
        q, pts = {}, {}
        for r in REGIONS:
            order, p = self.standings(r, MASTERS_WINDOW[month])
            q[r] = order[:2]
            pts.update(p)
        ranked_field = sorted([t for r in REGIONS for t in q[r]],      # 1st seeds above 2nd seeds, then window points
                              key=lambda t: (0 if t in [q[r][0] for r in REGIONS] else 1, -round(pts[t["name"]], 6)))
        ctx = {"event": name, "region": None, "month": month, "year": self.year,
               "seed": {t["name"]: i + 1 for i, t in enumerate(ranked_field)}}
        # Dan, Dec 19: a random draw within the rules: each group has one team per region (so region-mates are split)
        # and two regional 1st seeds; within a group, 1st seeds come first, then the stronger seed (GSL openers 1v4, 2v3)
        regs = list(REGIONS)
        _rng(self.year, month, "masters-draw").shuffle(regs)
        top_a = set(regs[:2])
        groups = [[q[r][0] if r in top_a else q[r][1] for r in REGIONS], [q[r][1] if r in top_a else q[r][0] for r in REGIONS]]
        groups = [sorted(g, key=lambda t: ctx["seed"][t["name"]]) for g in groups]
        series, place, ranked = [], {}, []
        for g, (r, s) in zip(groups, run_all([lambda g=g: gsl_group(g, 3, game_fn, ctx) for g in groups])):
            series += s
            ranked.append(r)
            place[r[2]["name"]] = "5th-6th"
            place[r[3]["name"]] = "7th-8th"
        losers, champ, s = single_elim([ranked[0][0], ranked[1][1], ranked[1][0], ranked[0][1]], 5, game_fn, ctx)
        series += s
        for t in losers[0]:
            place[t["name"]] = "3rd-4th"
        place[losers[1][0]["name"]] = "2nd"
        place[champ["name"]] = "1st"
        self._award(month, name, "Masters", place, "Masters")
        ev = {"event": name, "city": city, "type": "Masters", "month": month, "placements": place,
              "series": [{k_: v for k_, v in r_.items() if not k_.startswith("_")} for r_ in series]}
        self.events.append(ev)
        return ev

    def worlds_field(self):
        """3 per region: the Regional Finals winner plus the next 2 by full-season points (Pro Play)."""
        field = {}
        for r in REGIONS:
            fin = next(e for e in self.events if e["month"] == 10 and e["region"] == r)
            champ = next(n for n, p in fin["placements"].items() if p == "1st")
            order, _ = self.standings(r)
            rest = [t for t in order if t["name"] != champ][:2]
            field[r] = [next(t for t in self.data["teams"][r] if t["name"] == champ)] + rest
        return field

    def worlds(self, game_fn):
        name, city = INTERNATIONALS[11]
        field = self.worlds_field()
        tier = {t["name"]: i for r in REGIONS for i, t in enumerate(field[r])}    # Finals winner, then 2nd, 3rd qualifier
        ranked_field = sorted([t for r in REGIONS for t in field[r]], key=lambda t: (tier[t["name"]], -round(self.points[t["name"]], 6)))
        ctx = {"event": name, "region": None, "month": 11, "year": self.year,
               "seed": {t["name"]: i + 1 for i, t in enumerate(ranked_field)}}
        regs = list(REGIONS)
        _rng(self.year, "worlds-draw").shuffle(regs)
        groups = [[field[regs[g]][0], field[regs[(g + 1) % 4]][1], field[regs[(g + 2) % 4]][2]] for g in range(4)]
        series, place, ranked = [], {}, []
        done = run_all([lambda i=i, g=g: round_robin_3(g, 3, game_fn, dict(ctx, group="ABCD"[i]), (self.year, "worlds", i))
                        for i, g in enumerate(groups)])               # PICK: no two teams of one region in a group
        for r, s in done:
            series += s
            ranked.append(r)
            place[r[2]["name"]] = "9th-12th"
        A, B, C, D = ranked                                       # PICK: winners meet other groups' runners-up
        losers, champ, s = single_elim([A[0], D[1], B[0], C[1], C[0], B[1], D[0], A[1]], 5, game_fn, ctx)
        series += s
        for t in losers[0]:
            place[t["name"]] = "5th-8th"
        for t in losers[1]:
            place[t["name"]] = "3rd-4th"
        place[losers[2][0]["name"]] = "2nd"
        place[champ["name"]] = "1st"
        self._award(11, name, "Worlds", place, None)              # Worlds gives prize money, no circuit points
        ev = {"event": name, "city": city, "type": "Worlds", "month": 11, "placements": place,
              "groups": [[t["name"] for t in g] for g in ranked],
              "series": [{k_: v for k_, v in r_.items() if not k_.startswith("_")} for r_ in series]}
        self.events.append(ev)
        return ev

    def play_month(self, month, game_fn):
        if month in REGIONAL:
            return run_all([lambda r=r: self.regional_event(r, month, game_fn) for r in REGIONS])
        if month in (4, 7):
            return [self.masters(month, game_fn)]
        if month == 11:
            return [self.worlds(game_fn)]
        return []                                                 # December: offseason review


def play_in_open(teams, game_fn, ctx):
    """Regions with 9+ real teams (Dan, Dec 20): every real team below the top 6 plus the 2 orgless teams play a Bo3
    single-elimination play-in for the last 2 spots. teams: real teams by standings, then the orgless two. Two halves
    (seeds 1, 4, 5, 8 and 2, 3, 6, 7); in a half with an odd number of teams the best seed gets a bye that round.
    Returns (the 2 winners, the losers, series)."""
    halves = [[t for i, t in enumerate(teams) if i % 4 in (0, 3)], [t for i, t in enumerate(teams) if i % 4 in (1, 2)]]
    series, losers = [], []

    def run_half(half):
        alive, out, lost = list(half), [], []
        rnd = 0
        while len(alive) > 1:
            rnd += 1
            bye = [alive[0]] if len(alive) % 2 else []
            rest = alive[len(bye):]
            pairs = [(rest[i], rest[-1 - i]) for i in range(len(rest) // 2)]
            rs = [play_series(a, b, 3, game_fn, dict(ctx, play_in_round=rnd)) for a, b in pairs]
            out += rs
            lost += [r["_l"] for r in rs]
            alive = bye + [r["_w"] for r in rs]
            alive.sort(key=lambda t: teams.index(t))
        return alive[0], out, lost

    results = run_all([lambda h=h: run_half(h) for h in halves])
    for w, s, l in results:
        series += s
        losers += l
    return [r[0] for r in results], losers, series


def pick_orgless(standing, year, month, region):
    """The two orgless pickup teams at a regional event: a seeded random two of the region's standing orgless teams
    (PICK; Pro Play says they come from the region's free agents)."""
    teams = list(standing)
    _rng(year, month, region, "orgless").shuffle(teams)
    if len(teams) < 2:
        raise ValueError(f"{region} has {len(teams)} standing orgless team(s); a regional event needs 2")
    return teams[:2]


# ---------------- BvT-TV (weekly skirmish tournament; Pro Play "BvT-TV", Systems Add-on item 2) ----------------
BVT_PRIZE = 2000                   # per region per week, to the champion; no circuit points
BVT_DRAW_WEIGHT = ((2, 0.62), (4, 0.87), (6, 1.18), (8, 1.43))   # standings rank up to -> weight (1st-2nd x0.62 ...)
BVT_PRO_CAP = 3                    # a pro team that wins 3 weeks in a row sits out the next week; orgless: no cap


def bvt_weight(rank):
    """rank 1-based in the region's standings -> draw weight; teams past 8th (regions that grew) count as 7th-8th."""
    return next((w for upto, w in BVT_DRAW_WEIGHT if rank <= upto), BVT_DRAW_WEIGHT[-1][1])


class BvT:
    """One region's BvT-TV: 8 teams, single elimination, Bo1, a seeded random bracket (PICK). Field: every standing
    orgless team, the defending champion (outside the draw), then pro teams drawn at random weighted by standings
    to fill 8. Which weeks it runs (every week except weekends with the region's regional event or an international)
    is set by the calendar code that calls week()."""

    def __init__(self, region, year=1):
        self.region, self.year = region, year
        self.champion, self.streak, self.sits_out = None, 0, None
        self.weeks = []

    def field(self, standings, orgless, week_no):
        teams = list(orgless)
        champ = self.champion
        if champ is not None and champ["kind"] == "orgless":
            champ = None                                    # standing orgless teams are all in; one that broke up isn't
        if champ is not None and champ["name"] not in {t["name"] for t in teams} and \
                (self.sits_out is None or champ["name"] != self.sits_out):
            teams.append(champ)
        taken = {t["name"] for t in teams} | ({self.sits_out} if self.sits_out else set())
        pool = [(t, bvt_weight(i + 1)) for i, t in enumerate(standings) if t["name"] not in taken]
        salt = getattr(self, "salt", "")                    # Dan, Dec 22: a restarted year can re-roll its BvT-TV draws
        draw = _rng(self.year, "bvt", self.region, week_no, *([salt] if salt else []))
        while len(teams) < 8 and pool:                     # weighted draw without replacement
            x = draw.random() * sum(w for _, w in pool)
            for k, (t, w) in enumerate(pool):
                x -= w
                if x <= 0:
                    break
            teams.append(pool.pop(k)[0])
        return teams

    def week(self, week_no, standings, orgless, game_fn, month=None):
        teams = self.field(standings, orgless, week_no)
        if len(teams) != 8:
            raise ValueError(f"BvT-TV {self.region} week {week_no}: {len(teams)} teams, needs 8")
        salt = getattr(self, "salt", "")
        _rng(self.year, "bvt-bracket", self.region, week_no, *([salt] if salt else [])).shuffle(teams)
        rank = {t["name"]: i + 1 for i, t in enumerate(standings)}                # orgless teams rank below every pro team
        ctx = {"event": "BvT-TV", "region": self.region, "month": month, "year": self.year, "week": week_no, "seed": rank}
        losers, champ, series = single_elim(teams, 1, game_fn, ctx)
        self.sits_out = None
        if self.champion is not None and champ["name"] == self.champion["name"]:
            self.streak += 1
        else:
            self.streak = 1
        self.champion = champ
        if champ["kind"] == "pro" and self.streak >= BVT_PRO_CAP:
            self.sits_out, self.champion, self.streak = champ["name"], None, 0
        rec = {"week": week_no, "region": self.region, "month": month, "teams": [t["name"] for t in teams],
               "champion": champ["name"], "prize": BVT_PRIZE, "sits_out_next": self.sits_out,
               "series": [{k: v for k, v in r.items() if not k.startswith("_")} for r in series]}
        self.weeks.append(rec)
        return rec
