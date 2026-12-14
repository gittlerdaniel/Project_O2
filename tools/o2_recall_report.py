import json, glob, statistics as S, collections, sys
"""Report for tools/o2_recall_trace.py output. Usage: o2_recall_report.py FOLDER (default out/recall)."""

R, E, Bu, ends = [], [], [], []
for f in sorted(glob.glob((sys.argv[1] if len(sys.argv) > 1 else "out/recall") + "/*.json")):
    g = json.load(open(f))
    ends.append(g["end"] / 60)
    for r in g["recalls"]:
        r["seed"] = g["seed"]
    R += g["recalls"]; E += g["episodes"]; Bu += g["bursts"]
n = len(ends)
print("games", n, "minutes played", round(sum(ends)))


def pct(a, b):
    return "%d%%" % round(100 * a / b) if b else "-"


done = [r for r in R if r["done"] and r["done"] > 0]
print("\n== RECALLS: %d started (%.1f a game, %.1f per Hero), %d finished, %d cancelled" % (
    len(R), len(R) / n, len(R) / n / 12, len(done), sum(1 for r in R if r["done"] == -1)))
why = collections.Counter(r["why"] for r in R)
print("reason:", {k: "%d (%s)" % (v, pct(v, len(R))) for k, v in why.items()})
low = [r for r in R if r["why"] == "low health or other"]
bands = collections.Counter("<10%" if r["hp"] < .1 else "10-20%" if r["hp"] < .2 else "20-30%" if r["hp"] < .3 else
                            "30-40%" if r["hp"] < .4 else "40%+" for r in low)
print("low-health recalls by health:", dict(sorted(bands.items())))
post = [r for r in low if r["since_fight"] is not None and r["since_fight"] <= 10]
print("low-health recalls within 10 s of a fight call: %d (%s)" % (len(post), pct(len(post), len(low))))
safe = [r for r in low if (r["nearest_seen_foe"] is None or r["nearest_seen_foe"] > 30)]
print("low-health recalls with no enemy Hero seen within 30 m: %d (%s)" % (len(safe), pct(len(safe), len(low))))
for lane in ("left", "mid", "right", "jungle"):
    lr = [r for r in low if r["lane"] == lane]
    if lr:
        print("  %-6s low recalls %3d, median health %.0f%%" % (lane, len(lr), 100 * S.median(r["hp"] for r in lr)))
back = [r["back"] for r in done if r["back"] is not None]
if back:
    print("time from recall start to dealing damage again: median %.0f s, middle half %.0f-%.0f s" % (
        S.median(back), S.quantiles(back, n=4)[0], S.quantiles(back, n=4)[2]))

print("\n== UNDER 40%% OUTSIDE BASE: %d times" % len(E))
for lo, hi, lab in ((0, .2, "under 20%"), (.2, .3, "20-30%"), (.3, .4, "30-40%")):
    for near, nlab in ((True, "enemy Hero seen within 25 m"), (False, "no enemy Hero within 25 m")):
        sub = [e for e in E if lo <= e["hp"] < hi and ((e["nearest_seen_foe"] is not None and e["nearest_seen_foe"] <= 25) == near)]
        if sub:
            oc = collections.Counter(e["outcome"] for e in sub)
            print("  dropped to %-9s %-28s n=%3d  %s" % (lab, nlab, len(sub),
                  ", ".join("%s %s" % (k, pct(v, len(sub))) for k, v in oc.most_common())))
died = [e for e in E if e["outcome"] == "died"]
if died:
    print("  of those that died: median %.0f s after dropping under 40%%" % S.median(e["after"] for e in died))

print("\n== BURST: damage taken in the first 2 s of a fight call (share of max health), %d samples" % len(Bu))
for lane in ("left", "mid", "right", "jungle", None):
    sub = [b["taken_pct"] for b in Bu if lane is None or b["lane"] == lane]
    if sub:
        q = S.quantiles(sub, n=10)
        print("  %-6s median %.0f%%, 75th pct %.0f%%, 90th pct %.0f%%, max %.0f%%" % (
            lane or "all", 100 * S.median(sub), 100 * S.quantiles(sub, n=4)[2], 100 * q[8], 100 * max(sub)))
for thr in (0.20, 0.25, 0.30):
    print("  share of fight starts where a Hero lost %d%%+ of max health in 2 s: %s" % (
        100 * thr, pct(sum(1 for b in Bu if b["taken_pct"] >= thr), len(Bu))))
