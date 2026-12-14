"""Phase 6c-1 fight lab: set-up fights in an empty arena (no troopers, no structures, no jungle).

Each side's Heroes stand in a line; the sides start `gap` m apart in the mid lane. Every Hero is set to `level`.
`opener`: the team that attacks first ("A", "B" or None: nobody is forced, the brains decide).
`spread`: a team whose group targets the nearest enemy instead of the fastest kill.
`no_retreat`: a team that never pulls out of a fight.
Returns kills, deaths and the health left on each side after `secs` seconds.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from o2.brain import Brain                                   # noqa: E402
from o2.world import World                                   # noqa: E402
from o2.geometry import dist                                 # noqa: E402


def fight(team_a, team_b, seed=0, level=9, gap=16.0, opener="A", spread=None, no_retreat=None, secs=30.0,
          formation=False, dump=(), engage=False, start=0.0):
    w = World(waves=False, structures=False, jungle=False, seed=seed)
    w.t = start                    # game clock at the fight (Dec 11: past 14:00 the laning-phase rules are off)
    lanes = {}
    for team, names, y in (("A", team_a, 200.0 - gap / 2), ("B", team_b, 200.0 + gap / 2)):
        for i, n in enumerate(names):
            x = 176.0 + (i - (len(names) - 1) / 2) * 3.0
            yy = y
            if formation:              # lined up as a team would: back line 6 m behind, Assassin 3 m behind
                role = w.heroes_data[n].get("role")
                back = {"Caster": 6.0, "Marksman": 6.0, "Support": 6.0, "Assassin": 3.0}.get(role, 0.0)
                yy = y - back if team == "A" else y + back
            u = w.add_hero(team, n, pos=(x, yy), slot=i)
            from o2.world import LEVEL_SOULS
            u.souls_earned = float(LEVEL_SOULS[level - 1])  # so a kill doesn't recalculate it to a lower level
            w._apply_level(u, level, fresh=True)
            w._spend_points(u)
            u.base = (x, 20.0) if team == "A" else (x, 420.0)
            lanes[u.uid] = "mid"
    b = Brain(w, lanes)
    b.dump_teams = set(dump)                 # 6c-3 proof: these teams use every ability as soon as it is ready
    if spread:                     # each Hero of the spreading team hits a different enemy (round robin)
        orig_act = b.fight_act

        def act(u, orig_act=orig_act):
            f = b.state[u.uid].get("fight")
            if u.team == spread and f and f["call"] == "fight":
                mates = sorted((w.units[x] for x in lanes if w.units[x].team == spread and w.units[x].alive),
                               key=lambda h: h.sym)
                foes = sorted((h for h in w.units.values() if h.kind == "hero" and h.team != spread and h.alive),
                              key=lambda h: h.sym)
                if foes and u in mates:
                    f["target"] = foes[mates.index(u) % len(foes)].uid
            return orig_act(u)
        b.fight_act = act
    if no_retreat:
        b.leave_under = {no_retreat: -1.0}
    w.update_vision(force=True)
    if opener and engage:
        # (Dec 10, Dan: option c) an opening the way games have one: the opener's engagers (abilities tagged
        # Engage first) cast on the nearest enemy front-liner, and the whole team follows up on that target
        from o2.kits import JOBS
        att = [w.units[u] for u in lanes if w.units[u].team == opener]
        dfn = [w.units[u] for u in lanes if w.units[u].team != opener]
        fronts = [f for f in dfn if getattr(f, "role", None) in ("Frontline", "Bruiser")] or dfn
        tgt = min(fronts, key=lambda f: (min(dist(a.pos, f.pos) for a in att), f.sym))
        for a in att:
            for i, ab in enumerate(a.kit):
                if JOBS[a.name][ab["name"]][0] == "Engage" and b._ready(a, i):
                    ok, kw = b._reach(a, ab, a.ab[i]["tier"], tgt)
                    if ok and w.order_cast(a.uid, i, **kw):
                        break
            b.state[a.uid]["fight"] = {"call": "fight", "kind": "opener", "target": tgt.uid, "ratio": 1.0,
                                       "start": tgt.pos}
    elif opener:
        att = [w.units[u] for u in lanes if w.units[u].team == opener]
        dfn = [w.units[u] for u in lanes if w.units[u].team != opener]
        for a in att:
            tgt = min(dfn, key=lambda f: (dist(a.pos, f.pos), f.sym))
            w.order_attack(a.uid, tgt.uid)
            b.state[a.uid]["fight"] = {"call": "fight", "kind": "opener", "target": tgt.uid, "ratio": 1.0,
                                       "start": tgt.pos}
    while w.t < start + secs:
        b.tick()
        w.step()
    out = {}
    for team in ("A", "B"):
        hs = [w.units[u] for u in lanes if w.units[u].team == team]
        out[team] = {"kills": sum(h.kills for h in hs), "deaths": sum(h.deaths for h in hs),
                     "hp": round(sum(h.hp for h in hs if h.alive) / sum(h.max_hp for h in hs), 3)}
    return out, w


if __name__ == "__main__":
    r, w = fight(["Diplomat", "Sunshine"], ["Captain"], seed=1)
    print(r)
    print([(e["t"], e["e"], e.get("name"), e.get("call"), e.get("target"), e.get("ratio")) for e in w.log
           if e["e"] in ("fight_call", "hero_death", "chase_stop", "escape")][:30])
