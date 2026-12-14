"""Phase 6c-2: readable logs of a teamfight, an objective stand-off and a roam.

python3 tools/fightlog62.py [seed]   -> out/phase6c2_logs.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fightlab import fight            # noqa: E402
from fightlog import narrate, TEAM    # noqa: E402
from phase6a import run_laning        # noqa: E402

SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]
ROLES = "Warden Frontliner, Firefighter Bruiser, Captain Caster, Diplomat Marksman, Sunshine Support, Peace Assassin"


def mmss(t):
    return "%d:%04.1f" % divmod(t, 60)


def teamfight():
    r, w = fight(SIX, SIX, seed=3, opener="A", formation=True, secs=40)
    head = ("== Teamfight: 6v6 at level 9, teams lined up (back line 6 m behind), Team A opens (seed 3) ==\n"
            "Roles: %s\nResult after 40 s: Team A %d kills, Team B %d kills\n" % (ROLES, r["A"]["kills"], r["B"]["kills"]))
    return head + "\n".join(narrate(w, until=25.0))


def game_logs(seed):
    w, b, x = run_laning(seed, minutes=30, jungle=True, swap_b=True)   # same pairs in the same physical lanes
    out = []
    big = [e for e in w.log if e["e"] in ("standoff_start", "standoff_leave")
           and e["objective"] in ("manticore", "tarrasque")]
    so = (big or [e for e in w.log if e["e"] in ("standoff_start", "standoff_leave")] or [None])[0]
    if so:
        lines = narrate(w, start=so["t"] - 30.0, until=so["t"] + 25.0)
        lines = [ln for ln in lines if " uses " not in ln and
                 (" plan: " not in ln or so["objective"] in ln)]     # casts and other objectives' plans left out
        out.append("== Stand-off at the %s, full game seed %d, %s to %s ==\n" % (
            so["objective"], seed, mmss(so["t"] - 30.0), mmss(so["t"] + 25.0))
            + "(ability casts and other objectives' plans left out; times are seconds into the game)\n"
            + "\n".join(lines))
    ends = [e for e in w.log if e["e"] == "roam_end" and e["kills"] + e["assists"] > 0]
    if ends:
        e = ends[0]
        st = [s for s in w.log if s["e"] == "roam_start" and s["t"] <= e["t"] and s["name"] == e["name"]
              and s["team"] == e["team"]][-1]
        lines = narrate(w, start=st["t"], until=e["t"] + 1.0)
        out.append("== A roam that paid off: %s %s, full game seed %d, %s to %s ==\n" % (
            TEAM[e["team"]], e["name"], seed, mmss(st["t"]), mmss(e["t"]))
            + "\n".join(lines))
    return out


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    blocks = [teamfight()] + game_logs(seed)
    os.makedirs("out", exist_ok=True)
    txt = "Phase 6c-2 logs\n\n" + "\n\n".join(blocks) + "\n"
    open("out/phase6c2_logs.txt", "w").write(txt)
    print(txt[:6000])
