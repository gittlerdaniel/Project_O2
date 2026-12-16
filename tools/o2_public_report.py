"""Public win rates (Dan, Dec 16; Systems Add-on item 1): per-Hero win rate, pick rate and KDA from a batch of public
games, kept apart from pro data.

  python tools/o2_batch.py --seeds 1001-1300 --tag pub16 --env O2_PUBLIC=1
  python tools/o2_public_report.py pub16

Pick rate = share of games the Hero was in (either team). KDA = (kills + assists) / deaths (deaths 0 counts as 1).
Writes out/batch/<tag>/public_report.json too. Games that aren't public (no "public": true) are skipped.
"""
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def report(tag):
    folder = os.path.join(ROOT, "out", "batch", tag)
    games, skipped = 0, 0
    h = collections.defaultdict(lambda: {"games": 0, "wins": 0, "k": 0, "d": 0, "a": 0})
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".json") or f in ("summary.json", "public_report.json"):
            continue
        g = json.load(open(os.path.join(folder, f)))
        if not g.get("public") or g.get("winner") not in ("A", "B"):
            skipped += 1
            continue
        games += 1
        for r in g["heroes"]:
            s = h[r["name"]]
            s["games"] += 1
            s["wins"] += int(r["team"] == g["winner"])
            s["k"] += r["k"]; s["d"] += r["d"]; s["a"] += r["a"]
    rows = []
    for name, s in h.items():
        rows.append({"hero": name, "games": s["games"], "win_rate": round(s["wins"] / s["games"], 3),
                     "pick_rate": round(s["games"] / games, 3) if games else 0.0,
                     "kda": round((s["k"] + s["a"]) / max(1, s["d"]), 2),
                     "k": round(s["k"] / s["games"], 2), "d": round(s["d"] / s["games"], 2),
                     "a": round(s["a"] / s["games"], 2)})
    rows.sort(key=lambda r: -r["win_rate"])
    out = {"tag": tag, "games": games, "skipped": skipped, "heroes": rows}
    json.dump(out, open(os.path.join(folder, "public_report.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    out = report(sys.argv[1])
    print(f"Public games: {out['games']} (skipped {out['skipped']} not public or unfinished)")
    print(f"{'Hero':<12}{'games':>6}{'win%':>7}{'pick%':>7}{'KDA':>6}{'K':>6}{'D':>6}{'A':>6}")
    for r in out["heroes"]:
        print(f"{r['hero']:<12}{r['games']:>6}{r['win_rate'] * 100:>7.1f}{r['pick_rate'] * 100:>7.1f}{r['kda']:>6.2f}"
              f"{r['k']:>6.2f}{r['d']:>6.2f}{r['a']:>6.2f}")
