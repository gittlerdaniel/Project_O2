"""In-season systems wired into the year loop (Dan, Dec 20 spec sections 2-6). install(year) adds the hooks; it runs
when a Year is made and again after a saved year is loaded (o2/year.py INSTALLERS).

Before every week: newly released Heroes get their affinity rolls; teams missing a starter play their Sub or sign a
stand-in.
After every BvT-TV week: BvT-TV rows go to their own pool; comfort +0.31 per game; free agents whose team won a series
get the x1.19 showcase; the BvT-TV champion-run record; orgless weekly churn.
After every event: game scores (official games); comfort +0.62 per game; career stats; single-game records; event MVP
by the panel; titles and results; orgless showcases; the orgless 22.2% new-org roll; struggling-team moves and orgless
standouts; the post-Masters windows (April, July); mid-season coach firing (July); then the month's practice, comfort
decay, hiatuses, orgless monthly churn, and stand-ins again.
"""
from . import awards, comfort as cf, rosters as ro
from .league import REGION_TAG, rng
from .scores import ScoreBook, is_official
from .season import REGIONS
from .year import INSTALLERS


def install(year):
    lg = year.league
    if getattr(lg, "scores", None) is None or lg.scores.year != year.year:
        lg.scores = ScoreBook(year.year)
    lg.__dict__.setdefault("month_played", {})
    lg.__dict__.setdefault("released_rolled", set())
    lg.__dict__.setdefault("pending_orgs", [])
    lg.__dict__.setdefault("history", [])
    if getattr(lg, "pool_start_year", None) != year.year:
        from .offseason import pool_size
        lg.pool_start = {r: pool_size(lg, r) for r in REGIONS}
        lg.pool_start_year = year.year
    year.before_step.append(before_step)
    year.after_week.append(after_week)
    year.after_event.append(after_event)


INSTALLERS.append(install)


# ---------------- helpers ----------------
def teams_by_name(lg):
    return {t["name"]: t for r in REGIONS for t in lg.teams[r] + lg.orgless[r]}


def slots(tb, names):
    """{handle: roster position} for the two teams of a game."""
    out = {}
    for n in names.values():
        t = tb.get(n)
        if t:
            out.update({h: pos for pos, h in t["starters"].items() if h})
    return out


def average_player(lg):
    """Mean overall of the players on a team, pro and orgless."""
    on = [lg.players[h]["overall"] for t in teams_by_name(lg).values() for h in t["starters"].values() if h in lg.players]
    return sum(on) / len(on)


def new_heroes(year, month):
    """Heroes in their first two months after release (x3 learning)."""
    return {h for h, rel in year.live["released"].items()
            if rel["year"] == year.year and 0 <= month - rel["month"] < cf.NEW_HERO_MONTHS}


def gain_for(year, handle, hero, base, month, tb_team=None):
    lg = year.league
    p = lg.players.get(handle)
    if p is None:
        return
    team = ro.team_of(lg, handle)
    cf.gain(p, hero, base, ro.coach_dev(lg, team), hero in new_heroes(year, month))
    lg.month_played.setdefault(handle, set()).add(hero)


def strong_heroes(year):
    """Heroes above 50% public win rate this month (o2/public_rates.py from the season's official games)."""
    from .public_rates import week as public_week
    import json
    import os
    from .year import ROOT
    meta_all = json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"]
    meta = {n: (h["difficulty"], h["popularity"]) for n, h in meta_all.items() if n not in year.live["locked"]}
    pro = {}
    for g in year.league.scores.games:
        rec = pro.setdefault(g["hero"], {"games": 0, "wins": 0, "k": 0, "d": 0, "a": 0})
        rec["games"] += 1
        rec["wins"] += int(bool(g["win"]))
    rates = public_week(pro, {}, {}, year.year, year.week_no, meta=meta)
    return {h for h, v in rates.items() if v["win_rate"] > cf.STRONG_LINE}


# ---------------- hooks ----------------
def before_step(year, month):
    lg = year.league
    if not lg.__dict__.get("flex_cleaned"):                            # Dan, Dec 29
        cf.drop_flex_junglers(lg.players)
        lg.flex_cleaned = True
    for h in year.live["released"]:
        if h not in lg.released_rolled:
            cf.release(lg.players, h, year.year)
            lg.released_rolled.add(h)
        if h not in lg.__dict__.setdefault("start_given", set()):       # Dan, Dec 29 (a season under way gets it too)
            cf.give_start(lg.players, h, average_player(lg))
            lg.start_given.add(h)
    ro.fill_missing(lg, month, rng(year.year, year.week_no, "standins"))


def after_week(year, month, week_no, recs):
    lg = year.league
    for g in recs:
        names = {"A": g["blue"], "B": g["red"]}
        if g.get("rows"):
            lg.scores.add_bvt(g, names, month, week_no, slots(teams_by_name(lg), names))
            for r in g["rows"]:
                gain_for(year, r["handle"], r["name"], cf.BVT_GAIN, month)
        winner = next((t for t in lg.orgless[g["ctx"].get("region")] + lg.teams[g["ctx"].get("region")]
                       if t["name"] == g["winner"]), None) if g["ctx"].get("region") else None
        if winner:
            pro = lg.on_pro_roster(winner["region"])
            for h in lg.roster(winner):
                if h not in pro:
                    lg.players[h].setdefault("showcase", {})["bvt_win"] = True
    for r in REGIONS:
        b = year.bvt[r]
        if b.champion is not None:
            awards.note_bvt_run(lg, year.year, r, b.champion["name"], b.streak)
    ro.orgless_weekly(lg, month, week_no)
    ro.open_titles(lg, year.bvt)


def after_event(year, month, events, recs):
    lg = year.league
    tb = teams_by_name(lg)
    # 1. scores, comfort, careers, single-game records
    for g in recs:
        if not is_official(g["ctx"]) or not g.get("rows"):
            continue
        names = {"A": g["blue"], "B": g["red"]}
        start = len(lg.scores.games)
        lg.scores.add_game(g, names, month, year.week_no, slots(tb, names))
        for e in lg.scores.games[start:]:
            awards.add_game_stats(lg, e)
            gain_for(year, e["handle"], e["hero"], cf.OFFICIAL_GAIN, month)
        awards.check_single(lg, year.year, month, g, lg.scores.games[start:])
    lg.scores.use_seed = False
    # 2. per event: MVP, titles and results, streaks, orgless showcases and the new-org roll
    by_region, bought = {}, []
    for ev in events:
        region = ev.get("region")
        games = lg.scores.event_games(ev["event"], region)
        mvp = awards.event_mvp(lg, games, ev["placements"], (year.year, month, ev["event"], region, "mvp"))
        if mvp:
            awards.career(lg.players[mvp["winner"]])["mvps"] += 1
        awards.add_event_result(lg, year.year, ev, tb)
        awards.note_event_streaks(lg, year.year, ev)
        lg.history.append({"year": year.year, "month": month, "event": ev["event"], "region": region,
                           "type": ev.get("type"), "placements": ev["placements"], "mvp": mvp})
        if region:
            by_region[region] = ev["event"]
            orgless_showcase(lg, ev, games, tb)
            for org, old in ro.orgless_buyout(lg, year.season, month, ev):
                bought.append(org)
                b = year.bvt[region]
                if b.champion is not None and b.champion["name"] == old:
                    b.champion, b.streak = None, 0             # the orgless team is gone, so its BvT-TV title is open
            orgless_new_org_roll(lg, year, month, ev)
    # 3. roster moves after the event
    lg.hold_seats = True                                  # an orgless team's lost seats wait for step 4's decision
    ro.struggling_moves(lg, year.season, lg.scores, month, by_region, bought,
                        {ev["region"]: ev["placements"] for ev in events if ev.get("region")})
    if month in (4, 7):                                   # post-Masters signing windows
        hold = ro.roll_holdouts(lg, month)
        ro.seventh_player(lg, month, hold)
        ro.end_window(lg)
    if month == 7:
        ro.midseason_firing(lg, year.season, lg.scores, month)
    # 4. the month: practice, decay, hiatuses, orgless churn, stand-ins
    monthly(year, month)
    ro.hiatus_monthly(lg, month)
    lg.hold_seats = False
    ro.orgless_monthly(lg, month, events, year.bvt)
    ro.open_titles(lg, year.bvt)
    ro.fill_missing(lg, month, rng(year.year, month, "standins-after"))


def orgless_showcase(lg, ev, games, tb):
    """x1.38 for an orgless player who won a match at the event; x1.62 for each orgless team's best performer."""
    org = {t["name"] for t in lg.orgless[ev["region"]]}
    for s in ev.get("series", []):
        w = s.get("winner")
        if w in org:
            for h in lg.roster(tb[w]):
                lg.players[h].setdefault("showcase", {})["orgless_win"] = True
    per_team = {}
    for g in games:
        if g["team"] in org:
            per_team.setdefault(g["team"], {}).setdefault(g["handle"], []).append(g["score"])
    for team, players in per_team.items():
        best = max(players, key=lambda h: (sum(players[h]) / len(players[h]), h))
        lg.players[best].setdefault("showcase", {})["orgless_best"] = True


def orgless_new_org_roll(lg, year, month, ev):
    """An orgless team that reaches a regional event's semifinal (top 4, flagged reading): 22.2% to become a new org
    at December step 5, with its six players at that point who are still unsigned then."""
    region = ev["region"]
    for t in lg.orgless[region]:
        if ev["placements"].get(t["name"]) in ("1st", "2nd", "3rd", "4th"):
            if rng(year.year, month, "new-org", t["name"]).random() < ro.NEW_ORG:
                lg.pending_orgs.append({"region": region, "from": t["name"], "month": month,
                                        "players": dict(t["starters"])})
                lg.note(month, region, "new-org", t["name"], t["name"],
                        f"Reached the top 4 at {ev['event']}; will join as a new org in December")


def monthly(year, month):
    """Practice (2 Heroes, +1.7 each) for every active player, then decay of everything unplayed this month."""
    lg = year.league
    from .draft import built_heroes
    heroes = [h for h in built_heroes(include_locked=True) if h not in year.live["locked"]]
    new = new_heroes(year, month)
    strong = strong_heroes(year)
    for h, p in sorted(lg.players.items()):
        if p.get("retired") or p.get("hiatus_months_left"):
            continue
        for hero in cf.practice_pick(p, heroes, new, strong, rng(year.year, month, "practice", h)):
            gain_for(year, h, hero, cf.PRACTICE_GAIN, month)
        cf.decay(p, lg.month_played.get(h, set()))
    lg.month_played = {}
