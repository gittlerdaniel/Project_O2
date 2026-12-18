"""Phase 6c-1: readable fight logs. Plays a few set-up fights and writes them out second by second.

python3 tools/fightlog.py   -> out/phase6c1_fights.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fightlab import fight      # noqa: E402

TEAM = {"A": "Team A", "B": "Team B", "N": "Monster"}
HERO_NAMES = {"Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"}
WHY = {"opener": "ordered to attack", "pick": "a pick", "skirmish": "a fight", "defend": "fighting back",
       "contest": "stopping the enemy taking an objective"}
MOMENT = {"peel": "peels for a teammate: goes after", "punish": "punishes the over-extended",
          "follow": "follows up on the locked-down",
          "spent": "punishes the escape-less"}


def narrate(w, until=12.0, start=0.0, names=None):
    """names: only events about these Heroes (None = all)."""
    out, last = [], {}
    for e in w.log:
        if e["t"] > until:
            break
        if e["t"] < start:
            continue
        if names is not None and e.get("name") not in names and e["e"] not in (
                "fight_call", "react", "team_call", "standoff_start", "standoff_leave", "manticore_down",
                "tarrasque_down", "basilisk_down", "tithe_taken"):
            continue
        t = "%5.1f s  " % e["t"]
        k = e["e"]
        if k == "cast":
            out.append(t + "%s %s uses %s" % (TEAM[e["team"]], e["name"], e["ability"]))
        elif k in ("stun", "root", "knockup") and e["name"] in HERO_NAMES:
            other = {"A": TEAM["B"], "B": TEAM["A"]}.get(e["team"], "")
            out.append(t + "%s %s is %s by %s %s (%.1f s)" % (
                TEAM[e["team"]], e["name"], {"stun": "stunned", "root": "rooted", "knockup": "knocked up"}[k],
                other, e["by"], e["time"]))
        elif k == "dodge":
            other = {"A": TEAM["B"], "B": TEAM["A"]}.get(e["team"], "")
            out.append(t + "%s %s dodges %s %s's %s" % (TEAM[e["team"]], e["name"], other, e["by"], e["ability"]))
        elif k == "react":
            out.append(t + "%s %s %s" % (TEAM[e["team"]], MOMENT.get(e["kind"], e["kind"]), e["target"]))
        elif k == "fight_call":
            grp = tuple(e.get("group") or ())
            key = (e["call"], e.get("target"))
            if last.get((e["team"], grp)) == key:
                continue
            last[(e["team"], grp)] = key
            who = "/".join(grp) if grp else TEAM[e["team"]]
            if e["call"] == "fight":
                out.append(t + "%s [%s] FIGHT (%s), strength %.2f of the enemy's near them, focus %s" % (
                    TEAM[e["team"]], who, WHY.get(e["kind"], e["kind"]), e["ratio"], e["target"]))
            else:
                out.append(t + "%s [%s] RETREAT, strength %.2f of the enemy's near them" % (
                    TEAM[e["team"]], who, e["ratio"]))
        elif k == "get_out":
            out.append(t + "%s %s is caught out and gets out (%s)" % (TEAM[e["team"]], e["name"], e["using"]))
        elif k == "escape":
            out.append(t + "%s %s escapes with %s" % (TEAM[e["team"]], e["name"], e["using"]))
        elif k == "chase_stop":
            out.append(t + "%s %s stops chasing %s (%s)" % (TEAM[e["team"]], e["name"], e["target"], e["why"]))
        elif k == "team_call" and e["call"] in ("go", "wait", "concede"):
            out.append(t + "%s plan: %s %s (strength there %.2f of the enemy's)" % (
                TEAM[e["team"]], {"go": "GO for", "wait": "WAIT near", "concede": "give up"}[e["call"]],
                e["objective"], e["ratio"]))
        elif k == "standoff_start":
            out.append(t + "%s has priority after a %.0f s stand-off (strength %.2f) and starts %s" % (
                TEAM[e["team"]], e["secs"], e["ratio"], e["objective"]))
        elif k == "standoff_leave":
            out.append(t + "%s leaves %s (%s; strength %.2f)" % (TEAM[e["team"]], e["objective"], e["why"],
                                                                 e["ratio"] or 0))
        elif k in ("manticore_down", "tarrasque_down", "basilisk_down"):
            out.append(t + "*** %s takes the %s" % (TEAM.get(e.get("team"), "?"), k.split("_")[0].title()))
        elif k == "roam_start":
            out.append(t + "%s %s leaves %s lane to roam toward %s (strength there with it %.2f)" % (
                TEAM[e["team"]], e["name"], e["lane"], e["to"], e["ratio"]))
        elif k == "roam_end":
            out.append(t + "%s %s's roam ends after %.0f s: %d kills, %d assists" % (
                TEAM[e["team"]], e["name"], e["secs"], e["kills"], e["assists"]))
        elif k == "hero_death":
            out.append(t + "*** %s %s dies" % (TEAM[e["team"]], e["name"]))
    return out


if __name__ == "__main__":
    three = ["Warden", "Sunshine", "Captain"]
    blocks = []
    for title, args, kw in [
        ("Mirrored 3v3, Team A attacks first (seed 6)", (three, three), {"seed": 6}),
        ("Mirrored 3v3, Team A attacks first, defenders win (seed 11)", (three, three), {"seed": 11}),
        ("2v1: Diplomat and Sunshine jump a lone Captain (seed 1)", (["Diplomat", "Sunshine"], ["Captain"]), {"seed": 1}),
        ("3v2: the two-Hero side attacks first (seed 0)", (["Warden", "Sunshine", "Diplomat"], ["Captain", "Firefighter"]),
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
