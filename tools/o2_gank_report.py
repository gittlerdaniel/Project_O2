"""Report for tools/o2_gank_trace.py output. Usage: o2_gank_report.py FOLDER"""
import collections
import glob
import json
import statistics as S
import sys

G = []
for f in sorted(glob.glob((sys.argv[1] if len(sys.argv) > 1 else "out/ganks") + "/*.json")):
    G += json.load(open(f))["ganks"]


def outcome(g):
    if g["target_died"] and (g["jungler_hit"] or g["laner_hit"]):
        return "kill"
    if g["jungler_died"]:
        return "jungler died"
    if g["recalled"]:
        return "forced recall"
    if g["hp_lost_by_target"] >= 0.25:
        return "chunked 25%+"
    if not g["jungler_hit"]:
        return "never hit it"
    return "hit, no result"


def show(title, key, groups):
    print("\n" + title)
    for lab, sub in groups:
        if not sub:
            continue
        oc = collections.Counter(outcome(g) for g in sub)
        good = sum(oc[k] for k in ("kill", "forced recall", "chunked 25%+"))
        print("  %-30s n=%3d  worked %3d%%  | %s" % (lab, len(sub), round(100 * good / len(sub)),
              ", ".join("%s %d%%" % (k, round(100 * v / len(sub))) for k, v in oc.most_common())))


print("ganks:", len(G))
oc = collections.Counter(outcome(g) for g in G)
print("outcomes:", {k: "%d (%d%%)" % (v, round(100 * v / len(G))) for k, v in oc.most_common()})
print("jungler never got within 6 m: %d%%" % round(100 * sum(1 for g in G if g["min_dist"] > 6) / len(G)))
gu = [g["gave_up_at"] for g in G if g["gave_up_at"] is not None]
print("jungler switched away before 15 s: %d%% (median after %.1f s)" % (round(100 * len(gu) / len(G)), S.median(gu) if gu else 0))
print("target reached its structure: %d%%" % round(100 * sum(1 for g in G if g["reached_structure"]) / len(G)))
show("by distance at start", "start_dist", [
    ("under 20 m", [g for g in G if g["start_dist"] < 20]), ("20-35 m", [g for g in G if 20 <= g["start_dist"] < 35]),
    ("35-50 m", [g for g in G if g["start_dist"] >= 35])])
show("by target health at start", "target_hp", [
    ("under 30%", [g for g in G if g["target_hp"] < .3]), ("30-50%", [g for g in G if .3 <= g["target_hp"] < .5]),
    ("50%+ (on our half)", [g for g in G if g["target_hp"] >= .5])])
show("by our laners within 15 m of the target", "laners", [
    ("0", [g for g in G if g["laners_within_15"] == 0]), ("1", [g for g in G if g["laners_within_15"] == 1]),
    ("2+", [g for g in G if g["laners_within_15"] >= 2])])
show("by target's distance to its own structure", "struct", [
    ("under 30 m", [g for g in G if (g["target_to_own_structure"] or 999) < 30]),
    ("30-60 m", [g for g in G if 30 <= (g["target_to_own_structure"] or 999) < 60]),
    ("60 m+", [g for g in G if (g["target_to_own_structure"] or 999) >= 60])])
show("target already slowed/held at start", "held", [
    ("held", [g for g in G if g["target_held"]]), ("not held", [g for g in G if not g["target_held"]])])
show("did a laner hit the target?", "laner_hit", [
    ("laner hit it", [g for g in G if g["laner_hit"]]), ("no laner hit", [g for g in G if not g["laner_hit"]])])
