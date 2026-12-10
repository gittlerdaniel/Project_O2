"""Summarise out/leads/*.json: teamfight win rate by souls lead going in (lead = leader's souls / trailer's - 1),
counted from the leader's side. Won = leader lost fewer Heroes; even = same deaths. Also numbers-up fights."""
import json, glob, sys
from collections import defaultdict
import os
games = [json.load(open(p)) for p in sorted(glob.glob("out/leads/g_*.json")) if os.path.getsize(p)]
groups = {"even (75 v 75)": [g for g in games if g["ra"] == g["rb"]],
          "skill gap (85 v 65)": [g for g in games if g["ra"] != g["rb"]]}
BUCKETS = [(0, .05), (.05, .10), (.10, .20), (.20, .35), (.35, 9)]
for name, gs in list(groups.items()) + [("all", games)]:
    rows = defaultdict(lambda: [0, 0, 0, 0, 0])   # won, even, lost, leader deaths, trailer deaths
    nums = defaultdict(lambda: [0, 0, 0])
    nf = 0
    for g in gs:
        for f in g["fights"]:
            if f["t0"] < 240:
                continue
            a, b = f["in"]["A"]["souls"], f["in"]["B"]["souls"]
            if min(a, b) <= 0:
                continue
            L = "A" if a >= b else "B"; T = "B" if L == "A" else "A"
            lead = max(a, b) / min(a, b) - 1
            bk = next(x for x in BUCKETS if x[0] <= lead < x[1])
            dl, dt = f["deaths"][L], f["deaths"][T]
            r = rows[bk]; r[0 if dl < dt else 1 if dl == dt else 2] += 1; r[3] += dl; r[4] += dt
            nf += 1
            na, nb = f["n"].get(L, 0), f["n"].get(T, 0)          # Heroes involved
            k = "leader had more Heroes" if na > nb else "same count" if na == nb else "trailer had more Heroes"
            q = nums[k]; q[0 if dl < dt else 1 if dl == dt else 2] += 1
    print(f"\n== {name}: {len(gs)} games, {nf} teamfights after 4:00 ==")
    print(f"{'lead going in':<14}{'fights':>7}{'leader won':>12}{'even':>7}{'leader lost':>13}  deaths L/T")
    for bk in BUCKETS:
        w, e, l, dl, dt = rows[bk]; n = w + e + l
        if n:
            lab = f"{bk[0]*100:.0f}-{bk[1]*100:.0f}%" if bk[1] < 9 else f"{bk[0]*100:.0f}%+"
            print(f"{lab:<14}{n:>7}{w/n*100:>11.0f}%{e/n*100:>6.0f}%{l/n*100:>12.0f}%  {dl/n:.1f}/{dt/n:.1f}")
    for k, (w, e, l) in nums.items():
        n = w + e + l
        print(f"   {k:<26}{n:>4} fights: leader won {w/n*100:.0f}%, even {e/n*100:.0f}%, lost {l/n*100:.0f}%")
    for g in gs:
        fa = g["final"]
        print(f"   seed {g['seed']}: end {g['end']} min, winner {g['winner']}, souls A {fa['A']['souls']} / B {fa['B']['souls']}, fights {len(g['fights'])}", file=sys.stderr)
