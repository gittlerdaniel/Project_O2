"""Builds data/score_seed.json, the games a player's first scores of Year 1 are compared against (o2/scores.py), from a
batch folder. Rebuild it whenever the engine changes how games look (kills, length): Dan, Dec 23 - the seed still came
from the ~58-kill p113 batch, so new carries read as low damage and nobody ever died much.

  python tools/o2_score_seed.py out/batch/<tag>
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build(games, note):
    out = {"_note": note, "games": len(games)}
    for g in games:
        m = max(float(g["end"]), 1.0)
        souls = {s: sum(h["souls"] for h in g["heroes"] if h["team"] == s) for s in "AB"}
        for h in g["heroes"]:
            row = {"dmg_heroes": h["hero_dmg"] / m, "absorbed": (h["dmg_taken"] + h["dmg_mitigated"]) / m,
                   "heal_barrier": (h["heal_ally"] + h["shield_ally"]) / m, "structure": h["dmg_structure"] / m,
                   "kp": h["kp"], "deaths": h["d"], "souls": h["souls"] / souls[h["team"]] if souls[h["team"]] else 0.0,
                   "engage": h["engage_team_kills"]}
            pool = out.setdefault(h["position"], {k: [] for k in row})
            for k, v in row.items():
                if v is not None:
                    pool[k].append(round(v, 4))
    for v in out.values():
        if isinstance(v, dict):
            for x in v.values():
                x.sort()
    return out


if __name__ == "__main__":
    d = sys.argv[1]
    fs = [f for f in sorted(glob.glob(os.path.join(d, "*.json"))) if "summary" not in os.path.basename(f)]
    gs = [json.load(open(f, encoding="utf-8")) for f in fs]
    note = (f"Game-score percentile seed for Year 1: every Hero row of batch {os.path.basename(os.path.normpath(d))} "
            f"({len(gs)} games), per position. Per-minute stats; souls = share of team souls; engage = enemy Heroes killed "
            "within 6 s of an engage ultimate (Heroes with one only). Barriers are barriers given. No objective-presence "
            "seed: that stat starts from Year 1's own games.")
    json.dump(build(gs, note), open(os.path.join(ROOT, "data", "score_seed.json"), "w", encoding="utf-8"),
              separators=(",", ":"))
    print(f"score seed rebuilt from {len(gs)} games")
