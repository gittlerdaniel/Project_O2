"""Voting, event MVPs, stats and the record book (Dan, Dec 20 spec section 6; Pro Play "Awards and records").

The panel: the six BvT-TV hosts and four analysts. Each voter's view of a candidate = his shortlist score x a random
factor within +/-7.3%, +4.6% toward candidates from his own region (Pzo and JasonMarq cover all regions: no lean).
Each voter ranks the shortlist; n points for first down to 1 for last; most points wins; ties go to the higher
shortlist score. Every ballot is kept.

Event MVP: every regional event, Masters and Worlds (and the ARC). Shortlist score = average game score at the event x
team finish (1st x1.27, 2nd x1.14, 3rd-4th x1.04, lower x0.93), at least half his team's games at the event; top 5.
"""
from .league import rng

PANEL = (("Pzo", None), ("JasonMarq", None), ("KoJa", "Americas"), ("Boshyy", "Europe"), ("Koolbeanz", "Korea"),
         ("6Jay", "China"), ("Ggoma", "Korea"), ("Morang", "China"), ("Haxxo", "Europe"), ("ThursDayy", "Americas"))
VIEW_SPREAD, HOME_LEAN = 0.073, 0.046
FINISH_X = {"1st": 1.27, "2nd": 1.14, "3rd": 1.04, "4th": 1.04, "3rd-4th": 1.04}
LOWER_X = 0.93
SHORT = 5


def vote(shortlist, key):
    """shortlist: [{"handle", "score", "region"}]. Returns {"winner", "points", "ballots", "shortlist"}."""
    if not shortlist:
        return None
    r = rng(*key)
    n = len(shortlist)
    points = {c["handle"]: 0 for c in shortlist}
    ballots = {}
    for voter, home in PANEL:
        view = {}
        for c in shortlist:
            v = c["score"] * r.uniform(1 - VIEW_SPREAD, 1 + VIEW_SPREAD)
            if home is not None and c.get("region") == home:
                v *= 1 + HOME_LEAN
            view[c["handle"]] = v
        order = sorted(view, key=lambda h: -view[h])
        ballots[voter] = order
        for i, h in enumerate(order):
            points[h] += n - i
    score = {c["handle"]: c["score"] for c in shortlist}
    winner = max(points, key=lambda h: (points[h], score[h]))
    return {"winner": winner, "points": points, "ballots": ballots,
            "shortlist": [{k: c[k] for k in ("handle", "score", "region")} for c in shortlist]}


def event_mvp(lg, games, placements, key):
    """games: the event's score entries. placements: {team name: label}."""
    team_games = {}
    for g in games:
        team_games.setdefault(g["team"], set()).add(g["game"])
    played = {}
    for g in games:
        played.setdefault((g["handle"], g["team"]), []).append(g["score"])
    cands = []
    for (h, team), sc in played.items():
        if len(sc) * 2 < len(team_games.get(team, ())):
            continue
        x = FINISH_X.get(placements.get(team), LOWER_X)
        cands.append({"handle": h, "team": team, "score": round(sum(sc) / len(sc) * x, 2),
                      "region": lg.players[h]["region"]})
    cands.sort(key=lambda c: (-c["score"], c["handle"]))
    res = vote(cands[:SHORT], key)
    if res:
        res["team"] = next(c["team"] for c in cands if c["handle"] == res["winner"])
    return res


# ---------------- stats ----------------
def career(player):
    return player.setdefault("career", {"games": 0, "wins": 0, "k": 0, "d": 0, "a": 0, "titles": 0, "masters": 0,
                                        "worlds": 0, "mvps": 0, "awards": [], "heroes": {}, "arc_wins": 0,
                                        "score_sum": 0.0, "score_w": 0.0})


def add_game_stats(lg, entry):
    c = career(lg.players[entry["handle"]])
    c["games"] += 1
    c["wins"] += int(bool(entry["win"]))
    c["k"] += entry["k"]
    c["d"] += entry["d"]
    c["a"] += entry["a"]
    c["score_sum"] += entry["score"] * entry["weight"]
    c["score_w"] += entry["weight"]
    hg = c["heroes"].setdefault(entry["hero"], [0, 0])
    hg[0] += 1
    hg[1] += int(bool(entry["win"]))


def team_history(team):
    return team.setdefault("history", {"titles": 0, "results": [], "points": {}, "coaches": [], "names": team.get("names", [team["name"]])})


def add_event_result(lg, year, ev, teams_by_name):
    """Titles and results for teams and players after an event."""
    kind = ev.get("type")
    for name, label in ev["placements"].items():
        t = teams_by_name.get(name)
        if t is not None and t.get("kind") == "pro":
            h = team_history(t)
            h["results"].append((year, ev["event"], label))
            if label == "1st":
                h["titles"] += 1
        if label == "1st" and t is not None:
            for handle in set(t["starters"].values()) | ({t["sub"]} if t.get("sub") else set()):
                if not handle:
                    continue
                c = career(lg.players[handle])
                c["titles"] += 1
                if kind == "Masters":
                    c["masters"] += 1
                if kind == "Worlds":
                    c["worlds"] += 1


# ---------------- the record book ----------------
def records(lg):
    return lg.__dict__.setdefault("record_book", {"single": {}, "team": {}, "broken": []})


def check_single(lg, year, month, game, entries):
    """Single-game records: most kills, most damage (players), fastest win and longest game."""
    rb = records(lg)["single"]
    broken = records(lg)["broken"]

    def beat(key, value, holder, better):
        cur = rb.get(key)
        if cur is None or better(value, cur["value"]):
            rb[key] = {"value": value, "holder": holder, "year": year, "month": month, "event": game["ctx"]["event"]}
            if cur is not None:
                broken.append({"record": key, "value": value, "holder": holder, "was": cur, "year": year,
                               "month": month})
    for r in game["rows"]:
        beat("most kills", r["k"], r["handle"], lambda a, b: a > b)
        beat("most damage", round(r["hero_dmg"]), r["handle"], lambda a, b: a > b)
    beat("fastest win", game["end"], game["winner"], lambda a, b: a < b)
    beat("longest game", game["end"], f"{game['blue']} vs {game['red']}", lambda a, b: a > b)


def note_event_streaks(lg, year, ev):
    """Longest event win streak (consecutive events of its own a team entered and won)."""
    tb = records(lg)["team"]
    cur = tb.setdefault("_streaks", {})
    for name, label in ev["placements"].items():
        cur[name] = cur.get(name, 0) + 1 if label == "1st" else 0
        best = tb.get("longest event win streak")
        if cur[name] and (best is None or cur[name] > best["value"]):
            tb["longest event win streak"] = {"value": cur[name], "holder": name, "year": year, "event": ev["event"]}


def note_bvt_run(lg, year, region, champion, streak):
    tb = records(lg)["team"]
    best = tb.get("longest BvT-TV champion run")
    if best is None or streak > best["value"]:
        tb["longest BvT-TV champion run"] = {"value": streak, "holder": champion, "year": year, "region": region}


def career_leaders(lg, n=5):
    """Career records from every player's career (retired players included)."""
    out = {}
    for key, f in (("titles", lambda c: c["titles"]), ("Masters wins", lambda c: c["masters"]),
                   ("Worlds wins", lambda c: c["worlds"]), ("event MVPs", lambda c: c["mvps"]),
                   ("games played", lambda c: c["games"]), ("career kills", lambda c: c["k"]),
                   ("most Heroes played", lambda c: len(c["heroes"])), ("ARC wins", lambda c: c["arc_wins"])):
        rows = sorted(((f(p["career"]), h) for h, p in lg.players.items() if p.get("career")), reverse=True)[:n]
        out[key] = rows
    return out
