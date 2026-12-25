"""Batch runner (Dec 14): play many full games at once, one process per game, and summarise them.

Each game is its own Python process, so games can't affect each other and a crash loses one game, not the batch.
Results go to out/batch/<tag>/<seed>[s].json (s = the side-swapped replay), plus summary.json.

Usage examples (Windows: `python`; Linux and Mac: `python3`)
  python tools/o2_batch.py --seeds 37-52 --tag base                 # 16 random-lineup games, 2 at a time
  python tools/o2_batch.py --seeds 37-52 --tag side --swap          # each lineup also played on the other side
  python tools/o2_batch.py --seeds 37,41,45 --jobs 1 --env O2_LINEUP=o2 --tag six
  python tools/o2_batch.py --seeds 11-18 --tool o2_measure.py --minutes 50 --tag measure
  python tools/o2_batch.py --seeds 37-48 --tag watch --replay        # also record every game for the viewer
  python tools/o2_batch.py --summary base side                      # re-print summaries of earlier batches

Options
  --seeds   list and ranges: 37-52 or 37,40,44-46, or @file holding them (e.g. @data/seeds_yago_rhomir.txt)
  --tag     batch name (folder under out/batch)
  --jobs    games at once (default 12, or fewer if the machine has fewer cores; Dan's PC measured best at 8-12,
            16 is fine for overnight runs)
  --tool    game script in tools/ (default o2_fights_out.py, which plays a 50-minute game)
  --minutes passed as the tool's 2nd argument (o2_measure.py needs it; o2_fights_out.py ignores it)
  --env     KEY=VALUE test switches for every game (repeatable), e.g. O2_SAME_SNAPSHOT=0
  --swap    also replay each seed with the two teams' rolled lineups swapped (O2_SWAP_LINEUPS=1)
  --replay  also record each game for the replay viewer: out/replays/<tag>/replay_<seed>[s].json (o2_fights_out.py)
  --timeout seconds before a single game is stopped (default 1800)
  --summary print the summaries of the named tags and exit

It prints a line as each game starts and ends, and a progress line about every 60 s (elapsed, done, estimate).
"""
import argparse
import collections
import json
import os
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out", "batch")
DEFAULT_JOBS = 12          # Dan, Dec 14: his PC (20 cores / 28 threads) gains little past 8-12 games at once


def parse_seeds(text):
    if text.startswith("@"):                     # Dec 16: a file of seeds (commas, ranges or one per line)
        text = open(text[1:]).read().replace("\n", ",")
    seeds = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-")
            seeds.extend(range(int(a), int(b) + 1))
        else:
            seeds.append(int(part))
    return seeds


def summarise(tag):
    """Wins by side (and by rolled lineup when swapped replays exist), game length, kills, fights, ultimates."""
    folder = os.path.join(OUT, tag)
    games = {}
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json") or name == "summary.json":
            continue
        try:
            g = json.load(open(os.path.join(folder, name)))
        except (ValueError, OSError):
            continue
        if isinstance(g, dict) and "winner" in g:
            games[name[:-5]] = g
    if not games:
        return {"tag": tag, "games": 0}
    side = collections.Counter(g["winner"] for g in games.values())
    roll = collections.Counter()
    for key, g in games.items():                       # rolled lineup "A" is the one seed-rolled for team A
        roll[g["winner"] if not key.endswith("s") else {"A": "B", "B": "A"}.get(g["winner"], g["winner"])] += 1
    ends = [g["end"] for g in games.values() if "end" in g]
    kills = [sum(h.get("k", 0) for h in g["heroes"]) if "heroes" in g else sum(g.get("kills_by_team", {}).values())
             for g in games.values()]
    fights = [len(g.get("fights", [])) for g in games.values()]
    ults = [len(g["ult_casts"]) for g in games.values() if "ult_casts" in g]
    out = {"tag": tag, "games": len(games), "wins_by_side": dict(side),
           "median_end_min": statistics.median(ends) if ends else None,
           "kills_per_game": round(statistics.mean(kills), 1) if kills else None,
           "fights_per_game": round(statistics.mean(fights), 1) if fights else None,
           "ultimates_per_game": round(statistics.mean(ults), 1) if ults else None}
    gk = [x for g in games.values() for x in g.get("ganks", []) if "result" in x]
    if gk:                                             # Dan, Dec 14: great = target died; success = 25%+ chunk,
        res = collections.Counter(x["result"].split(":")[0] for x in gk)     # recall, off its wave, escape burned
        out["ganks_per_game"] = round(len(gk) / len(games), 1)
        out["gank_results"] = {k: "%d%%" % round(100 * v / len(gk)) for k, v in res.most_common()}
        out["gank_jungler_died"] = "%d%%" % round(100 * sum(1 for x in gk if x.get("jungler_died")) / len(gk))
    # Dec 21 jungle cycle: jungler kill share, gank trips, ganks, idle seconds; carry souls at 14:00
    pos = collections.defaultdict(list)
    for g in games.values():
        for h in g.get("heroes", []):
            pos[h.get("position")].append(h)
    jg = pos.get("Jungle", [])
    if jg and "trips" in jg[0]:
        out["jungle"] = {"kp": round(statistics.mean(h["kp"] for h in jg), 3),
                         "trips_per_game": round(statistics.mean(h["trips"] for h in jg), 1),
                         "ganks_per_game": round(statistics.mean(h["ganks"] for h in jg), 1),
                         "idle_s": round(statistics.mean(h["jg_idle_s"] for h in jg)),
                         "trips_14_25": round(statistics.mean(h.get("trips_mid", 0) for h in jg), 1),
                         "roams_to_fights": round(statistics.mean(h.get("jg_roams", 0) for h in jg), 1),
                         "kp_by_position": {p: round(statistics.mean(h["kp"] for h in v), 3)
                                            for p, v in sorted(pos.items(), key=lambda x: str(x[0])) if p}}
        c14 = [h["souls_14"] for p in ("ADC", "SDC") for h in pos.get(p, []) if h.get("souls_14") is not None]
        if c14:
            q = statistics.quantiles(c14, n=10)
            out["jungle"]["carry_souls_14"] = {"median": round(statistics.median(c14)), "p10": round(q[0]),
                                               "p90": round(q[-1]), "max": round(max(c14))}
    if any(k.endswith("s") for k in games):
        out["wins_by_rolled_lineup"] = dict(roll)
    return out


def show(s):
    print("== %s: %d games" % (s["tag"], s["games"]))
    for k, v in s.items():
        if k not in ("tag", "games"):
            print("   %-22s %s" % (k, v))


def running_code(env):
    """Dan, Dec 25: a batch once ran without the fix it was testing. Says which commit and O2_ switches it really uses."""
    try:
        commit = subprocess.run(["git", "log", "-1", "--format=%h %s"], cwd=ROOT, capture_output=True, text=True,
                                encoding="utf-8").stdout.strip()[:90]
    except OSError:
        commit = "unknown"
    return {"commit": commit, "switches": {k: v for k, v in sorted(env.items()) if k.startswith("O2_")}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds")
    ap.add_argument("--tag")
    ap.add_argument("--jobs", type=int, default=min(DEFAULT_JOBS, os.cpu_count() or 1))
    ap.add_argument("--tool", default="o2_fights_out.py")
    ap.add_argument("--minutes", type=float, default=None)
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--swap", action="store_true")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--timeout", type=float, default=1800)
    ap.add_argument("--summary", nargs="*")
    a = ap.parse_args()
    if a.summary is not None:
        for tag in a.summary:
            show(summarise(tag))
        return
    if not a.seeds or not a.tag:
        ap.error("--seeds and --tag are needed (or --summary TAG ...)")
    folder = os.path.join(OUT, a.tag)
    os.makedirs(folder, exist_ok=True)
    env = dict(os.environ)
    for kv in a.env:
        k, _, v = kv.partition("=")
        env[k] = v
    code = running_code(env)
    print("code: %s\nswitches: %s" % (code["commit"], " ".join("%s=%s" % x for x in code["switches"].items()) or
                                      "none, all defaults"), flush=True)
    jobs = []
    for s in parse_seeds(a.seeds):
        jobs.append((str(s), s, {}))
        if a.swap:
            jobs.append((str(s) + "s", s, {"O2_SWAP_LINEUPS": "1"}))
    if a.replay:                                       # Dec 14: record every game for the viewer
        rdir = os.path.join(ROOT, "out", "replays", a.tag)
        os.makedirs(rdir, exist_ok=True)
        jobs = [(k, s, dict(e, O2_REPLAY=os.path.join(rdir, "replay_%s.json" % k))) for k, s, e in jobs]
    tool = os.path.join(ROOT, "tools", a.tool)
    print("batch %s: %d games, %d at a time, tool %s%s" % (a.tag, len(jobs), a.jobs, a.tool,
                                                           (", env " + " ".join(a.env)) if a.env else ""), flush=True)
    t0, running, done, failed, last = time.time(), [], [], [], time.time()
    queue = list(jobs)
    while queue or running:
        while queue and len(running) < a.jobs:
            key, seed, extra = queue.pop(0)
            args = [sys.executable, tool, str(seed)] + ([str(a.minutes)] if a.minutes is not None else [])
            out = open(os.path.join(folder, key + ".json"), "w")
            err = open(os.path.join(folder, key + ".err"), "w")
            p = subprocess.Popen(args, cwd=ROOT, env=dict(env, **extra), stdout=out, stderr=err)
            running.append((key, p, time.time(), out, err))
            print("  start %-5s (%s)" % (key, time.strftime("%H:%M:%S")), flush=True)
        time.sleep(1.0)
        for item in list(running):
            key, p, ts, out, err = item
            rc = p.poll()
            if rc is None and time.time() - ts > a.timeout:
                p.kill()
                rc = "timeout"
            if rc is None:
                continue
            out.close()
            err.close()
            running.remove(item)
            (done if rc == 0 else failed).append(key)
            print("  end   %-5s %s in %.0f s" % (key, "ok" if rc == 0 else "FAILED (%s, see %s.err)" % (rc, key),
                                                 time.time() - ts), flush=True)
        if time.time() - last >= 60 and (running or queue):
            last = time.time()
            n = len(done) + len(failed)
            per = (time.time() - t0) / n if n else None
            left = per * (len(queue) + len(running)) if per else None
            print("  progress: %d/%d done, %.1f min elapsed%s" % (
                n, len(jobs), (time.time() - t0) / 60,
                (", about %.0f min left" % (left / 60)) if left else ""), flush=True)
    s = summarise(a.tag)
    s.update({"seeds": a.seeds, "swap": a.swap, "env": a.env, "tool": a.tool, "failed": failed, "code": code,
              "minutes_taken": round((time.time() - t0) / 60, 1)})
    json.dump(s, open(os.path.join(folder, "summary.json"), "w"), indent=1)
    show(s)
    if failed:
        print("FAILED games:", ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
