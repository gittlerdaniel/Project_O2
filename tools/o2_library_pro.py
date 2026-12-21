"""Hero Library Pro Play pages from a season save (Dan, Dec 21: refreshed after each month's event).

    python tools/o2_library_pro.py --tag year1b

Writes out/season/<tag>/library_pro.json: for every Hero
  sig     signature pros now: player, position, region, team (orgless teams marked), Starter/Sub, overall
  pool    how many active pros have the Hero in their pool
  titles  events whose champion drafted the Hero in its final series (event, year, month, team, MVP if he played it)
  stats   official games (regional events, Masters, Worlds): games, wins, bans, total games, and the same per patch
  bvt     the same for BvT-TV
Claude merges it into the Hero Library's heroes.json and updates the Library.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from o2.year import Year, PATCH_MONTH  # noqa: E402


def patch_for(month):
    return PATCH_MONTH[max(m for m in PATCH_MONTH if m <= month)]


def pool_heroes(p):
    pool = p.get("pool") or {}
    return set(pool) if isinstance(pool, dict) else {h for h, _ in pool}


def blank():
    return {"games": 0, "picks": 0, "wins": 0, "bans": 0}


def build(y):
    lg = y.league
    where = {}
    for region, teams in lg.teams.items():
        for t in teams:
            for h in lg.roster(t):
                where[h] = (t["name"], "Sub" if h == t.get("sub") else "Starter")
    for region, teams in lg.orgless.items():
        for t in teams:
            for h in lg.roster(t):
                where.setdefault(h, (t["name"] + " (orgless)", "Starter"))
    active = {h: p for h, p in lg.players.items() if not p.get("retired")}

    heroes = {}

    def H(name):
        return heroes.setdefault(name, {"sig": [], "pool": 0, "titles": [],
                                        "stats": dict(blank(), by_patch={}), "bvt": dict(blank(), by_patch={})})

    for h, p in sorted(active.items(), key=lambda kv: -kv[1].get("overall", 0)):
        for hero in pool_heroes(p):
            H(hero)["pool"] += 1
        if p.get("signature"):
            team, slot = where.get(h, ("Free agent", ""))
            H(p["signature"])["sig"].append({"h": h, "pos": p["pos"], "reg": p["region"], "ovr": round(p["overall"], 1),
                                             "team": team, "slot": slot})

    totals = {"stats": dict(blank(), by_patch={}), "bvt": dict(blank(), by_patch={})}
    for g in y.records:
        c = g["ctx"]
        key = "bvt" if c.get("event") == "BvT-TV" else "stats"
        patch = patch_for(c.get("month", 1))
        T = totals[key]
        T["games"] += 1
        T["by_patch"][patch] = T["by_patch"].get(patch, 0) + 1
        side_team = {"B": g["blue"], "R": g["red"]}
        for side, hero in g["draft"]["bans"]:
            for d in (H(hero)[key], H(hero)[key]["by_patch"].setdefault(patch, blank())):
                d["bans"] += 1
        for side, hero, _pos in g["draft"]["picks"]:
            won = side_team[side] == g["winner"]
            for d in (H(hero)[key], H(hero)[key]["by_patch"].setdefault(patch, blank())):
                d["picks"] += 1
                d["wins"] += won
    for hero, e in heroes.items():
        for key in ("stats", "bvt"):
            e[key]["games"] = e[key]["picks"]
            e[key]["total"] = totals[key]["games"]
            for patch, d in e[key]["by_patch"].items():
                d["games"] = d["picks"]
                d["total"] = totals[key]["by_patch"].get(patch, 0)

    # titles: the champion's final series at each event
    for ev in getattr(lg, "history", []):
        champ = next((t for t, place in ev["placements"].items() if place == "1st"), None)
        if not champ or ev.get("year") != y.year:
            continue
        games = [g for g in y.records if g["ctx"].get("event") == ev["event"]
                 and (ev.get("region") is None or g["ctx"].get("region") == ev.get("region"))
                 and champ in (g["blue"], g["red"])]
        if not games:
            continue
        last = games[-1]
        opp = last["red"] if last["blue"] == champ else last["blue"]
        final = [g for g in games if opp in (g["blue"], g["red"])]
        picked = set()
        for g in final:
            side = "B" if g["blue"] == champ else "R"
            picked |= {hero for s, hero, _ in g["draft"]["picks"] if s == side}
        mvp = (ev.get("mvp") or {}).get("winner")
        for hero in picked:
            H(hero)["titles"].append({"event": ev["event"] + (f" ({ev['region']})" if ev.get("region") else ""),
                                      "year": f"Year {y.year}", "month": ev["month"], "team": champ,
                                      "mvp": mvp if mvp and any(r.get("handle") == mvp and r.get("name") == hero
                                                                for g in final for r in g.get("rows", [])) else None})
    return {"asof": {"year": y.year, "month": y.month, "week": y.week_no}, "heroes": heroes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    d = os.path.join(ROOT, "out", "season", a.tag)
    y = Year.load(os.path.join(d, "state.pkl"))
    try:
        out = build(y)
    finally:
        y.close()
    path = os.path.join(d, "library_pro.json")
    json.dump(out, open(path, "w"), indent=1, ensure_ascii=False)
    n = sum(1 for e in out["heroes"].values() if e["stats"]["games"])
    print(f"wrote {path}: {len(out['heroes'])} Heroes, {n} with official games, as of year {out['asof']['year']} "
          f"month {out['asof']['month']}")


if __name__ == "__main__":
    main()
