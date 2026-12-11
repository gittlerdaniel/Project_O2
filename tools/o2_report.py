"""Summarise tools/o2_measure.py outputs: o2_report.py dir [dir...]"""
import sys, json, glob, os, statistics as S
for d in sys.argv[1:]:
    gs = [json.load(open(p)) for p in sorted(glob.glob(d + "/g_*.json")) if os.path.getsize(p)]
    if not gs:
        continue
    fl = [f["len"] for g in gs for f in g["fights"] if f["t0"] >= 600]
    kills = [g["kills"] for g in gs]
    per30 = [g["kills"] * 30 / g["end"] for g in gs]
    jg = {m: round(S.mean([v for g in gs for mm, v in g["jg"] if mm == m]), 1) for m in (10, 20, 30)
          if any(mm == m for g in gs for mm, _ in g["jg"])}
    print(f"{d}: {len(gs)} games | ended {sum(1 for g in gs if g['winner'])} | kills {kills} (per 30 min {round(S.mean(per30))}) | "
          f"teamfights after 10:00 {len(fl)}, median {S.median(fl) if fl else '-'} s | structures/game "
          f"{sorted(len(g['downs']) for g in gs)} | jungler - laners {jg}")
    if all("souls" in g for g in gs):
        names = sorted({k[1:] for g in gs for k in g["souls"]})
        print("   souls at end (avg):", {n: round(S.mean([g["souls"][t + n] for g in gs for t in "AB"])) for n in names},
              "| items:", {n: round(S.mean([g["items"][t + n] for g in gs for t in "AB"]), 1) for n in names})
    if all(g.get("at30") for g in gs):
        print("   souls at 30:00 (avg):", {n: round(S.mean([g["at30"][t + n] for g in gs for t in "AB"])) for n in names})
    if all("at15" in g and g["at15"] for g in gs):
        print("   at 15:00 (avg) last hits:", {n: round(S.mean([g["at15"][t + n]["lh"] for g in gs for t in "AB"])) for n in names},
              "| deaths:", {n: round(S.mean([g["at15"][t + n]["deaths"] for g in gs for t in "AB"]), 1) for n in names},
              "| souls:", {n: round(S.mean([g["at15"][t + n]["souls"] for g in gs for t in "AB"])) for n in names},
              "| tempo recalls/game:", round(S.mean([g["tempo"] for g in gs]), 1))
