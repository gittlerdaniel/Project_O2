"""Take back the last week played, when it was the first BvT-TV week of a month (Dan, Dec 26: redo year1h's week 5, which
was drafted from a ratings table that jumped overnight). Every other rewind uses the copy the season tool now keeps from
before each week (tools/o2_season.py redo).

A BvT-TV week changes: the game records, the step counters, each team's read of the meta, BvT-TV champions and streaks,
the BvT-TV score rows, the comfort and showcase of everyone who played, the champion-run record, and orgless players who
walked away. Players come back exactly from the copies each game keeps. Anything it can't take back stops it."""
import copy

from .awards import note_bvt_run, records
from .drafter import BVT_READ_BONUS, catch_up
from .league import REGIONS
from .year import heroes_by_team


def undo_bvt_week(y, jobs, before):
    """jobs: {record number: engine job} for the week's games. before: the ratings table teams used until this week,
    which started by moving every read to y.truth at once."""
    lg, wk, month = y.league, y.week_no, y.month
    if y.step != 1 or not y.steps or y.steps[-1]["kind"] != "bvt":
        raise ValueError("only the first BvT-TV week of a month, just played, can be taken back")
    n = y.steps[-1]["games"]
    start = len(y.records) - n
    recs = y.records[start:]
    if any(g["ctx"].get("event") != "BvT-TV" or g["ctx"].get("week") != wk for g in recs):
        raise ValueError("the last games on record are not this week's")
    if set(range(start, len(y.records))) - set(jobs):
        raise ValueError("this week's saved game jobs are missing")
    moves = [e for e in lg.log if e["year"] == y.year and e["month"] == month]
    if any(e["kind"] not in ("orgless-leave", "orgless-join") for e in moves):
        raise ValueError("a roster move this week can't be taken back: " + ", ".join(sorted({e["kind"] for e in moves})))
    if moves and lg.log[-len(moves):] != moves:
        raise ValueError("the season log is not in order")
    teams = {t["name"]: t for r in REGIONS for t in lg.teams[r] + lg.orgless[r]}
    champs = {}
    for r in REGIONS:                                        # who held BvT-TV before this week
        champion, streak, out = None, 0, None
        for w in y.bvt[r].weeks[:-1]:
            out, streak = None, streak + 1 if w["champion"] == champion else 1
            champion = w["champion"]
            if w.get("sits_out_next"):
                champion, streak, out = None, 0, w["sits_out_next"]
        for e in lg.log:                                     # a core that stayed together under a new name
            if e["kind"] == "orgless-rename" and e["who"] == champion and champion not in teams:
                champion = e["team"]
            if e["kind"] == "buyout" and e["who"] == champion:   # an org signed the whole team: its title was left open
                champion, streak = None, 0
        if champion is not None and champion not in teams:
            gone = next((s["team"] for i in range(start, len(y.records)) for s in jobs[i]["players"].values()
                         if s["team"] == champion), None)
            if gone is None:
                raise ValueError(f"last BvT-TV champion {champion} no longer exists")
            six = next(s["players"] for i in range(start, len(y.records)) for s in jobs[i]["players"].values()
                       if s["team"] == champion)            # it broke up after winning, and still defended its title
            champs[r] = ({"name": champion, "region": r, "kind": "orgless", "coach": None, "sub": None,
                          "starters": {p["pos"]: p["handle"] for p in six}}, streak, out)
            continue
        champs[r] = (teams.get(champion), streak, out)

    # nothing below can fail
    for e in [m for m in reversed(moves) if m["kind"] == "orgless-leave"]:   # the player who walked away gets his place back
        teams[e["team"]]["starters"][lg.players[e["who"]]["pos"]] = e["who"]
    if moves:
        del lg.log[-len(moves):]
    seen = set()
    for i in range(start, len(y.records)):
        for side in "AB":
            for old in jobs[i]["players"][side]["players"]:
                if old["handle"] not in seen:
                    seen.add(old["handle"])
                    p = lg.players[old["handle"]]
                    p.clear()
                    p.update({k: copy.deepcopy(v) for k, v in old.items() if k != "_series_mod"})
    lg.month_played = {}
    lg.scores.bvt[:] = [b for b in lg.scores.bvt if not (b["month"] == month and b["week"] == wk)]

    played = heroes_by_team(recs)
    truth = {h: t for h, t in y.truth.items() if h not in y.live["locked"]}
    for t in y.all_teams():
        read = y.reads.get(t["name"])
        if read is None:
            continue
        base = catch_up(read.drafting)
        for h, tr in truth.items():
            if h in read.read:
                k = min(1.0, base + BVT_READ_BONUS * read.bvt_weeks.get(h, 0))
                read.read[h] = (read.read[h] - k * tr) / (1 - k)
        for h in played.get(t["name"], ()):
            read.bvt_weeks[h] -= 1
            if read.bvt_weeks[h] <= 0:
                del read.bvt_weeks[h]
    for read in y.reads.values():
        for h, t in before.items():
            if h in read.read:
                read.read[h] += t - y.truth.get(h, t)
    y.truth.update(before)
    for read in y.reads.values():
        read.pro = {}                                        # results count again from this week, step by step

    for r in REGIONS:
        b = y.bvt[r]
        b.weeks.pop()
        b.champion, b.streak, b.sits_out = champs[r]
    del y.records[start:]
    y.steps.pop()
    y.week_no -= 1
    y.step -= 1
    records(lg)["team"].pop("longest BvT-TV champion run", None)
    run = {r: [None, 0] for r in REGIONS}
    for i in range(max(len(y.bvt[r].weeks) for r in REGIONS)):
        for r in REGIONS:
            w = y.bvt[r].weeks[i]
            run[r] = [w["champion"], run[r][1] + 1 if w["champion"] == run[r][0] else 1]
            if w.get("sits_out_next"):
                run[r] = [None, 0]
            else:
                note_bvt_run(lg, y.year, r, *run[r])
    return {"week": wk, "games": n, "back": [(e["who"], e["team"]) for e in moves if e["kind"] == "orgless-leave"]}
