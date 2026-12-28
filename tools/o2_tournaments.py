"""Tournament Results page data (Dan, Dec 25): one season week file -> results.json, a list of events, oldest first.

    python tools/o2_tournaments.py results.json week_01.json week_02.json ... [--pro library_pro.json]

Event weeks add one full record per event (placements, points, prizes, series, games with picks and bans). BvT-TV weeks
add one short record per region. An event already in results.json is replaced, so a week can be run again. --pro reads
the event MVPs from tools/o2_library_pro.py's file. One record per line.
"""
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from o2.season import BVT_PRIZE, EVENT_WEIGHT, INTERNATIONALS, POINTS, PRIZES, REGIONAL  # noqa: E402

STAGES = ["Group opener", "Group winners' match", "Group elimination match", "Group decider", "Play-in", "Quarterfinal", "Semifinal", "Final", "Upper round 1", "Upper semifinal", "Lower round 1",
          "Lower round 2", "Upper final", "Lower round 3", "Lower final", "Grand final"]
PLACES = ["1st", "2nd", "3rd", "4th", "3rd-4th", "5th-6th", "5th-8th", "7th-8th", "9th-12th", "play-in loss"]


def org_teams():
    """Every team with an org (data/year0_rosters.json); any other team in a week file is orgless."""
    d = json.load(open(os.path.join(ROOT, "data", "year0_rosters.json")))
    return {t for r, teams in d.items() if not r.startswith("_") for t in teams}


def game(g, a, b):
    who = {p["handle"]: p for p in g["players"]}
    obj = Counter((o["kind"], o["team"]) for o in g["objectives"])
    picks = {a: [], b: []}
    for team, hero, pos, handle in g["picks"]:
        picks[team].append([hero, handle, pos, who[handle]["kda"]])
    so = g["standout"]
    return {"no": g.get("game_no") or 1, "w": int(g["winner"] == b), "min": g["minutes"],
            "k": [g["kills"][a], g["kills"][b]], "man": [obj[("manticore", a)], obj[("manticore", b)]],
            "tar": next((i for i, t in enumerate((a, b)) if obj[("tarrasque", t)]), None),
            "blue": int(g["blue"] == b), "so": [so["handle"], so["hero"], so["kda"]],
            "picks": [picks[a], picks[b]],
            "bans": [[h for t, h in g["bans"] if t == s] for s in (a, b)]}


def series_of(games):
    out = {}
    for g in sorted(games, key=lambda g: g["game"]):
        key = (g["stage"], frozenset((g["blue"], g["red"])))
        out.setdefault(key, []).append(g)
    rows = []
    for (stage, _), gs in out.items():
        gs.sort(key=lambda g: g.get("game_no") or 1)
        won = Counter(g["winner"] for g in gs)
        a = won.most_common(1)[0][0]                     # winner first
        b = gs[0]["red"] if gs[0]["blue"] == a else gs[0]["blue"]
        rows.append({"stage": stage, "a": a, "b": b, "score": [won[a], won[b]], "games": [game(g, a, b) for g in gs]})
    rows.sort(key=lambda s: STAGES.index(s["stage"]))
    return rows


def event_records(d, mvps):
    y, m = d["year"], d["month"]
    recs = []
    for e in d["events"]:
        name, region = e["event"], e.get("region")
        games = [g for g in d["games"] if g["event"] == name and (region is None or g["region"] == region)]
        if region:
            _, host, kind = REGIONAL[m][region]
        else:
            host, kind = INTERNATIONALS[m][1], "Worlds" if name == "Worlds" else "Masters"
        weight = EVENT_WEIGHT.get(kind)
        rows = []
        for team, place in sorted(e["placements"].items(), key=lambda x: PLACES.index(x[1])):
            free = team not in ORGS
            rows.append([team, place, None if free or not weight else round(POINTS[place] * weight, 1),
                         PRIZES[kind].get(place, 0)])
        mvp = mvps.get((name, region))
        card = None
        if mvp:
            ps = [(p, g) for g in games for p in g["players"] if p["handle"] == mvp]
            top = Counter(p["hero"] for p, _ in ps).most_common(1)[0]
            k, dd, a = (sum(int(p["kda"].split("/")[i]) for p, _ in ps) for i in range(3))
            card = {"h": mvp, "pos": ps[0][0]["position"], "hero": top[0], "on": top[1], "g": len(ps),
                    "w": sum(p["team"] == g["winner"] for p, g in ps), "kda": [k, dd, a]}
        recs.append({"id": f"y{y}-m{m}-{(region or name).lower().replace(' ', '-')}", "type": kind, "year": y, "month": m,
                     "event": name, "region": region, "host": host, "champion": rows[0][0], "mvp": card, "rows": rows,
                     "orgless": sorted({t for g in games for t in (g["blue"], g["red"])} - ORGS),
                     "series": series_of(games)})
    return recs


def bvt_records(d):
    recs = []
    for region, v in d["bvt"].items():
        s = series_of([g for g in d["games"] if g["region"] == region])
        f = next(x for x in s if x["stage"] == "Final")
        g = f["games"][0]
        assert f["a"] == v["champion"]
        recs.append({"id": f"y{d['year']}-w{d['week_no']}-{region.lower()}", "type": "BvT-TV", "year": d["year"],
                     "month": d["month"], "week": d["week_no"], "region": region, "champion": f["a"], "runner": f["b"],
                     "k": g["k"], "min": g["min"], "so": g["so"], "prize": BVT_PRIZE,
                     "orgless": sorted({f["a"], f["b"]} - ORGS)})
    return recs


def main(argv):
    pro = None
    if "--pro" in argv:
        i = argv.index("--pro")
        pro = json.load(open(argv[i + 1]))
        argv = argv[:i] + argv[i + 2:]
    out, weeks = argv[0], argv[1:]
    mvps = {}
    for h in (pro or {"heroes": {}})["heroes"].values():
        for t in h["titles"]:
            if t["mvp"]:
                name, _, region = t["event"].partition(" (")
                mvps[(name, region.rstrip(")") or None)] = t["mvp"]
    recs = {r["id"]: r for r in json.load(open(out))} if os.path.exists(out) else {}
    for f in weeks:
        d = json.load(open(f))
        for r in (bvt_records(d) if d.get("kind") != "event" else event_records(d, mvps)):
            recs[r["id"]] = r
    rows = sorted(recs.values(), key=lambda r: (r["year"], r["month"], r["type"] != "BvT-TV", r.get("week", 9)))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n")
    print(f"{len(rows)} records in {out}")


ORGS = org_teams()
if __name__ == "__main__":
    main(sys.argv[1:])
