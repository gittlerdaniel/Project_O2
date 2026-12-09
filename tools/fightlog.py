"""Phase 6c-1: readable fight logs. Plays a few set-up fights and writes them out second by second.

python3 tools/fightlog.py   -> out/phase6c1_fights.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fightlab import fight      # noqa: E402

TEAM = {"A": "Team A", "B": "Team B"}
WHY = {"opener": "ordered to attack", "pick": "a pick", "skirmish": "a fight", "defend": "fighting back"}
MOMENT = {"peel": "peels for a teammate: goes after", "punish": "punishes the over-extended",
          "follow": "follows up on the locked-down"}


def narrate(w, until=12.0):
    out, last = [], {}
    for e in w.log:
        if e["t"] > until:
            break
        t = "%5.1f s  " % e["t"]
        k = e["e"]
        if k == "cast":
            out.append(t + "%s %s uses %s" % (TEAM[e["team"]], e["name"], e["ability"]))
        elif k in ("stun", "root", "knockup"):
            other = TEAM["B" if e["team"] == "A" else "A"]
            out.append(t + "%s %s is %s by %s %s (%.1f s)" % (
                TEAM[e["team"]], e["name"], {"stun": "stunned", "root": "rooted", "knockup": "knocked up"}[k],
                other, e["by"], e["time"]))
        elif k == "dodge":
            other = TEAM["B" if e["team"] == "A" else "A"]
            out.append(t + "%s %s dodges %s %s's %s" % (TEAM[e["team"]], e["name"], other, e["by"], e["ability"]))
        elif k == "react":
            out.append(t + "%s %s %s" % (TEAM[e["team"]], MOMENT.get(e["kind"], e["kind"]), e["target"]))
        elif k == "fight_call":
            key = (e["team"], e["call"], e.get("target"))
            if last.get(e["team"]) == key:
                continue
            last[e["team"]] = key
            if e["call"] == "fight":
                out.append(t + "%s calls FIGHT (%s), strength %.2f of the enemy's, focus %s" % (
                    TEAM[e["team"]], WHY.get(e["kind"], e["kind"]), e["ratio"], e["target"]))
            else:
                out.append(t + "%s calls RETREAT, strength %.2f of the enemy's" % (TEAM[e["team"]], e["ratio"]))
        elif k == "get_out":
            out.append(t + "%s %s is caught out and gets out (%s)" % (TEAM[e["team"]], e["name"], e["using"]))
        elif k == "escape":
            out.append(t + "%s %s escapes with %s" % (TEAM[e["team"]], e["name"], e["using"]))
        elif k == "chase_stop":
            out.append(t + "%s %s stops chasing %s (%s)" % (TEAM[e["team"]], e["name"], e["target"], e["why"]))
        elif k == "hero_death":
            out.append(t + "*** %s %s dies" % (TEAM[e["team"]], e["name"]))
    return out


if __name__ == "__main__":
    three = ["Manzo", "Cyrus", "Krixx"]
    blocks = []
    for title, args, kw in [
        ("Mirrored 3v3, Team A attacks first (seed 6)", (three, three), {"seed": 6}),
        ("Mirrored 3v3, Team A attacks first, defenders win (seed 11)", (three, three), {"seed": 11}),
        ("2v1: Zofia and Cyrus jump a lone Krixx (seed 1)", (["Zofia", "Cyrus"], ["Krixx"]), {"seed": 1}),
        ("3v2: the two-Hero side attacks first (seed 0)", (["Manzo", "Cyrus", "Zofia"], ["Krixx", "Okafor"]),
         {"seed": 0, "opener": "B"}),
    ]:
        r, w = fight(*args, **kw)
        blocks.append("== %s ==\nResult: Team A %d kills, Team B %d kills\n" % (title, r["A"]["kills"], r["B"]["kills"])
                      + "\n".join(narrate(w)))
    os.makedirs("out", exist_ok=True)
    txt = ("Phase 6c-1 fight logs: set-up fights, level 9, empty arena (no troopers or structures).\n\n"
           + "\n\n".join(blocks) + "\n")
    open("out/phase6c1_fights.txt", "w").write(txt)
    print(txt[:3500])
