"""True strength for the drafter's meta read (Dan, Dec 16; Design Decisions "Meta read"): each Hero's win rate in
Dan's balance batches, carried across patches until the Hero changes.

data/strength_sources.json lists the patch batches in order, with the Heroes each patch changed (or released):
  {"patches": [{"patch": "Dec 16", "tag": "p16", "changed": ["Grimstag", ...]}, ...]}
A Hero's record = every batch from the last patch that changed it onward (all batches if it never changed). An entry can
hold its counts itself ("record": {Hero: {"games", "wins"}}) in place of a batch tag. Batches before every Hero's last
change are not read. "reset" names a correction of the whole table (an engine change, not a patch): a running season
takes it at once (tools/o2_season.py refresh_draft_data).

  python tools/o2_strength.py            # writes data/strength.json and prints the table

The batch for a patch should feature that patch's changed Heroes:
  python tools/o2_batch.py --seeds 253-502 --tag p17 --env O2_FEATURE=Hero1,Hero2,...
A launch batch for Heroes still locked in data/live_roster.json also unlocks them (test switch O2_UNLOCK):
  python tools/o2_batch.py --seeds <next unused range> --tag <tag> --env "O2_UNLOCK=Flynn,Crucible,Hildy" --env "O2_FEATURE=Flynn,Crucible,Hildy"
(250 games at 30 live Heroes; 200 for a 1-3 Hero patch; 300 for 10+ Heroes or a launch; about 8.3 a live Hero.)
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
    patches = sources["patches"]
    last = {h: i for i, p in enumerate(patches) for h in p.get("changed", [])}
    first = min(last.values(), default=0)
    if first:                                                # any Hero never changed needs every batch
        seen = {h for p in patches[:first] for h in p.get("record", {})}
        old = os.path.join(ROOT, "data", "strength.json")
        if os.path.exists(old):
            seen |= {h for h, v in json.load(open(old)).items() if isinstance(v, dict)}
        if seen - set(last):
            first = 0
    per = [{} if i < first else p["record"] if "record" in p else batch_records(p["tag"]) for i, p in enumerate(patches)]
    heroes = sorted({h for r in per for h in r})
    out = {}
    for h in heroes:
        start = max((i for i, p in enumerate(patches) if h in p.get("changed", [])), default=0)
        g = sum(per[i].get(h, {}).get("games", 0) for i in range(start, len(patches)))
        w = sum(per[i].get(h, {}).get("wins", 0) for i in range(start, len(patches)))
        out[h] = {"games": g, "wins": w, "since": patches[start]["patch"]}
        if h in patches[start].get("prior", {}):
            out[h]["prior"] = patches[start]["prior"][h]
    from o2.drafter import strength_from
    st = strength_from(out)
    for h in out:
        out[h]["strength"] = round(st[h], 2)
        out[h]["raw"] = round(100.0 * out[h]["wins"] / out[h]["games"], 1) if out[h]["games"] else None
    return out


if __name__ == "__main__":
    src = json.load(open(os.path.join(ROOT, "data", "strength_sources.json")))
    out = build(src)
    if src.get("reset"):
        out["_reset"] = src["reset"]
    json.dump(out, open(os.path.join(ROOT, "data", "strength.json"), "w"), indent=1)
    print(f"{'Hero':<12}{'games':>6}{'raw %':>7}{'strength':>9}  since")
    for h, r in sorted(((h, r) for h, r in out.items() if isinstance(r, dict)), key=lambda x: -x[1]["strength"]):
        print(f"{h:<12}{r['games']:>6}{(r['raw'] if r['raw'] is not None else 0):>7.1f}{r['strength']:>9.2f}  {r['since']}")
