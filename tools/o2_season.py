"""Run a simulated pro year week by week (Dan, Dec 20).

  python tools/o2_season.py new --tag year1                 # Year 0 setup -> out/season/year1/state.pkl
  python tools/o2_season.py week --tag year1 --workers 16   # play the next week, save, print a summary
  python tools/o2_season.py week --tag year1 --weeks 4      # play the next 4 weeks (a month), saving after each
  python tools/o2_season.py status --tag year1
  python tools/o2_season.py december --tag year1 --workers 16   # after November: awards, the ARC, December, Year in Review
  python tools/o2_season.py next-year --tag year1           # start the next year on the same league (keeps a copy)
  python tools/o2_season.py games --tag year1 --team "Zenith Gaming" --month 2   # list played games and their numbers
  python tools/o2_season.py replay --tag year1 --game 123   # re-play game 123 exactly and save a replay for the viewer
  python tools/o2_season.py news --tag year1                # every roster move so far this year, and roster_news.json
  python tools/o2_season.py orgless --tag year1          # every orgless team's current six
  python tools/o2_season.py redo --tag year1             # take back the last week, so `week` plays it again
  python tools/o2_season.py regame --tag year1 --game 898   # play one game of the last BvT-TV week again; the rest keep their results
  python tools/o2_season.py bvt-priority --tag year1        # (re)write out/bvt/week_<year>_<week>.json for every BvT-TV week

After each BvT-TV week, out/bvt/week_<year>_<week>.json is written for the BvT-TV hero priority graphic:
  {"format": "bvt-priority", "version": 1, "year": Y, "week": W,
   "games": [{"region", "bans": [[side, Hero], ...], "picks": [[side, Hero, position], ...]}]}
side is the drafter's "B" (blue) or "R" (red); bans and picks are in draft order; W is the same week number as
out/season/<tag>/week_NN.json.

Weeks 1-3 of a month are BvT-TV, week 4 is the month's event. A week that starts a patch month (January, March, May,
August, September, October) needs --changed "Hero,Hero" (or --changed "" for none): the patch's true strengths are read
from data/strength.json (Dan's balance batch for that patch). --changed none means no Heroes changed (PowerShell drops an
empty "" argument). Each week writes out/season/<tag>/week_NN.json.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from o2.league import setup_year0                     # noqa: E402
from o2.year import PATCH_MONTH, Year, draft_reset, load_truth     # noqa: E402


def path(tag, name="state.pkl"):
    return os.path.join(ROOT, "out", "season", tag, name)


def summary(out):
    s = {"month": out["month"], "week": out["week"], "kind": out["kind"], "games": out["games"],
         "capped": out["capped"], "patch": out["patch"]}
    if out["kind"] == "bvt":
        s["bvt"] = {w["region"]: {"champion": w["champion"], "teams": w["teams"]} for w in out["bvt"]}
    else:
        s["events"] = [{"event": e["event"], "region": e.get("region"),
                        "placements": e["placements"]} for e in out["events"]]
    return s


def stash_jobs(y, tag):
    """Move each new game's engine job (seed, Hero lineups, the players as they were that day) out of the saved state
    into out/season/<tag>/jobs/, so any game can be re-played exactly for a replay without bloating state.pkl."""
    import gzip
    import pickle
    new = {i: r.pop("job") for i, r in enumerate(y.records) if "job" in r}
    if not new:
        return
    name = f"jobs_{min(new):05d}_{max(new):05d}.pkl.gz"
    os.makedirs(path(tag, "jobs"), exist_ok=True)
    with gzip.open(path(tag, os.path.join("jobs", name)), "wb") as fh:
        pickle.dump(new, fh)
    for i in new:
        y.records[i]["job_file"] = name


def drafted(g):
    """{handle: the position he was drafted at} for one game record."""
    who = {(r["team"], r["name"]): r["handle"] for r in g["rows"]}
    return {who[k]: pos for sd, h, pos in g["draft"]["picks"] if (k := ("A" if sd == "B" else "B", h)) in who}


def week_report(y, start):
    """Everything the week's narration needs (Pro Play "Narration"): per game the picks and bans by team, players and
    their K/D/A, kills, objectives, length, the Standout (best game score on the winning team) and the engine's own
    event log (kills, ultimates, objectives, structures). Pops the event logs out of the records so state.pkl stays
    small."""
    from o2.inseason import slots, teams_by_name
    from o2.scores import game_stats
    lg = y.league
    tb = teams_by_name(lg)
    games = []
    for i in range(start, len(y.records)):
        g = y.records[i]
        ev = g.pop("events", None) or []
        side_name = {"A": g["blue"], "B": g["red"]}
        draft_side = {"B": g["blue"], "R": g["red"]}
        handle = {(r["team"], r["name"]): r["handle"] for r in g["rows"]}
        raw = {(r["team"], r["name"]): r for r in g["rows"]}
        sc = []
        # positions as they were drafted: a player may have changed teams since (Dan, Jan 2: a Flex scored as a Tank)
        for row in game_stats(g, {**slots(tb, side_name), **drafted(g)}):
            sc.append(dict(row, score=lg.scores.score(row["position"], row["hero"], row["stats"])))
        best = max((r for r in sc if r["win"]), key=lambda r: r["score"], default=None)
        c = g["ctx"]
        games.append({"match": c.get("match"),
            "game": i, "event": c.get("event"), "region": c.get("region"), "stage": c.get("stage"),
            "game_no": c.get("game_no"), "blue": g["blue"], "red": g["red"],
            "bans": [[draft_side[sd], h] for sd, h in g["draft"]["bans"]],
            "picks": [[draft_side[sd], h, pos, handle.get(("A" if sd == "B" else "B", h))]
                      for sd, h, pos in g["draft"]["picks"]],
            "winner": g["winner"], "minutes": g["end"], "capped": g.get("capped"),
            "kills": {side_name[t]: sum(r["k"] for r in g["rows"] if r["team"] == t) for t in "AB"},
            "objectives": [dict(o, team=side_name.get(o["team"], o["team"])) for o in g.get("objectives", [])],
            "players": [{"team": side_name[r["side"]], "handle": r["handle"], "hero": r["hero"],
                         "position": r["position"], "kda": f"{r['k']}/{r['d']}/{r['a']}", "score": r["score"],
                         "souls": raw.get((r["side"], r["hero"]), {}).get("souls"),
                         "purse": raw.get((r["side"], r["hero"]), {}).get("purse"),
                         "still_s": raw.get((r["side"], r["hero"]), {}).get("still_s")}
                        for r in sc],
            "standout": {"handle": best["handle"], "hero": best["hero"], "score": best["score"],
                         "kda": f"{best['k']}/{best['d']}/{best['a']}"} if best else None,
            "events": [dict(e, team=side_name.get(e.get("team"), e.get("team")),
                            **({"winner": side_name.get(e["winner"], e["winner"])} if e.get("winner") else {}))
                       for e in ev]})
    return games


def refresh_seed(y):
    """A Year 1 already under way takes the current data/score_seed.json until its own official games replace it."""
    from o2.scores import ScoreBook
    sb = getattr(y.league, "scores", None)
    if sb is not None and y.year == 1 and sb.use_seed:
        sb.seed = ScoreBook(1).seed


JUMPED = "2026-12-25 kill fix"


def prior_table(y):
    """The ratings before the Dec 23-25 engine fixes, kept in data/strength_sources.json (for undoing week 5's jump)."""
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))["patches"]
    old = next(p["prior"] for p in src if p["tag"] == "sides")
    return {h: t for h, t in old.items() if h in y.truth}


def refresh_draft_data(y):
    """A season under way takes a corrected data/strength.json once; teams then drift to it week by week (Dan, Dec 25).
    Patch updates don't come through here: they reach teams through --changed and the weekly catch-up."""
    now = draft_reset()
    if now is None or getattr(y, "draft_reset", None) == now:
        return False
    before = None
    if getattr(y, "draft_reset", None) == JUMPED:            # year1h's week 5: every read jumped at once; take it back
        before = prior_table(y)
    y.correct_truth({h: t for h, t in load_truth().items() if h in y.truth}, before)
    y.draft_reset = now
    print(f"draft data corrected for every team ({now})")
    return True


def refresh_signatures(y):
    """A season under way gets the signature fix once (Dan, Dec 25; o2/meta.py)."""
    from o2.meta import fix_signatures
    moved = fix_signatures(y.league)
    if moved:
        print(f"signatures updated for {len(moved)} pros:")
        for who, pos, old, new in moved:
            print(f"    {who} ({pos}): {old} -> {new}")
    return moved


def refresh_orgless_names(y):
    """A season under way learns its used orgless names once (Dan, Dec 27; o2/rosters.py)."""
    from o2.rosters import fix_orgless_names
    back = fix_orgless_names(y.league, y.records)
    for wrong, own in back:
        print(f"orgless names: the team that renamed itself {wrong} is {own} again")
    return back


def refresh_broken_up(y):
    """A season under way gets Nerf Jungle back once (Dan, Dec 28; o2/rosters.py)."""
    from o2.rosters import bring_back
    if getattr(y.league, "brought_back", False):
        return None
    six = bring_back(y.league)
    if six:
        print(f"Nerf Jungle Esports are back together: {', '.join(six)}")
    elif y.year == 1 and (y.month, y.step) == (4, 1):
        print("NOTE: Nerf Jungle Esports could not be brought back (a player isn't free any more)")
    return six


def refresh_walks(y):
    """A season under way (Dan, Dec 28): BvT-TV games played before scores were kept with them get theirs, and the two
    players who left for no reason go back (o2/rosters.py)."""
    from o2.rosters import undo_walks
    from o2.scores import game_stats
    sb = y.league.scores
    old = {}                       # a player can have the same line twice in a week, so each key holds a list (Dec 29)
    for b in sb.bvt:
        if "score" not in b:
            old.setdefault((b["week"], b["handle"], b["hero"], b["k"], b["d"], b["a"], b["win"]), []).append(b)
    if old:
        for g in y.records:
            c = g["ctx"]
            if c.get("event") != "BvT-TV" or not g.get("rows"):
                continue
            for r in game_stats(g):
                same = old.get((c.get("week"), r["handle"], r["hero"], r["k"], r["d"], r["a"], r["win"]))
                if same:
                    b = same.pop(0)
                    b["score"] = sb.score(b["position"], b["hero"], r["stats"])
        print(f"BvT-TV form: scores filled in, {sum(map(len, old.values()))} missing")
    for h, team, new in undo_walks(y.league):
        print(f"{h} is back on {team} ({new} is a free agent again)")


def refresh_may(y):
    """A season under way (Dan, Dec 29): three team names, Team Sign Us and Jeongwoo go back once May is over."""
    from o2.rosters import fix_may
    if y.year != 1 or (y.month, y.step) != (6, 0):
        return
    for line in fix_may(y.league):
        print(line)


# Roster news (Dan, Dec 25: "how will i know when events like players being dropped or orgless teams being signed?")
NEWS_ORDER = ("buyout", "new-org", "release", "bench", "sign", "lineup", "coach-fire", "coach-hire", "hiatus", "hiatus-return")


def news(log):
    """Log entries that are news: every pro-team move, and what happened to each orgless team."""
    keep = [e for e in log if e["kind"] in NEWS_ORDER or e["kind"].startswith("orgless")]
    return sorted(keep, key=lambda e: (e["year"], e["month"], e["region"] or "", e["kind"].startswith("orgless"),
                                       NEWS_ORDER.index(e["kind"]) if e["kind"] in NEWS_ORDER else 99))


def news_line(e):
    who, team, why = e["who"], e["team"], e["reason"]
    k = e["kind"]
    said = {"sign": f"{team} signed {who}", "release": f"{team} dropped {who}", "bench": f"{team} benched {who}",
            "lineup": f"{team} now start {who}", "buyout": f"{team} dropped their whole roster and signed {who} (orgless)",
            "new-org": f"{team} will become a new org",
            "coach-fire": f"{team} fired coach {who}", "coach-hire": f"{team} hired coach {who}",
            "hiatus": f"{who} left {team}'s lineup for a break", "orgless": f"New orgless team: {team}",
            "orgless-apart": f"{team} (orgless) split up", "orgless-leave": f"{who} left {team} (orgless)",
            "orgless-join": f"{who} joined {team} (orgless)",
            "orgless-rename": f"{who} (orgless) renamed {team}", "orgless-core": f"{team} (orgless) rebuilt"}
    six = f": {', '.join(e['players'])}" if e.get("players") else ""
    return f"{e['region']}: {said.get(k, f'{who} ({team})')}. {why}{six}"


def print_orgless(y):
    """Every orgless team's six right now."""
    for region, teams in y.league.orgless.items():
        print(region)
        for t in teams:
            print(f"    {t['name']}: " + ", ".join(f"{h or 'open'} ({pos})" for pos, h in t["starters"].items()))


def print_news(entries):
    if not entries:
        print("  roster news: none")
        return
    print("  roster news:")
    for e in entries:
        print("    " + news_line(e))


def rescore(y, games):
    """Game scores and Standouts of a week report again, from the saved game rows (nothing is replayed)."""
    from o2.inseason import slots, teams_by_name
    from o2.scores import game_stats
    tb = teams_by_name(y.league)
    for w in games:
        g = y.records[w["game"]]
        if g["blue"] != w["blue"] or g["red"] != w["red"] or g["end"] != w["minutes"]:
            raise ValueError(f"game {w['game']} in the week file isn't this year's game")
        rows = [dict(r, score=y.league.scores.score(r["position"], r["hero"], r["stats"]))
                for r in game_stats(g, {**slots(tb, {"A": g["blue"], "B": g["red"]}), **drafted(g)})]
        new = {r["handle"]: r for r in rows}
        for p in w["players"]:
            p["score"] = new[p["handle"]]["score"]
        best = max((r for r in rows if r["win"]), key=lambda r: r["score"], default=None)
        w["standout"] = {"handle": best["handle"], "hero": best["hero"], "score": best["score"],
                         "kda": f"{best['k']}/{best['d']}/{best['a']}"} if best else None


# Weekly check (Dan, Dec 22: catch bugs in week 1, not 70% into a season): flags for a look, not errors
CHECK_KDA = 1            # kills + deaths + assists at or under this: barely in the game
CHECK_SOULS = 0.45       # souls per minute under this share of the week's median for the same position
CHECK_STILL = 120.0      # s standing in one spot (alive, away from base); 90 flagged 8 normal players in week 1
CHECK_MIN, CHECK_MAX = 20.0, 50.0


def week_checks(games):
    by_pos = {}
    for g in games:
        for p in g["players"]:
            if p.get("souls") is not None and g["minutes"]:
                by_pos.setdefault(p["position"], []).append((p["souls"] + (p.get("purse") or 0)) / g["minutes"])
    med = {k: sorted(v)[len(v) // 2] for k, v in by_pos.items()}
    out = []
    for g in games:
        tag = f"#{g['game']} {g['blue']} vs {g['red']} ({g['minutes']} min)"
        if g.get("capped"):
            out.append(f"{tag}: hit the time cap")
        if not CHECK_MIN <= g["minutes"] <= CHECK_MAX:
            out.append(f"{tag}: unusual length")
        for p in g["players"]:
            who = f"{tag}: {p['handle']} ({p['hero']}, {p['position']})"
            if sum(map(int, p["kda"].split("/"))) <= CHECK_KDA:
                out.append(f"{who} went {p['kda']}")
            m = med.get(p["position"])
            had = (p.get("souls") or 0) + (p.get("purse") or 0)           # Beggar's Purse money counts (Dan, 1.1)
            if m and p.get("souls") is not None and g["minutes"] and had / g["minutes"] < CHECK_SOULS * m:
                out.append(f"{who} earned {round(had / g['minutes'])} souls a minute "
                           f"(week's {p['position']} median {round(m)})")
            if (p.get("still_s") or 0) >= CHECK_STILL:
                out.append(f"{who} stood in one spot for {p['still_s']} s")
    return out


def bvt_priority(summary, year):
    """The BvT-TV hero priority file for one week, from that week's report (bans and picks kept in draft order)."""
    games = []
    for g in summary["games"]:
        if g.get("event") != "BvT-TV":
            continue
        side = {g["blue"]: "B", g["red"]: "R"}
        games.append({"region": g["region"],
                      "bans": [[side[t], h] for t, h in g["bans"]],
                      "picks": [[side[t], h, pos] for t, h, pos, _ in g["picks"]],
                      **({"replayed": g["replayed"], "stage": g["stage"]} if g.get("replayed") else {})})
    return {"format": "bvt-priority", "version": 1, "year": year, "week": summary["week_no"], "games": games}


def write_bvt_priority(summary, year):
    out = os.path.join(ROOT, "out", "bvt", f"week_{year}_{summary['week_no']}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(bvt_priority(summary, year), open(out, "w"), indent=1, ensure_ascii=False)
    return out


def keep_before(tag, week_no):
    """A copy of the season from before this week (Dan, Dec 26), so a bad week can be played again: redo."""
    import glob
    import shutil
    folder = path(tag, "before")
    os.makedirs(folder, exist_ok=True)
    shutil.copy2(path(tag), os.path.join(folder, f"state_before_week_{week_no:02d}.pkl"))
    for f in sorted(glob.glob(os.path.join(folder, "state_before_week_*.pkl")))[:-6]:
        os.remove(f)                                         # the last six weeks are plenty


def redo(tag):
    """Take back the last week so `week` plays it again. The old week's files go to out/season/<tag>/undone_week_NN."""
    import gzip
    import pickle
    import shutil
    from o2.undo import undo_bvt_week
    y = Year.load(path(tag))
    wk = y.week_no
    if not wk:
        sys.exit("no week has been played")
    n = y.steps[-1]["games"]
    start = len(y.records) - n
    job_file = y.records[start].get("job_file")
    kept = path(tag, os.path.join("before", f"state_before_week_{wk:02d}.pkl"))
    new = None
    if os.path.exists(kept):
        new, back = kept, []
    else:
        if getattr(y, "draft_reset", None) != JUMPED:
            sys.exit(f"there is no copy from before week {wk}; nothing changed")
        if not job_file or not os.path.exists(path(tag, os.path.join("jobs", job_file))):
            sys.exit(f"week {wk}'s saved games ({job_file}) are missing; nothing changed")
        with gzip.open(path(tag, os.path.join("jobs", job_file)), "rb") as fh:
            jobs = pickle.load(fh)
        try:
            back = undo_bvt_week(y, jobs, prior_table(y))["back"]
        except ValueError as e:
            sys.exit(f"week {wk} can't be taken back: {e}; nothing changed")
        y.draft_reset = "before the kill fix"                # the week now starts by drifting to the corrected table
    away = path(tag, f"undone_week_{wk:02d}")
    i = 2
    while os.path.exists(away):
        away = path(tag, f"undone_week_{wk:02d}_{i}")
        i += 1
    os.makedirs(away)
    shutil.copy2(path(tag), os.path.join(away, "state.pkl"))
    for f in (path(tag, f"week_{wk:02d}.json"), path(tag, os.path.join("jobs", job_file or "")),
              os.path.join(ROOT, "out", "bvt", f"week_{y.year}_{wk}.json")):
        if os.path.isfile(f):
            shutil.move(f, os.path.join(away, os.path.basename(f) if "bvt" not in f else "bvt_" + os.path.basename(f)))
    if new:
        shutil.copy2(new, path(tag))
        y = Year.load(path(tag))
    else:
        y.save(path(tag))
    print(f"week {wk} taken back ({n} games); its files are in {away}")
    for who, team in back:
        print(f"    {who} is back on {team}")
    print(f"next: month {y.month}, week {y.step + 1}; weeks played {y.week_no}; games {len(y.records)}")


def game_label(i, g):
    c = g["ctx"]
    where = " ".join(str(c[k]) for k in ("event", "region", "stage") if c.get(k))
    return f"#{i}  month {c.get('month')}  {where}  {g['blue']} vs {g['red']}  -> {g['winner']}  {g['end']} min"


def replay_game(y, tag, i):
    import gzip
    import pickle
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import phase6a
    from o2_replay import Recorder
    from o2.drafter import cap_winner
    g = y.records[i]
    if "job_file" not in g:
        sys.exit(f"game #{i} has no saved job (played before replays were kept)")
    with gzip.open(path(tag, os.path.join("jobs", g["job_file"])), "rb") as fh:
        job = pickle.load(fh)[i]
    rec = Recorder()
    w, b, _ = phase6a.run_laning(job["seed"], 75, 75, minutes=job["minutes"], jungle=True, roster=job["roster"],
                                 players=job["players"], on_tick=rec.on_tick)
    side = w.winner if w.winner in ("A", "B") else cap_winner(w)[0]
    winner = job["players"][side]["team"]
    if winner != g["winner"] or round(w.t / 60, 1) != g["end"]:
        sys.exit(f"replay of #{i} did not match the season game ({winner}, {w.t / 60:.1f} min vs {g['winner']}, "
                 f"{g['end']} min); nothing saved")
    safe = lambda s: "".join(ch if ch.isalnum() else "_" for ch in s)
    out = path(tag, os.path.join("replays", f"game_{i:05d}_{safe(g['blue'])}_vs_{safe(g['red'])}.json"))
    nf, ne, mb = rec.write(w, job["seed"], out)
    print(f"wrote {out}: {w.t / 60:.1f} min, {winner} wins, {mb:.1f} MB")


def play_week(y, tag, check=None, mark=None):
    """Play the next week and write its files. check(y, start), if given, runs before anything is saved; mark(summary)
    can add notes to the week file."""
    t0 = time.time()
    print(f"month {y.month}, week {y.step + 1} ...", flush=True)
    keep_before(tag, y.week_no + 1)
    start, logged = len(y.records), len(y.league.log)
    out = y.run_step()
    if check:
        check(y, start)
    s = summary(out)
    s["games"] = week_report(y, start)
    s["checks"] = week_checks(s["games"])
    s["week_no"], s["year"] = y.week_no, y.year
    s["news"] = news(y.league.log[logged:])
    if mark:
        mark(s)
    json.dump(s, open(path(tag, f"week_{y.week_no:02d}.json"), "w"), indent=1, ensure_ascii=False)
    if out["kind"] == "bvt":
        print("  hero priority:", write_bvt_priority(s, y.year))
    stash_jobs(y, tag)
    y.save(path(tag))
    print(f"  done in {(time.time() - t0) / 60:.1f} min: {out['games']} games, {out['capped']} capped")
    print(f"  weekly check: {len(s['checks'])} flag(s)" + "".join(f"\n    {c}" for c in s["checks"]))
    if out["kind"] == "bvt":
        print("  BvT-TV champions:", {r: v["champion"] for r, v in s["bvt"].items()})
    else:
        for e in s["events"]:
            win = next((n for n, p in e["placements"].items() if p == "1st"), None)
            print(f"  {e['event']}: {win}")
    print_news(s["news"])


def saved_result(rec, job, week_game):
    """The engine result of a game already played (o2/gamestats.run_engine's form), from its saved record and week file."""
    import copy
    side = "A" if rec["winner"] == rec["blue"] else "B"
    back = {rec["blue"]: "A", rec["red"]: "B"}
    ev = [{k: (back.get(v, v) if k in ("team", "winner") else v) for k, v in e.items()} for e in week_game["events"]]
    return copy.deepcopy({"winner": None if rec.get("capped") else side, "end": rec["end"], "rows": rec["rows"],
                          "cap": (side, rec["capped"]) if rec.get("capped") else None,
                          "objectives": rec["objectives"], "events": ev})


def regame(tag, game, workers, load=None, engine=None):
    """Play one game of the last BvT-TV week again (Dan, Dec 29: year1h #898, decided by a bug), plus any later game of
    its bracket whose teams change. Every other game keeps its saved result. If any other game would come out different,
    nothing changes: the week goes back as it was."""
    import gzip
    import pickle
    import shutil
    from o2.drafter import make_game_fn
    from o2.gamestats import run_engine
    load = load or Year.load
    y = load(path(tag))
    wk, n = y.week_no, y.steps[-1]["games"] if y.steps else 0
    start = len(y.records) - n
    if not n or y.steps[-1]["kind"] != "bvt" or not start <= game < len(y.records):
        sys.exit(f"--game must be a game of the last week played, and that week must be BvT-TV ({start}-{len(y.records) - 1}); "
                 "nothing changed")
    if not os.path.exists(path(tag, os.path.join("before", f"state_before_week_{wk:02d}.pkl"))):
        sys.exit(f"there is no copy from before week {wk}; nothing changed")
    old = y.records[start:]
    week = json.load(open(path(tag, f"week_{wk:02d}.json")))
    files = [path(tag, f"week_{wk:02d}.json"), path(tag, os.path.join("jobs", old[0]["job_file"]))]
    with gzip.open(files[1], "rb") as fh:
        jobs = pickle.load(fh)
    by_id = {g["game"]: g for g in week["games"]}
    target = old[game - start]
    saved = {r["seed"]: (jobs[i], saved_result(r, jobs[i], by_id[i])) for i, r in enumerate(old, start)
             if i != game}
    patch = (week.get("patch") or {})
    y.close()
    was = set(os.listdir(path(tag, "")))
    redo(tag)
    away = path(tag, (set(os.listdir(path(tag, ""))) - was).pop())
    fresh, y = [], None

    def play(job):
        kept = saved.get(job["seed"])
        if kept and kept[0] == job:
            return kept[1]
        names = [job["players"][t]["team"] for t in "AB"]
        fresh.append((job["seed"], kept is not None))
        print(f"  playing {names[0]} vs {names[1]} ...", flush=True)
        return (engine or (lambda j: y._pool.submit(run_engine, j).result()))(job)

    def check(y, start):
        """Only the asked game, and later games of its own bracket, may have been played."""
        c, stages = target["ctx"], {"Quarterfinal": 1, "Semifinal": 2, "Final": 3}
        redone = {s for s, _ in fresh}
        for g in y.records[start:]:
            x = g["ctx"]
            if g["seed"] in redone and g["seed"] != target["seed"] and not (
                    x["region"] == c["region"] and stages[x["stage"]] > stages[c["stage"]]):
                raise RuntimeError(f"{g['blue']} vs {g['red']} ({x['region']} {x['stage']}) would change too")
        if target["seed"] not in redone or len(y.records) - start != n:
            raise RuntimeError("the week didn't line up with the saved one")

    def mark(s):
        """The BvT-TV pages show an asterisk and this note on a game played again (Dan, Dec 29)."""
        redone = {y.records[i]["seed"]: i for i in range(start, len(y.records))}
        redone = {redone[x] for x, _ in fresh}
        first = {(g["region"], g["stage"], g["match"]): g for g in week["games"]}
        for g in s["games"]:
            if g["game"] in redone:
                o = first[(g["region"], g["stage"], g["match"])]
                g["replayed"] = o.get("replayed") or {"why": "bug fix", "was": {k: o[k] for k in ("blue", "red", "winner", "kills", "minutes")}}

    try:
        y = load(path(tag), lambda data, reads, live, record: make_game_fn(data, reads, record=record, live=live, engine=play),
                 workers)
        if y.step == 0 and y.month in PATCH_MONTH:
            y.patches = {PATCH_MONTH[y.month]: (load_truth(), list(patch.get("changed") or []))}
        play_week(y, tag, check, mark)
    except BaseException as e:
        if y:
            y.close()
        shutil.copy2(os.path.join(away, "state.pkl"), path(tag))
        for f in files:
            shutil.copy2(os.path.join(away, os.path.basename(f)), f)
        b = f"week_{y.year if y else 1}_{wk}.json"
        if os.path.exists(os.path.join(away, "bvt_" + b)):
            shutil.copy2(os.path.join(away, "bvt_" + b), os.path.join(ROOT, "out", "bvt", b))
        sys.exit(f"stopped: {e}; week {wk} is back exactly as it was")
    print(f"\nplayed again: {len(fresh)} game(s); the other {n - len(fresh)} kept their results")
    for s, _ in fresh:
        i, g = next((i, g) for i, g in enumerate(y.records) if g["seed"] == s and i >= start)
        print("  " + game_label(i, g))
    print(f"the old week is kept in {away}")
    y.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("new", "week", "status", "december", "next-year", "games", "replay", "bvt-priority", "rescore", "news", "redo", "regame", "orgless"))
    ap.add_argument("--game", type=int)
    ap.add_argument("--team")
    ap.add_argument("--event")
    ap.add_argument("--month", type=int)
    ap.add_argument("--tag", default="year1")
    ap.add_argument("--weeks", type=int, default=1)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--reroll", default="", help="new: re-roll the BvT-TV fields and brackets with this word")
    ap.add_argument("--changed", default=None, help='Heroes changed by this patch, e.g. "Allegro,Seira", or none')
    a = ap.parse_args()
    st = path(a.tag)
    if a.cmd == "new":
        if os.path.exists(st):
            sys.exit(f"{st} already exists; use another --tag")
        y = Year(setup_year0(), load_truth())
        for b in y.bvt.values():
            b.salt = a.reroll                             # Dan, Dec 22: re-rolled BvT-TV draws for a restarted year
        y.save(st)
        y.close()
        print(f"new year saved: {st}")
        return
    if a.cmd == "redo":
        redo(a.tag)
        return
    if a.cmd == "regame":
        if a.game is None:
            sys.exit("say which game: --game N")
        regame(a.tag, a.game, a.workers)
        return
    y = Year.load(st, workers=a.workers if a.cmd in ("week", "december") else None)
    if a.cmd == "december":
        try:
            t0 = time.time()
            start = len(y.records)
            rv = y.run_december()
            rv["games"] = week_report(y, start)
            stash_jobs(y, a.tag)
            out = path(a.tag, f"year{y.year}_review.json")
            json.dump(rv, open(out, "w"), indent=1, ensure_ascii=False, default=str)
            y.save(st)
            aw = rv["awards"]
            print(f"December done in {(time.time() - t0) / 60:.1f} min; Year in Review: {out}")
            for k in ("MVP", "Rookie of the Year", "Most Improved", "Coach of the Year"):
                print(f"  {k}: {(aw.get(k) or {}).get('winner')}")
            if rv.get("arc"):
                print(f"  ARC: {rv['arc']['champion']} (MVP {(rv['arc'].get('mvp') or {}).get('winner')})")
            print("  pool size by region: start", rv["pool_start"], "after retirements", rv["pool_after_retirements"],
                  "after rookies", rv["pool_after_rookies"])
        finally:
            y.close()
        return
    if a.cmd == "next-year":
        import shutil
        shutil.copy(st, path(a.tag, f"state_year{y.year}.pkl"))
        ny = y.next_year()
        ny.save(st)
        print(f"year {ny.year} ready (year {y.year} kept as state_year{y.year}.pkl); January starts patch 1.0: "
              f"pass --changed on the first week")
        return
    if a.cmd == "orgless":
        print_orgless(y)
        y.close()
        return
    if a.cmd == "news":
        got = news([e for e in y.league.log if e["year"] == y.year])
        for m in sorted({e["month"] for e in got}):
            print(f"month {m}")
            print_news([e for e in got if e["month"] == m])
        json.dump(got, open(path(a.tag, "roster_news.json"), "w"), indent=1, ensure_ascii=False)
        print(f"wrote {path(a.tag, 'roster_news.json')}")
        y.close()
        return
    refresh_seed(y)
    if a.cmd == "week":
        refresh_draft_data(y)
        refresh_signatures(y)
        refresh_orgless_names(y)
        refresh_broken_up(y)
        refresh_walks(y)
        refresh_may(y)
    if a.cmd == "rescore":
        import glob
        for f in sorted(glob.glob(path(a.tag, "week_*.json"))):
            s = json.load(open(f))
            if s.get("kind") != "bvt" or not isinstance(s.get("games"), list):
                continue                                   # official games keep the score they were given that day
            rescore(y, s["games"])
            json.dump(s, open(f, "w"), indent=1, ensure_ascii=False)
            print(f"{f}: Standouts redone")
        y.close()
        return
    if a.cmd == "bvt-priority":
        import glob
        for f in sorted(glob.glob(path(a.tag, "week_*.json"))):
            s = json.load(open(f))
            if s.get("kind") != "bvt" or not isinstance(s.get("games"), list):
                continue
            s.setdefault("week_no", int(os.path.basename(f)[5:7]))
            print(write_bvt_priority(s, s.get("year", y.year)))
        y.close()
        return
    if a.cmd == "games":
        for i, g in enumerate(y.records):
            c = g["ctx"]
            if a.team and a.team.lower() not in (g["blue"].lower(), g["red"].lower()):
                continue
            if a.event and a.event.lower() not in str(c.get("event", "")).lower():
                continue
            if a.month and c.get("month") != a.month:
                continue
            print(game_label(i, g))
        y.close()
        return
    if a.cmd == "replay":
        try:
            if a.game is None or not 0 <= a.game < len(y.records):
                sys.exit(f"--game must be a game number from the games list (0-{len(y.records) - 1})")
            replay_game(y, a.tag, a.game)
        finally:
            y.close()
        return
    if a.cmd == "status":
        print(f"next: month {y.month}, week {y.step + 1}; weeks played {y.week_no}; games {len(y.records)}")
        for s in y.steps[-8:]:
            print("  ", s)
        y.close()
        return
    try:
        for _ in range(a.weeks):
            if y.step == 0 and y.month in PATCH_MONTH:
                if a.changed is None:
                    sys.exit(f"month {y.month} starts patch {PATCH_MONTH[y.month]}: pass --changed \"Hero,Hero\" "
                             f"(or --changed none) after updating data/strength.json")
                changed = [h.strip() for h in a.changed.split(",") if h.strip() and h.strip().lower() != "none"]
                y.patches = {PATCH_MONTH[y.month]: (load_truth(), changed)}
                a.changed = None                       # one patch per call
            play_week(y, a.tag)
    finally:
        y.close()


if __name__ == "__main__":
    main()
