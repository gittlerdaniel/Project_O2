"""Bug sweep report (Dan, Dec 31): what a batch run with O2_BUGWATCH=1 found. Real faults only, not balance: games that
crashed, never ended or ran very long; Heroes with impossible numbers, stuck or in a wall; moves nobody ever used or that
never did damage; Heroes who bought nothing or did nothing.  Usage: python tools/o2_bugcheck.py <tag>"""
import collections
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(folder):
    out, games, heroes = [], 0, collections.Counter()
    casts, dealt, unlocked, harmful = collections.Counter(), collections.Counter(), collections.Counter(), {}
    found = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        g = os.path.basename(f)[:-5]
        if not g.rstrip("s").isdigit():
            continue
        err = f[:-5] + ".err"
        if os.path.exists(err) and os.path.getsize(err):
            out.append("%s printed an error: %s" % (g, open(err, encoding="utf-8", errors="replace").read().strip().splitlines()[-1][:200]))
        if not os.path.getsize(f):
            out.append("%s crashed or was stopped" % g)
            continue
        d = json.load(open(f, encoding="utf-8"))
        games += 1
        if d.get("winner") not in ("A", "B"):
            out.append("%s never ended (no winner)" % g)
        elif d["end"] > 45 or d["end"] < 12:
            out.append("%s ended at %.0f minutes" % (g, d["end"]))
        bought = collections.Counter(x[1] for x in d["buys"] if x[0] > 0)
        for h in d["heroes"]:
            heroes[h["name"]] += 1
            if not bought[h["name"]]:
                found["%s bought nothing all game" % h["name"]].append(g)
            if h["hero_dmg"] <= 0:
                found["%s did no damage to Heroes" % h["name"]].append(g)
        bw = d.get("bugwatch")
        if not bw:
            out.append("%s has no bug watch (O2_BUGWATCH=1 missing)" % g)
            continue
        for b in bw["bugs"]:
            found["%s: %s" % (b["hero"], b["what"])].append("%s at %d:%02d %s" % (g, b["t"] // 60, b["t"] % 60, b["detail"]))
        for k, n in bw["casts"].items():
            casts[tuple(k.split("|")[1:])] += n
        for k, n in bw["dealt"].items():
            dealt[tuple(k.split("|")[1:])] += n
        for n, kit in bw["kits"].items():
            for ab, dmg, on in kit:
                unlocked[n, ab] += on
                harmful[n, ab] = dmg
    for k, v in sorted(found.items(), key=lambda x: -len(x[1])):
        out.append("%s, %d game%s: %s" % (k, len(v), "" if len(v) == 1 else "s", "; ".join(v[:4])))
    for k, n in sorted(unlocked.items()):
        if n >= 3 and not casts[k]:
            out.append("%s never used %s (learned in %d games)" % (k[0], k[1], n))
        elif n >= 3 and harmful[k] and not dealt[k]:
            out.append("%s's %s never damaged a Hero (%d uses)" % (k[0], k[1], casts[k]))
    return games, heroes, casts, out


if __name__ == "__main__":
    tag = sys.argv[1]
    games, heroes, casts, out = check(os.path.join(ROOT, "out", "batch", tag))
    few = heroes.most_common()[-1] if heroes else None
    print("== bug check %s: %d games, %d Heroes (fewest: %s)" % (tag, games, len(heroes), "%s, %d" % few if few else "-"))
    print("\n".join("  - " + x for x in out) if out else "  nothing found")
