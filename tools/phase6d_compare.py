"""Before (out/leads) vs after (out/leads2) the 6d-1 decision fixes: games ended, structures lost by the leader at
the end vs the trailer, fight win rate with a 10%+ lead, headcount with a lead, clear wins turned into structures."""
import json, glob, os, sys
from collections import Counter
def load(d):
    return [json.load(open(p)) for p in sorted(glob.glob(f"{d}/g_*.json")) if os.path.getsize(p)]
def summ(gs, name):
    print(f"\n== {name}: {len(gs)} games ==")
    ended = [g for g in gs if g["winner"]]
    print(f"games ended: {len(ended)}  " + ", ".join(f"seed {g['seed']} -> {g['winner']} at {g['end']} min" for g in ended))
    lw = lt = 0; wins = loss = n = 0; more = fewer = 0; cw = conv = 0
    for g in gs:
        L = "A" if g["final"]["A"]["souls"] >= g["final"]["B"]["souls"] else "B"
        if "downs" in g:
            c = Counter(d[1] for d in g["downs"])
            lw += c.get(L, 0); lt += c.get("B" if L == "A" else "A", 0)
        for f in g["fights"]:
            if f["t0"] < 240: continue
            a, b = f["in"]["A"]["souls"], f["in"]["B"]["souls"]
            if min(a, b) <= 0: continue
            l = "A" if a >= b else "B"; t = "B" if l == "A" else "A"
            d = f["deaths"]
            if abs(d["A"] - d["B"]) >= 2:
                cw += 1; los = "A" if d["A"] > d["B"] else "B"
                conv += f["lost_after"].get(los, 0) > 0
            if max(a, b) / min(a, b) - 1 < .10: continue
            n += 1; wins += d[l] < d[t]; loss += d[l] > d[t]
            more += f["n"].get(l, 0) > f["n"].get(t, 0); fewer += f["n"].get(l, 0) < f["n"].get(t, 0)
    if any("downs" in g for g in gs):
        print(f"structures lost (whole game): final leader {lw}, final trailer {lt}")
    print(f"fights with a 10%+ lead: {n}; leader won {wins/n*100:.0f}%, lost {loss/n*100:.0f}%; "
          f"leader brought more Heroes {more}, fewer {fewer}")
    print(f"clear wins (2+ more kills) {cw}; loser lost a structure within 60 s: {conv} ({conv/max(1,cw)*100:.0f}%)")
    for g in gs:
        print(f"   seed {g['seed']}: end {g['end']}, winner {g['winner']}, souls A {g['final']['A']['souls']} / "
              f"B {g['final']['B']['souls']}, press {len(g.get('press', []))}, downs {Counter(d[1] for d in g.get('downs', []))}")
for d in sys.argv[1:] or ("out/leads", "out/leads2", "out/leads3"):
    gs = load(d)
    summ([g for g in gs if g["ra"] == g["rb"]], f"{d} even")
    summ([g for g in gs if g["ra"] != g["rb"]], f"{d} skill gap")
