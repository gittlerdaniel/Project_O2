"""Play saved season games again with today's code and compare them with what happened (Dan, Dec 29: do the Manticore
fixes change normal games?). Nothing in the season is changed.

  python tools/o2_compare.py --tag year1h --week 24 --games 60 --workers 20

Takes every n-th game of the week, so the sample isn't picked by hand. Writes out/compare/<tag>_w<week>.json.
"""
import argparse
import gzip
import json
import os
import pickle
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]


def sample(ids, n):
    ids = sorted(ids)
    return ids if n >= len(ids) else [ids[int(i * len(ids) / n)] for i in range(n)]


def play(job):
    from o2.gamestats import run_engine
    return run_engine(job)


def line(winner, minutes, kills, objectives):
    """One game in plain numbers; team names throughout."""
    m = sorted(((o["t"], o["team"]) for o in objectives if o["kind"] == "manticore"))
    return {"winner": winner, "minutes": minutes, "kills": kills, "manticores": m,
            "tarrasque": any(o["kind"] == "tarrasque" for o in objectives)}


def summary(gs):
    first = [g["manticores"][0] for g in gs if g["manticores"]]
    return {"games": len(gs), "minutes": round(st.mean(g["minutes"] for g in gs), 1),
            "under 27 min": sum(g["minutes"] < 27 for g in gs), "34 min or more": sum(g["minutes"] >= 34 for g in gs),
            "first Manticore, min": round(st.mean(t for t, _ in first) / 60, 2) if first else None,
            "first Manticore after 18:00": sum(t > 1080 for t, _ in first),
            "Manticores a game": round(st.mean(len(g["manticores"]) for g in gs), 2),
            "first Manticore's team won": sum(bool(g["manticores"]) and g["manticores"][0][1] == g["winner"] for g in gs),
            "blowouts": sum(max(g["kills"].values()) >= 2.5 * max(1, min(g["kills"].values())) for g in gs),
            "Tarrasque games": sum(g["tarrasque"] for g in gs)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--games", type=int, default=60)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    base = os.path.join(ROOT, "out", "season", a.tag)
    week = {g["game"]: g for g in json.load(open(os.path.join(base, f"week_{a.week:02d}.json")))["games"]}
    path = os.path.join(base, "jobs", f"jobs_{min(week):05d}_{max(week):05d}.pkl.gz")
    with gzip.open(path, "rb") as fh:
        jobs = pickle.load(fh)
    ids, new, used = sample(week, a.games), {}, {}
    print(f"playing {len(ids)} of week {a.week}'s {len(week)} games again; the season isn't touched", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        fs = {ex.submit(play, jobs[i]): i for i in ids}
        for k, f in enumerate(as_completed(fs), 1):
            i, r = fs[f], f.result()
            name = {s: jobs[i]["players"][s]["team"] for s in "AB"}
            win = r["winner"] or (r["cap"] or (None,))[0]
            new[i] = line(name.get(win), r["end"], {name[s]: sum(x["k"] for x in r["rows"] if x["team"] == s) for s in "AB"},
                          [dict(o, team=name.get(o["team"])) for o in r["objectives"]])
            for e in r["events"]:
                if e["e"] in ("stand_in", "commit", "start_without"):
                    used[e["e"]] = used.get(e["e"], 0) + 1
            print(f"  {k}/{len(ids)}", end="\r", flush=True)
    was = {i: line(week[i]["winner"], week[i]["minutes"], week[i]["kills"], week[i]["objectives"]) for i in ids}
    A, B = summary(list(was.values())), summary(list(new.values()))
    print(f"\n{'':32}{'was':>8}{'now':>8}")
    for key in A:
        print(f"{key:32}{A[key]!s:>8}{B[key]!s:>8}")
    print(f"{'rule used (times)':32}{used}")
    out = os.path.join(ROOT, "out", "compare")
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, f"{a.tag}_w{a.week:02d}.json")
    json.dump({"was": was, "now": new, "summary": {"was": A, "now": B}, "used": used}, open(f, "w"))
    print(f"saved {f}")


if __name__ == "__main__":
    main()
