"""True strength for the drafter's meta read (Dan, Dec 16; Design Decisions "Meta read"): each Hero's win rate in the
LAST test batch of the current patch, and nothing else.

THE RULE (Dan, Jan 1 2027): never combine results from before a change with results after it. Coaches learned Vyx from
the two batches before her nerf (58%) when the batch after it said 47.8. So:
  - only the last batch in data/strength_sources.json counts; older entries are history and are never added in
  - a Hero with few games in it is pulled toward 50% (o2/drafter.py PRIOR_GAMES), never toward an old rating
  - a Hero changed AFTER the last batch has no games on his final numbers: give him an "estimate" in that entry

data/strength_sources.json: {"patches": [{"patch": "1.3", "tag": "p13", "changed": [...], "record": {Hero: {"games",
"wins"}}, "estimate": {Hero: win %}}, ...]}. An entry without a "record" is read from out/batch/<tag>. "reset" names a
correction of the whole table: a running season takes it at once (tools/o2_season.py refresh_draft_data).

  python tools/o2_strength.py            # writes data/strength.json and prints the table

The last batch of a patch should run on the patch's final numbers and give every Hero 100+ games.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def batch_records(tag):
    folder = os.path.join(ROOT, "out", "batch", tag)
    rec = {}
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".json") or f in ("summary.json", "public_report.json"):
            continue
        if not os.path.getsize(os.path.join(folder, f)):
            continue                                         # an interrupted game
        g = json.load(open(os.path.join(folder, f)))
        if g.get("winner") not in ("A", "B") or g.get("public"):
            continue
        if "seed" not in g:
            continue                                         # a game from an older tool, left in the folder (Dec 27)
        for r in g.get("heroes") or []:
            s = rec.setdefault(r["name"], {"games": 0, "wins": 0})
            s["games"] += 1
            s["wins"] += int(r["team"] == g["winner"])
    return rec


def build(sources):
    last = sources["patches"][-1]                            # the last batch only, never added to older ones (Dan, Jan 1)
    rec = last["record"] if "record" in last else batch_records(last["tag"])
    if not rec:
        raise ValueError(f"the last entry ({last['patch']}) has no games: put a later change in its \"estimate\" instead")
    from o2.drafter import strength_from
    st = strength_from(rec)
    out = {h: {"games": r["games"], "wins": r["wins"], "since": last["patch"], "strength": round(st[h], 2),
               "raw": round(100.0 * r["wins"] / r["games"], 1)} for h, r in sorted(rec.items())}
    for h, x in last.get("estimate", {}).items():
        out[h].update(strength=x, estimate=True)
    return out


if __name__ == "__main__":
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))
    out = build(src)
    if src.get("reset"):
        out["_reset"] = src["reset"]
    json.dump(out, open(os.path.join(ROOT, "data", "strength.json"), "w"), indent=1)
    print(f"{'Hero':<12}{'games':>6}{'raw %':>7}{'strength':>9}  since")
    for h, r in sorted(((h, r) for h, r in out.items() if isinstance(r, dict)), key=lambda x: -x[1]["strength"]):
        print(f"{h:<12}{r['games']:>6}{(r['raw'] if r['raw'] is not None else 0):>7.1f}{r['strength']:>9.2f}  {r['since']}"
              + ("  ESTIMATE" if r.get("estimate") else "") + ("  few games" if r["games"] < 100 else ""))
