"""Damage lab (Dan, Dec 15): each built Hero, in each Roster position, hits a stunned dummy for SECS seconds at a
few levels, with its position's build bought in order from the souls that level takes to reach. The attacker basic-attacks and
casts each non-ultimate ability as soon as it is ready and in reach, so this is the kit's ceiling, not what games show.

  python tools/o2_dps_lab.py [levels=7,13,16] [secs=30] [dummy=Yago]

Prints damage per second against the dummy, split basic/physical (AD), spell (SD) and pure.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from o2.world import World, LEVEL_SOULS, START_SOULS          # noqa: E402
from o2.brain import Brain, BUILDS                             # noqa: E402
from o2.draft import pools, POSITION_BUILDS                    # noqa: E402

LEVELS = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "7,13,16").split(",")]
SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
DUMMY = sys.argv[3] if len(sys.argv) > 3 else "Yago"


def run(name, pos, level):
    w = World(waves=False, structures=False, jungle=False, seed=1)
    a = w.add_hero("A", name, pos=(176.0, 192.0), slot=0)
    d = w.add_hero("B", DUMMY, pos=(176.0, 200.0), slot=0)
    for u in (a, d):
        u.souls_earned = float(LEVEL_SOULS[level - 1])
        w._apply_level(u, level, fresh=True)
        w._spend_points(u)
    a.souls = float(START_SOULS + LEVEL_SOULS[level - 1])
    build = POSITION_BUILDS.get((name, pos)) or BUILDS.get(name, [])
    a.build = build
    for it in build:
        if not w.buy(a.uid, it, anywhere=True):
            break
    a.hp = a.max_hp
    w.add_status(d, "stun", 1.0, 1e6, d, {})
    b = Brain(w, {a.uid: "mid", d.uid: "mid"})          # used only for its ability reach checks
    w.update_vision(force=True)
    t_end = w.t + SECS
    casts = 0
    while w.t < t_end - 1e-9:
        d.hp = d.max_hp * 100.0                          # the dummy never dies (health above its max, so a big
                                                         # burst can't kill it; % max-health damage still uses max_hp)
        if not getattr(a, "cast", None):
            for i, ab in enumerate(a.kit or []):
                if ab.get("ult") or a.ab[i]["tier"] <= 0 or not b._ready(a, i):
                    continue
                ok, kw = b._reach(a, ab, a.ab[i]["tier"], d)
                if ok and w.order_cast(a.uid, i, **kw):
                    casts += 1
                    break
        if not getattr(a, "cast", None) and (a.mode != "attack" or a.target != d.uid):
            w.order_attack(a.uid, d.uid)
        w.step()
    s = a.stats
    return {"ad": s["dmg_hero_ad"] / SECS, "sd": s["dmg_hero_sd"] / SECS, "pure": s["dmg_hero_pure"] / SECS,
            "items": list(a.items), "casts": casts}


if __name__ == "__main__":
    out = []
    for pos, names in sorted(pools().items()):
        for n in names:
            row = {"pos": pos, "hero": n}
            for lv in LEVELS:
                r = run(n, pos, lv)
                row[lv] = r
            out.append(row)
            print(f"{pos:8} {n:10} " + "  ".join(
                f"L{lv}: {row[lv]['ad'] + row[lv]['sd'] + row[lv]['pure']:6.1f}/s (AD {row[lv]['ad']:5.1f} SD {row[lv]['sd']:5.1f} "
                f"P {row[lv]['pure']:4.1f}, {len(row[lv]['items'])} items)" for lv in LEVELS), flush=True)
    json.dump(out, open(os.path.join("out", "dps_lab.json"), "w"), indent=1)
