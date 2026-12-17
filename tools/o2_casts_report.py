"""Summary of an o2_casts.py batch (Dan, Dec 16): o2_casts_report.py out/batch/<tag> [out/batch/<same-seed tag>]
For each watched Hero: casts per game, share of casts that hit an enemy Hero, where each ability's damage went
(enemy Heroes vs minions/monsters), crowd control on enemy Heroes, ultimate targets and outcomes, and what was ready
when they died. With a second folder (the same seeds from a normal batch) it also checks every game ended the same."""
import collections
import glob
import json
import os
import sys


def games(folder):
    out = {}
    for p in glob.glob(os.path.join(folder, "*.json")):
        if os.path.basename(p) == "summary.json" or not os.path.getsize(p):
            continue
        g = json.load(open(p))
        out[g["seed"]] = g
    return out


G = games(sys.argv[1])
if len(sys.argv) > 2:
    ref = games(sys.argv[2])
    same = [s for s in G if s in ref and (G[s]["winner"], G[s]["end"]) == (ref[s]["winner"], ref[s]["end"])]
    print(f"same result as {sys.argv[2]}: {len(same)} of {len([s for s in G if s in ref])} games")
rows = collections.defaultdict(list)
for g in G.values():
    for r in g.get("casts", []):
        rows[(r["name"], r["position"])].append((g, r))
for (name, posn), lst in sorted(rows.items()):
    n = len(lst)
    mins = sum(g["end"] for g, _ in lst)
    print(f"\n=== {name} ({posn}): {n} games, won {sum(r['win'] for _, r in lst)}")
    abil = sorted({a for _, r in lst for a in list(r["casts"]) + list(r["dmg"])})
    print(f"{'ability':22}{'casts/10min':>12}{'hit a Hero':>11}{'Hero dmg/game':>14}{'minion dmg/game':>16}"
          f"{'Hero hits':>10}{'minion hits':>12}")
    for a in abil:
        c = sum(r["casts"].get(a, 0) for _, r in lst)
        h = sum(r["casts_hit_hero"].get(a, 0) for _, r in lst)
        hd = sum(r["dmg"].get(a, {}).get("hero", [0, 0])[1] for _, r in lst)
        md = sum(r["dmg"].get(a, {}).get("minion_monster", [0, 0])[1] for _, r in lst)
        hn = sum(r["dmg"].get(a, {}).get("hero", [0, 0])[0] for _, r in lst)
        mn = sum(r["dmg"].get(a, {}).get("minion_monster", [0, 0])[0] for _, r in lst)
        print(f"{a:22}{10 * c / mins:12.2f}{(f'{100 * h / c:.0f}%' if c else '-'):>11}{hd / n:14.0f}{md / n:16.0f}"
              f"{hn / n:10.1f}{mn / n:12.1f}")
    cc = collections.defaultdict(lambda: [0, 0.0])
    for _, r in lst:
        for a, d in r["cc"].items():
            for k, v in d.items():
                cc[(a, k)][0] += v[0]
                cc[(a, k)][1] += v[1]
    if cc:
        print("crowd control on enemy Heroes, per game:",
              "; ".join(f"{a} {k}: {v[0] / n:.1f} times, {v[1] / n:.1f} s" for (a, k), v in sorted(cc.items())))
    ults = [u for _, r in lst for u in r["ults"]]
    if ults:
        tp = collections.Counter(u.get("target_pos") or "no target" for u in ults)
        print(f"ultimate casts: {len(ults)} ({len(ults) / n:.1f}/game); targets by position: {dict(tp.most_common())}; "
              f"target died within 6 s: {100 * sum(u['target_died'] for u in ults) / len(ults):.0f}%; "
              f"{name} died within 6 s: {100 * sum(u['caster_died'] for u in ults) / len(ults):.0f}%")
    ds = [d for _, r in lst for d in r["deaths"]]
    if ds:
        rc = collections.Counter(a for d in ds for a in d["ready"])
        print(f"deaths: {len(ds)} ({len(ds) / n:.1f}/game); ready at death: "
              + ", ".join(f"{a} {100 * c / len(ds):.0f}%" for a, c in rc.most_common()))
