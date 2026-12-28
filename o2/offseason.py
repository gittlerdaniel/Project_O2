"""End of the year (Dan, Dec 20 spec sections 7-9): the yearly awards, the ARC, the December offseason in its 8 steps,
and the Year in Review. Order (Pro Play): Worlds -> awards (All-Pro and All-Region included) -> the ARC -> December.

Claude's readings, flagged for Dan (the docs don't say):
  * Worlds finish points for the season blend: the circuit ladder x1.62 with 3rd-4th = the ladder's 3rd-4th, 5th-8th =
    the average of 5th-6th and 7th-8th, and 9th-12th = the play-in loss value.
  * Coach of the Year's international bonus is the single best one the team earned (Worlds win +3, Worlds final +2,
    Worlds semifinal or a Masters win +1), not a sum.
  * A region's ARC record at Worlds = series won there, then game difference.
  * Free agency in December goes in rounds: each round, teams in a random order sign one player each.
  * A team's 7th player is signed at the position of its lowest-rated starter (as in the post-Masters windows).
  * Rookie Hero pools: 3-5 Heroes (even odds) drawn from Heroes in his position, weighted toward his best affinities
    and evened out for Heroes with more positions; comfort 85-99 with the signature (his best affinity among them) at
    100, as in the Year 0 pool.
"""
import math
import random

from . import awards as aw
from . import rosters as ro
from .comfort import AFFINITY_SPREAD, roll_affinity
from .league import (CEILING_ALLOWANCE, CEILING_CAP, ORGLESS_COUNT, coach_contract_years, contract_years, rng, roll)
from .players import FLEX_COVERS, hero_positions
from .scores import ScoreBook
from .season import POINTS, POSITIONS, REGIONS, play_series, run_all

# ---------------- ratings ----------------
SKILLS = ("last_hit", "aim", "dodge", "fighting", "positioning")
OVERALL_W = {"ADC": (27.6, 23.4, 16.2, 14.7, 18.1), "SDC": (23.8, 25.3, 14.6, 17.9, 18.4),
             "Tank": (11.2, 13.7, 18.6, 27.4, 29.1), "Jungle": (15.3, 19.8, 17.4, 24.6, 22.9),
             "Support": (6.4, 22.1, 17.8, 25.9, 27.8), "Flex": (9.7, 16.3, 20.4, 26.2, 27.4)}
COACH_W = {"drafting": 0.364, "strategy": 0.348, "development": 0.288}
REGION_OFFSET = {"China": 2.0, "Korea": 2.0, "Europe": 1.0, "Americas": 0.0}
PERSONALITY_SHARES = (("Steady", 0.624), ("Reserved", 0.117), ("Bold", 0.117), ("Clutch", 0.071), ("Tilty", 0.071))


def overall(player):
    w = OVERALL_W[player["pos"]]
    return round(sum(player["skills"][s] * x for s, x in zip(SKILLS, w)) / 100.0, 1)


def coach_overall(c):
    return round(sum(c[k] * w for k, w in COACH_W.items()), 1)


# ---------------- awards (section 7) ----------------
WORLDS_FINISH = {"1st": POINTS["1st"], "2nd": POINTS["2nd"], "3rd-4th": POINTS["3rd-4th"],
                 "5th-8th": (POINTS["5th-6th"] + POINTS["7th-8th"]) / 2, "9th-12th": POINTS["play-in loss"]}
WORLDS_X = 1.62
MVP_MIN, ROY_MIN, MI_MIN_LATE, MI_MIN_HALF = 30, 20, 30, 15
COY_STRATEGY = 1.2


def team_results(year):
    """{team name: full-year circuit points + Worlds finish points (ladder x1.62)}."""
    s = year.season
    out = dict(s.points)
    worlds = next((e for e in s.events if e.get("type") == "Worlds"), None)
    if worlds:
        for n, label in worlds["placements"].items():
            out[n] = out.get(n, 0.0) + WORLDS_FINISH.get(label, 0.0) * WORLDS_X
    return out


def blend(year, handles):
    """Season blend = 70% event-weighted season game score + 30% team results (percentile among these candidates;
    a player who changed teams uses each team's results by his games for it)."""
    sb = year.league.scores
    tr = team_results(year)
    raw = {}
    for h in handles:
        gs = [g for g in sb.games if g["handle"] == h]
        if not gs:
            continue
        per = {}
        for g in gs:
            per[g["team"]] = per.get(g["team"], 0) + 1
        raw[h] = sum(tr.get(t, 0.0) * n for t, n in per.items()) / len(gs)
    vals = sorted(raw.values())
    from .scores import percentile
    return {h: round(0.7 * sb.season_average(h) + 0.3 * percentile(vals, v), 2) for h, v in raw.items()}


def games_of(sb, h, months=None):
    return [g for g in sb.games if g["handle"] == h and (months is None or months[0] <= g["month"] <= months[1])]


def yearly_awards(year):
    lg, sb, y = year.league, year.league.scores, year.year
    played = sorted({g["handle"] for g in sb.games})
    slot = {}
    for g in sb.games:
        slot.setdefault(g["handle"], {}).setdefault(g["position"], 0)
        slot[g["handle"]][g["position"]] += 1
    main_pos = {h: max(c, key=c.get) for h, c in slot.items()}
    region = {h: lg.players[h]["region"] for h in played}
    bl = blend(year, played)
    out = {"year": y}

    def short(cands, n):
        return [{"handle": h, "score": bl[h], "region": region[h]}
                for h in sorted(cands, key=lambda h: (-bl[h], h))[:n]]

    mvp_c = [h for h in played if len(games_of(sb, h)) >= MVP_MIN]
    out["MVP"] = aw.vote(short(mvp_c, 5), (y, "award", "MVP"))
    out["All-Pro"] = {}
    for pos in POSITIONS:
        res = aw.vote(short([h for h in played if main_pos[h] == pos], 4), (y, "award", "All-Pro", pos))
        if res:
            order = sorted(res["points"], key=lambda h: (-res["points"][h], -bl[h]))
            res["first"], res["second"] = order[0], order[1] if len(order) > 1 else None
        out["All-Pro"][pos] = res
    out["All-Region"] = {}
    for r in REGIONS:
        out["All-Region"][r] = {}
        for pos in POSITIONS:
            out["All-Region"][r][pos] = aw.vote(short([h for h in played if main_pos[h] == pos and region[h] == r], 3),
                                                (y, "award", "All-Region", r, pos))
    if y == 1:
        rookies = [h for h in played if lg.players[h]["age"] in (17, 18)]           # Dan, Dec 20: Year 1 only
    else:
        rookies = [h for h in played if lg.players[h].get("rookie_year") == y - 1]
    out["Rookie of the Year"] = aw.vote(short([h for h in rookies if len(games_of(sb, h)) >= ROY_MIN], 5),
                                        (y, "award", "ROY"))
    out["Most Improved"] = most_improved(year, played)
    out["Coach of the Year"] = coach_of_year(year)
    for key in ("MVP", "Rookie of the Year", "Most Improved"):
        if out.get(key):
            aw.career(lg.players[out[key]["winner"]])["awards"].append((y, key))
    for pos, res in out["All-Pro"].items():
        if res:
            aw.career(lg.players[res["first"]])["awards"].append((y, "All-Pro First Team"))
            if res.get("second"):
                aw.career(lg.players[res["second"]])["awards"].append((y, "All-Pro Second Team"))
    for r in REGIONS:
        for pos, res in out["All-Region"][r].items():
            if res:
                aw.career(lg.players[res["winner"]])["awards"].append((y, "All-Region"))
    return out


def most_improved(year, played):
    """Year 1: January-June against July-November (15+ games in each half). Later years: the rise over the
    previous year's average (30+ games this year)."""
    lg, sb, y = year.league, year.league.scores, year.year
    rise = {}
    for h in played:
        if y == 1:
            a, b = games_of(sb, h, (1, 6)), games_of(sb, h, (7, 11))
            if len(a) >= MI_MIN_HALF and len(b) >= MI_MIN_HALF:
                rise[h] = sb.season_average(h, b) - sb.season_average(h, a)
        else:
            prev = lg.players[h].get("last_season_avg")
            now = games_of(sb, h)
            if prev is not None and len(now) >= MI_MIN_LATE:
                rise[h] = sb.season_average(h) - prev
    cands = [{"handle": h, "score": round(v, 2), "region": lg.players[h]["region"]}
             for h, v in sorted(rise.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]
    return aw.vote(cands, (y, "award", "MI"))


def coach_of_year(year):
    lg, y = year.league, year.year
    s = year.season
    bonus = {}
    for e in s.events:
        if e.get("type") == "Worlds":
            for n, label in e["placements"].items():
                bonus[n] = max(bonus.get(n, 0), {"1st": 3, "2nd": 2, "3rd-4th": 1}.get(label, 0))
        elif e.get("type") == "Masters":
            for n, label in e["placements"].items():
                if label == "1st":
                    bonus[n] = max(bonus.get(n, 0), 1)
    cands = []
    for r in REGIONS:
        order, pts = s.standings(r)
        exp = ro.expected_ranks(lg, lg.scores, r)
        for i, t in enumerate(order):
            if not t.get("coach"):
                continue
            score = (exp[t["name"]] - (i + 1)) + bonus.get(t["name"], 0)
            cands.append({"handle": t["coach"], "score": float(score), "region": r, "_pts": pts[t["name"]],
                          "team": t["name"]})
    cands.sort(key=lambda c: (-c["score"], -c["_pts"], c["handle"]))
    res = aw.vote([{k: c[k] for k in ("handle", "score", "region")} for c in cands[:5]], (y, "award", "COY"))
    if res:
        res["team"] = next(c["team"] for c in cands if c["handle"] == res["winner"])
    return res


# ---------------- the ARC ----------------
def arc(year, awards_out):
    """The four All-Region teams: a Bo3 round robin (6 series), then a Bo5 final between the top two. Counts for
    nothing: no points, money, ratings, comfort or season stats."""
    lg, y = year.league, year.year
    teams = []
    for r in REGIONS:
        order, _ = year.season.standings(r)
        starters = {pos: (awards_out["All-Region"][r][pos] or {}).get("winner") for pos in POSITIONS}
        if not all(starters.values()):
            return None
        teams.append({"name": f"ARC {r}", "region": r, "kind": "arc", "coach": order[0].get("coach"),
                      "starters": starters, "sub": None})
    worlds = next((e for e in year.season.events if e.get("type") == "Worlds"), None)
    rec = {r: [0, 0] for r in REGIONS}
    if worlds:
        reg_of = {t["name"]: r for r in REGIONS for t in lg.teams[r]}
        for s in worlds["series"]:
            w, l = s["winner"], s["loser"]
            gw, gl = (int(x) for x in s["score"].split("-"))
            if w in reg_of:
                rec[reg_of[w]][0] += 1
                rec[reg_of[w]][1] += gw - gl
            if l in reg_of:
                rec[reg_of[l]][1] -= gw - gl
    seed = sorted(teams, key=lambda t: (-rec[t["region"]][0], -rec[t["region"]][1], t["name"]))
    ctx = {"event": "ARC", "region": None, "month": 12, "year": y, "seed": {t["name"]: i + 1 for i, t in enumerate(seed)}}
    start = len(year.records)
    pairs = [(a, b) for i, a in enumerate(teams) for b in teams[i + 1:]]
    series = run_all([lambda a=a, b=b: play_series(a, b, 3, year.game_fn, dict(ctx, stage="ARC group"))
                      for a, b in pairs])
    won = {t["name"]: 0 for t in teams}
    diff = dict.fromkeys(won, 0)
    h2h = {}
    for s in series:
        won[s["winner"]] += 1
        gw, gl = (int(x) for x in s["score"].split("-"))
        diff[s["winner"]] += gw - gl
        diff[s["loser"]] -= gw - gl
        h2h[frozenset((s["winner"], s["loser"]))] = s["winner"]
    draw = rng(y, "arc-tiebreak")
    tie = {t["name"]: draw.random() for t in teams}
    ranked = sorted(teams, key=lambda t: (-won[t["name"]], -diff[t["name"]], -tie[t["name"]]))
    for k in range(len(ranked) - 1):
        x, z = ranked[k], ranked[k + 1]
        if (won[x["name"]], diff[x["name"]]) == (won[z["name"]], diff[z["name"]]) and \
                h2h.get(frozenset((x["name"], z["name"]))) == z["name"]:
            ranked[k], ranked[k + 1] = z, x
    fctx = dict(ctx, stage="ARC final", seed={ranked[0]["name"]: 1, ranked[1]["name"]: 2})
    final = play_series(ranked[0], ranked[1], 5, year.game_fn, fctx)
    champ = final["_w"]
    games = year.records[start:]
    # ARC MVP: game scores against the season's pools, kept apart from every season stat
    entries = []
    for g in games:
        from .scores import game_stats
        names = {"A": g["blue"], "B": g["red"]}
        slots = {}
        for t in teams:
            slots.update({h: p for p, h in t["starters"].items()})
        for row in game_stats(g, slots) if g.get("rows") else []:
            entries.append({"handle": row["handle"], "team": names[row["side"]],
                            "score": lg.scores.score(row["position"], row["hero"], row["stats"]),
                            "game": (g["ctx"].get("stage"), g["blue"], g["red"], g["ctx"].get("game_no"))})
    placements = {champ["name"]: "1st", final["_l"]["name"]: "2nd"}
    mvp = aw.event_mvp(lg, entries, placements, (y, "ARC", "mvp")) if entries else None
    for h in champ["starters"].values():
        aw.career(lg.players[h])["arc_wins"] += 1
    regions = lg.__dict__.setdefault("arc_wins", {r: 0 for r in REGIONS})
    regions[champ["region"]] += 1
    return {"champion": champ["region"], "final": {k: v for k, v in final.items() if not k.startswith("_")},
            "group": [{k: v for k, v in s.items() if not k.startswith("_")} for s in series],
            "standings": [t["name"] for t in ranked], "mvp": mvp,
            "rosters": {t["region"]: t["starters"] for t in teams}}


# ---------------- December (section 8) ----------------
GROWTH = {"Low": (2.0, 0.3), "Medium": (3.0, 0.8), "High": (4.0, 1.3), "Elite": (5.0, 1.8)}
GROWTH_RANDOM = 1.1
RETIRE_AT = {24: 0.018, 25: 0.073, 26: 0.164, 27: 0.317, 28: 0.582, 29: 1.0}
RETIRE_29_EXCEPT = 0.643
UNSIGNED_X, TOP_QUARTER_X, LIFE = 1.6, 0.6, 0.001
WASHOUT = ((55.0, 0.274), (62.0, 0.146), (68.0, 0.063))
WASHOUT_POOL, WASHOUT_SHIFT = 135, 5.0
COACH_RETIRE, COACH_DRIFT = 0.036, 1.4
LEAVE = {"top": 0.0, "5-6": 0.014, "7": 0.037, "last": 0.086}
REBRAND = {"top": 0.027, "5-6": 0.046, "7": 0.062, "last": 0.079}
LEAVE_REPEAT, NEW_ORG_CHANCE, MAX_TEAMS, MIN_TEAMS = 0.063, 0.092, 12, 8
ROOKIES, ROOKIE_BOOST, ROOKIE_LOW_POOL = (16, 17, 18, 19, 20), 4, 100
ROOKIE_MEAN, ROOKIE_SPREAD, ROOKIE_RANGE = 56.3, 8.4, (44.0, 84.0)
ROOKIE_AGES = ((17, 0.314), (18, 0.386), (19, 0.217), (20, 0.083))
ROOKIE_POTENTIAL = (("Low", 0.216), ("Medium", 0.347), ("High", 0.292), ("Elite", 0.145))
TILT = 7.4
NEW_COACHES, COACH_MEAN, COACH_SPREAD, COACH_RANGE = (1, 2), 61.0, 9.8, (40.0, 95.0)


def pool_size(lg, region):
    return sum(1 for p in lg.players.values() if p["region"] == region and not p.get("retired"))


def step1_aging(year, coy):
    lg, y = year.league, year.year
    for h, p in sorted(lg.players.items()):
        if p.get("retired"):
            continue
        r = rng(y, "aging", h)
        age = p["age"]
        tier = p.get("potential")
        gains = {s: 0.0 for s in SKILLS}
        if age <= 23:
            if age <= 20 and tier in GROWTH:
                base = GROWTH[tier][0]
            elif age <= 23:
                base = GROWTH.get(tier, GROWTH["Medium"])[1]
            gains = {s: base + r.uniform(-GROWTH_RANDOM, GROWTH_RANDOM) for s in SKILLS}
        elif age <= 25:
            gains["fighting"] = r.uniform(0.0, 1.0)
            gains["positioning"] = r.uniform(0.0, 1.0)
        else:
            gains["aim"] = -r.uniform(1.0, 3.0)
            gains["dodge"] = -r.uniform(1.0, 3.0)
            gains["last_hit"] = -r.uniform(0.5, 1.5)
        before = overall(p)
        new = {s: max(1.0, min(100.0, p["skills"][s] + gains[s])) for s in SKILLS}
        trial = dict(p, skills=new)
        ceil = p.get("ceiling")
        if ceil is not None and overall(trial) > ceil and overall(trial) > before:
            k = max(0.0, (ceil - before) / (overall(trial) - before))          # stop at the ceiling
            new = {s: p["skills"][s] + (new[s] - p["skills"][s]) * k for s in SKILLS}
        p["skills"] = {s: round(v, 1) for s, v in new.items()}
        p["overall"] = overall(p)
        p["age"] = age + 1
        if r.random() < 0.004:
            old = p["personality"]
            p["personality"] = roll(r, PERSONALITY_SHARES)
            if p["personality"] != old:
                lg.note(12, p["region"], "personality", h, None, f"Personality changed: {old} -> {p['personality']}")
    for h, c in sorted(lg.coaches.items()):
        if c.get("retired"):
            continue
        r = rng(y, "coach-drift", h)
        for k in COACH_W:
            c[k] = round(max(1.0, min(100.0, c[k] + r.uniform(-COACH_DRIFT, COACH_DRIFT))), 1)
        if h == coy:
            c["strategy"] = round(min(100.0, c["strategy"] + COY_STRATEGY), 1)
        c["overall"] = coach_overall(c)


def retire_player(lg, h, reason):
    p = lg.players[h]
    p["retired"] = True
    t = ro.team_of(lg, h)
    if t:
        ro.release(lg, t, h, 12, reason)
    o = ro.orgless_of(lg, h)
    if o:
        ro.leave_orgless(lg, o, h, 12, reason, refill=False)
    lg.note(12, p["region"], "retire", h, t["name"] if t else None, reason)


def step2_retirements(year, top_quarter, last_pool):
    lg, y = year.league, year.year
    out = {"retired": [], "life": [], "washout": []}
    for h, p in sorted(lg.players.items()):
        if p.get("retired"):
            continue
        r = rng(y, "retire", h)
        age = p["age"]
        chance = RETIRE_AT.get(age, 1.0 if age >= 30 else 0.0)
        if age == 29 and p["pos"] in ("Support", "Jungle") and p["skills"]["positioning"] >= 85:
            chance = RETIRE_29_EXCEPT
        if chance and chance < 1.0:
            if not p.get("pro_roster_this_year"):
                chance *= UNSIGNED_X
            if h in top_quarter:
                chance *= TOP_QUARTER_X
        if r.random() < chance:
            retire_player(lg, h, f"Retired at {age}")
            out["retired"].append(h)
            continue
        if r.random() < LIFE:
            retire_player(lg, h, "Retired: life happens")
            out["life"].append(h)
            continue
        if not p.get("pro_roster_this_year"):
            shift = WASHOUT_SHIFT if last_pool.get(p["region"], 0) > WASHOUT_POOL else 0.0
            band = next((c for top, c in WASHOUT if p["overall"] < top + shift), 0.0)
            if r.random() < band:
                retire_player(lg, h, f"Washed out: unsigned all year, rated {p['overall']}")
                out["washout"].append(h)
    for h, c in sorted(lg.coaches.items()):
        if not c.get("retired") and rng(y, "coach-retire", h).random() < COACH_RETIRE:
            c["retired"] = True
            for r_ in REGIONS:
                for t in lg.teams[r_]:
                    if t.get("coach") == h:
                        t["coach"] = None
            lg.note(12, c.get("region"), "coach-retire", h, None, "Coach retired")
    return out


def step3_contracts(year, coach_changes):
    lg, y = year.league, year.year
    out = {"re-signed": [], "free": []}
    for region in REGIONS:
        order, _ = year.season.standings(region)
        place = {t["name"]: i for i, t in enumerate(order)}
        n = max(1, len(order) - 1)
        for t in order:
            for h in list(lg.roster(t)):
                p = lg.players[h]
                p["contract_years"] = max(0, p.get("contract_years", 0) - 1)
                if p["contract_years"] > 0:
                    continue
                sub = t.get("sub") == h
                r = rng(y, "contract", h)
                keep = 0.476 + 0.02 * (p["overall"] - 69) - 0.03 * min(4, max(0, p["age"] - 27)) - (0.10 if sub else 0)
                keep = min(0.942, max(0.10, keep))
                stay = 0.784 + 0.073 - 0.146 * place[t["name"]] / n
                if p["overall"] >= 85 and place[t["name"]] >= len(order) / 2:
                    stay -= 0.10
                ch = coach_changes.get(t["name"])
                if ch is not None:
                    stay += 0.05 if ch >= 10 else -0.05
                if sub:
                    stay -= 0.15 if p["overall"] >= 75 else 0.10
                stay = min(0.926, max(0.35, stay))
                if r.random() < keep and r.random() < stay:
                    p["contract_years"] = contract_years(p["overall"])
                    lg.note(12, region, "re-sign", h, t["name"], f"Re-signed for {p['contract_years']} years")
                    out["re-signed"].append(h)
                else:
                    ro.release(lg, t, h, 12, "Released: contract ended, re-sign rolls failed")
                    out["free"].append(h)
    return out


def step4_coaches(year):
    lg, y = year.league, year.year
    for region in REGIONS:
        order, _ = year.season.standings(region)
        third = len(order) / 3.0
        exp = ro.expected_ranks(lg, lg.scores, region)
        for i, t in enumerate(order):
            h = t.get("coach")
            if not h:
                continue
            c = lg.coaches[h]
            r = rng(y, "coach-dec", h, t["name"])
            c["contract_years"] = 0 if c.get("interim") else max(0, c.get("contract_years", 0) - 1)
            if c["contract_years"] == 0:
                walk = 0.025 if i < third else 0.055 if i < 2 * third else 0.091
                if r.random() < walk:
                    t["coach"] = None
                    lg.note(12, region, "coach-leave", h, t["name"], f"Walked away (team finished {i + 1})")
                    continue
                c["contract_years"] = coach_contract_years(c["overall"])
                c["interim"] = False
                lg.note(12, region, "coach-re-sign", h, t["name"], f"Re-signed for {c['contract_years']} years")
            gap = (i + 1) - exp[t["name"]]
            fire = 0.314 if gap >= 3 else 0.126 if gap >= 1 else 0.038 if gap == 0 else 0.009
            used = {x["coach"] for reg in REGIONS for x in lg.teams[reg] if x.get("coach")}
            better = [x for k, x in lg.coaches.items() if k not in used and not x.get("retired")
                      and x.get("region") == region and x["overall"] >= c["overall"] + 8]
            if better:
                fire += 0.062
            if r.random() < fire:
                t["coach"] = None
                c["contract_years"] = 0
                best = max(better, key=lambda x: x["overall"]) if better else None
                lg.note(12, region, "coach-fire", h, t["name"],
                        f"Fired: finished {i + 1}, roster expected {exp[t['name']]}"
                        + (f", {best['handle']} ({best['overall']}) available" if best else ""))
    return None


def band(i, n):
    if i < 4:
        return "top"
    if i < 6:
        return "5-6"
    if i < n - 1:
        return "7"
    return "last"


def step5_teams(year):
    lg, y = year.league, year.year
    out = {"left": [], "rebranded": [], "new": []}
    prev = lg.__dict__.setdefault("bottom_two", {})
    for region in REGIONS:
        order, _ = year.season.standings(region)
        n = len(order)
        bottom = {t["name"] for t in order[-2:]}
        for i, t in enumerate(order):
            r = rng(y, "team-fate", t["name"])
            b = band(i, n)
            leave = LEAVE[b] + (LEAVE_REPEAT if t["name"] in bottom and t["name"] in prev.get(region, set()) else 0)
            if r.random() < leave:
                for h in list(lg.roster(t)):
                    ro.release(lg, t, h, 12, f"Released: {t['name']} left the league")
                if t.get("coach"):
                    lg.coaches[t["coach"]]["contract_years"] = 0
                lg.teams[region].remove(t)
                lg.__dict__.setdefault("departed", []).append({"year": y, "team": t})
                lg.note(12, region, "team-leave", t["name"], t["name"], f"Left the league after finishing {i + 1}")
                out["left"].append(t["name"])
                continue
            if r.random() < REBRAND[b]:
                old = t["name"]
                t["name"] = lg.next_org_name(region)
                t.setdefault("names", [old]).append(t["name"])
                lg.note(12, region, "team-rebrand", t["name"], t["name"], f"Rebranded from {old}")
                out["rebranded"].append((old, t["name"]))
        prev[region] = bottom
        for pend in [p for p in lg.pending_orgs if p["region"] == region]:
            if len(lg.teams[region]) >= MAX_TEAMS:
                break
            t = new_org(lg, region, y)
            for pos, h in pend["players"].items():
                if h and h not in lg.on_pro_roster(region) and not lg.players[h].get("retired"):
                    o = ro.orgless_of(lg, h)
                    if o:
                        ro.leave_orgless(lg, o, h, 12, f"Joined {t['name']}", refill=False)
                    t["starters"][pos] = h
                    lg.players[h]["contract_years"] = contract_years(lg.players[h]["overall"])
                    lg.players[h]["pro_roster_this_year"] = True
            lg.note(12, region, "team-new", t["name"], t["name"], f"New org from orgless team {pend['from']}")
            out["new"].append(t["name"])
        lg.pending_orgs = [p for p in lg.pending_orgs if p["region"] != region]
        r = rng(y, "brand-new-org", region)
        if len(lg.teams[region]) < MAX_TEAMS and (r.random() < NEW_ORG_CHANCE or len(lg.teams[region]) < MIN_TEAMS):
            t = new_org(lg, region, y)
            lg.note(12, region, "team-new", t["name"], t["name"], "Brand-new org, builds its roster in free agency")
            out["new"].append(t["name"])
        while len(lg.teams[region]) < MIN_TEAMS:
            t = new_org(lg, region, y)
            lg.note(12, region, "team-new", t["name"], t["name"], "Brand-new org (region below 8 teams)")
            out["new"].append(t["name"])
    return out


def new_org(lg, region, year):
    t = {"name": lg.next_org_name(region), "region": region, "kind": "pro", "coach": None,
         "starters": {pos: None for pos in POSITIONS}, "sub": None, "founded_year": year + 1}
    t["names"] = [t["name"]]
    lg.teams[region].append(t)
    return t


def skills_from(overall_target, pos, r):
    """Skills with a personal tilt of up to +/-7.4, nudged so the position-weighted average equals the overall."""
    raw = {s: overall_target + r.uniform(-TILT, TILT) for s in SKILLS}
    w = OVERALL_W[pos]
    shift = overall_target - sum(raw[s] * x for s, x in zip(SKILLS, w)) / 100.0
    return {s: round(max(1.0, min(100.0, raw[s] + shift)), 1) for s in SKILLS}


def rookie_pool(p, heroes, r):
    pos = p["pos"]
    covers = FLEX_COVERS if pos == "Flex" else (pos,)
    fit = [h for h in heroes if any(x in covers for x in hero_positions(h))]
    size = r.choice((3, 4, 5))
    weights = {h: math.exp(p["affinity"].get(h, 0.0) / AFFINITY_SPREAD) / max(1, len(hero_positions(h))) for h in fit}
    pool = []
    while len(pool) < min(size, len(fit)):
        names = sorted(h for h in weights if h not in pool)
        pool.append(r.choices(names, weights=[weights[h] for h in names])[0])
    sig = max(pool, key=lambda h: (p["affinity"].get(h, 0.0), h))
    return {h: (100 if h == sig else r.randint(85, 99)) for h in pool}, sig


def step6_rookies(year, heroes):
    lg, y = year.league, year.year
    out = {"rookies": {}, "coaches": {}}
    lg.load_handles()
    for region in REGIONS:
        r = rng(y, "rookies", region)
        n = r.choice(ROOKIES) + (ROOKIE_BOOST if pool_size(lg, region) < ROOKIE_LOW_POOL else 0)
        out["rookies"][region] = []
        for i in range(n):
            handle, country = lg.next_handle(region, "players")
            pos = r.choice(POSITIONS)
            ov = round(max(ROOKIE_RANGE[0], min(ROOKIE_RANGE[1], r.gauss(ROOKIE_MEAN, ROOKIE_SPREAD)
                                                 + REGION_OFFSET[region])), 1)
            p = {"handle": handle, "pos": pos, "region": region, "personality": roll(r, PERSONALITY_SHARES),
                 "age": roll(r, ROOKIE_AGES), "potential": roll(r, ROOKIE_POTENTIAL), "nationality": country,
                 "affinity": {h: roll_affinity(random.Random(f"affinity-{y}-{h}-{handle}")) for h in heroes},
                 "rookie_year": y + 1, "contract_years": 0, "pro_roster_this_year": False,
                 "hiatus_months_left": 0, "scores": []}
            p["skills"] = skills_from(ov, pos, r)
            p["overall"] = overall(p)
            p["ceiling"] = round(min(CEILING_CAP, p["overall"] + CEILING_ALLOWANCE[p["potential"]]), 1)
            p["pool"], p["signature"] = rookie_pool(p, heroes, r)
            lg.players[handle] = p
            lg.note(12, region, "rookie", handle, None,
                    f"Rookie {pos}, {p['age']}, rated {p['overall']}, {p['potential']} potential")
            out["rookies"][region].append(handle)
        # new coaches: 1-2, plus one per new org in a region with fewer than 3 unemployed coaches
        used = {t["coach"] for t in lg.teams[region] if t.get("coach")}
        free = [c for k, c in lg.coaches.items() if k not in used and not c.get("retired") and c.get("region") == region]
        extra = sum(1 for t in lg.teams[region] if t.get("founded_year") == y + 1) if len(free) < 3 else 0
        out["coaches"][region] = []
        for _ in range(r.choice(NEW_COACHES) + extra):
            handle, country = lg.next_handle(region, "coaches")
            c = {"handle": handle, "nationality": country, "region": region, "contract_years": 0, "interim": False}
            for k in COACH_W:
                c[k] = round(max(COACH_RANGE[0], min(COACH_RANGE[1], r.gauss(COACH_MEAN, COACH_SPREAD))))
            c["overall"] = coach_overall(c)
            lg.coaches[handle] = c
            lg.note(12, region, "coach-new", handle, None, f"New coach, rated {c['overall']}")
            out["coaches"][region].append(handle)
    return out


def step7_free_agency(year):
    lg, y = year.league, year.year
    for t in (t for region in REGIONS for t in lg.teams[region]):
        t["benched"] = None                              # a new year: every Sub can win a spot back
    for region in REGIONS:
        r = rng(y, "fa-coaches", region)
        for t in lg.teams[region]:
            if not t.get("coach"):
                ro.hire_coach(lg, t, r, 12, "Hired in the December window")
    hold = ro.roll_holdouts(lg, 12)
    for region in REGIONS:
        r = rng(y, "fa", region)
        target = {t["name"]: r.choice((6, 7)) for t in lg.teams[region]}
        while True:
            order = list(lg.teams[region])
            r.shuffle(order)
            signed = False
            for t in order:
                missing = [p for p in POSITIONS if not t["starters"].get(p)]
                if missing:
                    pos = missing[0]
                elif ro.roster_size(lg, t) < target[t["name"]]:
                    weakest = min((h for h in t["starters"].values()), key=lambda h: lg.players[h]["overall"])
                    pos = lg.players[weakest]["pos"]
                else:
                    continue
                if ro.sign(lg, t, pos, r, 12, f"December window at {pos}", hold, december=True):
                    signed = True
            if not signed:
                break
    ro.end_window(lg)


def step8_orgless(year):
    lg, y = year.league, year.year
    for region in REGIONS:
        lg.remember_names(region)
        lg.orgless[region] = []
    lg.year = y + 1
    lg.roll_orgless(12, "december-orgless")
    lg.year = y
    for p in lg.players.values():
        p["pro_roster_this_year"] = False
    for region in REGIONS:
        for h in lg.on_pro_roster(region):
            lg.players[h]["pro_roster_this_year"] = True


def december(year, heroes):
    """The whole end of year: awards, the ARC, December steps 1-8, and the Year in Review."""
    lg, y = year.league, year.year
    review = {"year": y, "pool_start": dict(lg.__dict__.get("pool_start", {r: pool_size(lg, r) for r in REGIONS}))}
    awards_out = yearly_awards(year)
    review["awards"] = awards_out
    review["arc"] = arc(year, awards_out)
    # top quarter of each region at each position by season game score (retirement x0.6)
    top_q = set()
    for r in REGIONS:
        for pos in POSITIONS:
            hs = [h for h in {g["handle"] for g in lg.scores.games if g["position"] == pos}
                  if lg.players[h]["region"] == r]
            hs.sort(key=lambda h: -(lg.scores.season_average(h) or 0))
            top_q |= set(hs[:max(1, len(hs) // 4)])
    for h in {g["handle"] for g in lg.scores.games}:
        lg.players[h]["last_season_avg"] = lg.scores.season_average(h)
    coach_changes = {}
    for e in lg.log:
        if e["kind"] == "coach-hire" and e["year"] == y and e["team"]:
            new = lg.coaches.get(e["who"])
            fired = next((x for x in lg.log if x["kind"] == "coach-fire" and x["team"] == e["team"] and x["year"] == y), None)
            old = lg.coaches.get(fired["who"]) if fired else None
            coach_changes[e["team"]] = (new["overall"] - old["overall"]) if new and old else 0
    coy = (awards_out.get("Coach of the Year") or {}).get("winner")
    step1_aging(year, coy)
    review["retirements"] = step2_retirements(year, top_q, lg.__dict__.get("pool_last_december", {}))
    review["retirements_by_region"] = {r: {k: [h for h in v if lg.players[h]["region"] == r]
                                           for k, v in review["retirements"].items()} for r in REGIONS}
    review["pool_after_retirements"] = {r: pool_size(lg, r) for r in REGIONS}
    review["contracts"] = step3_contracts(year, coach_changes)
    step4_coaches(year)
    review["teams"] = step5_teams(year)
    review["new"] = step6_rookies(year, heroes)
    review["pool_after_rookies"] = {r: pool_size(lg, r) for r in REGIONS}
    step7_free_agency(year)
    step8_orgless(year)
    review["records_broken"] = [b for b in aw.records(lg)["broken"] if b["year"] == y]
    review["career_leaders"] = aw.career_leaders(lg)
    review["events"] = [{"event": h["event"], "region": h["region"],
                         "champion": next((n for n, p in h["placements"].items() if p == "1st"), None),
                         "mvp": (h["mvp"] or {}).get("winner")} for h in lg.history if h["year"] == y]
    review["moves"] = [e for e in lg.log if e["year"] == y]
    lg.pool_last_december = {r: pool_size(lg, r) for r in REGIONS}
    lg.pool_start = dict(lg.pool_last_december)
    return review
