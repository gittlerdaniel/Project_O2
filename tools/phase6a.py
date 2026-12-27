"""Phase 6a: a 10-minute laning game run by the laning brain. Default lineup (Dan, Dec 14): the Dragnarok six
(o2/kits_o2.py O2_LANES, O2_JUNGLER); roster="random" rolls Heroes per position; roster="dummies" plays the six test
dummies (data/test_dummies.json), which are never picked in a draft or real game.

python3 tools/phase6a.py [seed] [ratingA] [ratingB]   -> out/phase6a_game.txt
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from o2.brain import Brain                                    # noqa: E402
from o2.geometry import dist                                  # noqa: E402
from o2.world import World, STRUCT_RANGE                      # noqa: E402

LANES = [("Warden", "left"), ("Sunshine", "left"), ("Captain", "mid"), ("Diplomat", "right"), ("Firefighter", "right")]
TEAM = {"A": "Team A", "B": "Team B"}


def run_laning(seed=0, rating_a=75, rating_b=75, minutes=10.0, jungle=False, skills=None, on_tick=None,
                swap_b=False, swap_a=False, roster=None, players=None, public=False):
    """jungle=True adds the jungler and turns on camps and objectives (step 6b).
    players (Dan, Dec 14; o2/players.py): {"A": [player, ...], "B": [...]} in lineup slot order; their ratings,
    comfort, affinity and form set each Hero's skills. None: every skill = the team rating, as before. A team may
    also be given as {"team": "Team name", "players": [player, ...]}; the names go to w.team_names (replays).
    skills: None (every skill = the team rating) or "seeded" (rating +/- a seeded 0-5 per skill)."""
    from o2.world import seeded_skills
    w = World(waves=True, structures=True, jungle=jungle, seed=seed)
    w.public = public              # Dan, Dec 16: public lobby (fight lines 0.87 / 0.64; o2/fights.py)
    w.team_names = {}
    if players:                                            # Dec 14: {"team": name, "players": [...]} per side
        flat = {}
        for t, v in players.items():
            if isinstance(v, dict):
                w.team_names[t] = v.get("team")
                flat[t] = v["players"]
            else:
                flat[t] = v
        players = flat
    lanes = {}
    if roster == "random" or isinstance(roster, dict):     # Dan, Dec 13: a random Hero per position for each team
        from o2.draft import roll_game, POSITION_BUILDS, POSITION_SKILL_ORDER, roll_style
        from o2.kits import KITS
        w.farmers = set()
        if isinstance(roster, dict):                        # Dec 16: drafted lineups {"A": (lineup, farmers), "B": ...}
            game = roster
        else:
            feat = [h for h in os.environ.get("O2_FEATURE", "").split(",") if h.strip()]
            game = roll_game(seed, featured=feat or None)   # Dan, Dec 14: no mirror picks
        for team, r in (("A", rating_a), ("B", rating_b)):
            other = "B" if team == "A" else "A"         # O2_SWAP_LINEUPS: each side plays the other's roll (side test)
            lineup, farm = game[other if os.environ.get("O2_SWAP_LINEUPS") else team]
            for slot, (name, lane, pos) in enumerate(lineup):
                if lane == "jungle" and not jungle:
                    continue
                sk = seeded_skills(r, seed, team, slot) if skills == "seeded" else None
                u = w.add_hero(team, name, slot=slot, rating=r, skills=sk,
                               player=players[team][slot] if players else None)
                u.position = pos
                u.build = POSITION_BUILDS.get((name, pos))
                order = POSITION_SKILL_ORDER.get((name, pos))
                sty = roll_style(name, pos, seed, team)     # Dan, Dec 16: a hybrid rolls AD or SD each game
                if sty:
                    u.style, u.build, order = sty[0], sty[1] or u.build, sty[2] or order
                    w.event("style", name=name, team=team, style=sty[0])
                if order:
                    names = [a["name"] for a in KITS[name]]
                    u.skill_order = [names.index(x) for x in order]
                if name in farm and lane in ("left", "right"):
                    w.farmers.add(u.uid)
                lanes[u.uid] = lane
            w.event("lineup", team=team, heroes=[(n, l, p) for n, l, p in lineup])
        roster = []
    elif roster in (None, "o2"):      # Dan's six baseline Heroes; the default since Dec 14 (OVERDRIVE removal)
        from o2.kits_o2 import O2_LANES, O2_JUNGLER
        roster = O2_LANES + ([(O2_JUNGLER, "jungle")] if jungle else [])
    else:
        roster = LANES + ([("Peace", "jungle")] if jungle else [])   # roster="dummies": the six test dummies
    for team, r in (("A", rating_a), ("B", rating_b)):
        for slot, (name, lane) in enumerate(roster):
            sk = seeded_skills(r, seed, team, slot) if skills == "seeded" else None
            u = w.add_hero(team, name, slot=slot, rating=r, skills=sk,
                           player=players[team][slot] if players else None)
            if ((swap_b and team == "B") or (swap_a and team == "A")) and lane in ("left", "right"):
                lane = "right" if lane == "left" else "left"    # same pairs in the same physical lanes
            lanes[u.uid] = lane
    b = Brain(w, lanes)
    tower_ticks = {uid: 0 for uid in lanes}
    dive_ticks = {uid: 0 for uid in lanes}
    last_fight = {}
    low_samples = []                                          # (uid, t) when a Hero first dips under its low line
    back_up = []                                              # (uid, t) when a low Hero heals back over the line
    was_low = {uid: False for uid in lanes}
    end = minutes * 60.0
    while w.t + 1e-9 < end and not w.winner:
        b.tick()
        w.step()
        if on_tick:
            on_tick(w, b)
        for uid in lanes:
            u = w.units[uid]
            if b.state[uid].get("fight"):
                last_fight[uid] = w.t
            if not u.alive:
                was_low[uid] = False
                continue
            if any(s.kind == "structure" and s.alive and s.team != u.team and dist(s.pos, u.pos) <= STRUCT_RANGE
                   for s in w.units.values()):
                if b.state[uid].get("fight") or w.t - last_fight.get(uid, -1e9) <= 3.0 or b.state[uid].get("dive_out"):
                    dive_ticks[uid] += 1                 # an allowed dive (6c-1 rules) and the walk out after it
                elif b.state[uid].get("siege"):
                    dive_ticks[uid] += 1                 # a push on the tower behind the wave (1.1: Vaelos clears mid,
                    #                                      hits the Watchtower while it shoots his troopers, leaves)
                else:
                    tower_ticks[uid] += 1
            import o2.brain as _B
            from o2.siege import LANE_PHASE as _LP
            line = _B.EARLY_LOW if (_B.EARLY_LOW > 0 and w.t < _LP) else _B.LOW_HP   # Dan's rule: 18% laning, 30% after
            low = u.hp < line * u.max_hp                              # the low line in effect (Dec 11: 18% in laning)
            if low and not was_low[uid]:
                low_samples.append((uid, w.t))
            elif was_low[uid] and not low:
                back_up.append((uid, w.t))                        # healed back over the line (Regen Flask, Dec 14)
            was_low[uid] = low
    return w, b, {"tower_ticks": tower_ticks, "dive_ticks": dive_ticks, "low": low_samples, "back_up": back_up}


def report(w, b, extra):
    out = []
    for team in ("A", "B"):
        out.append("%s" % TEAM[team])
        out.append("  %-7s %-5s %3s %5s %6s %4s %3s %3s %5s %6s %6s %5s  %s" % (
            "Hero", "lane", "lvl", "souls", "LH", "try", "K", "D", "trade", "poke", "allin", "back", "items"))
        for uid, lane in b.lanes.items():
            u = w.units[uid]
            if u.team != team:
                continue
            s = b.stats[uid]
            out.append("  %-7s %-5s %3d %5d %6d %4d %3d %3d %5d %6d %6d %2d/%-2d  %s" % (
                u.name, lane, u.level, u.souls_earned, u.last_hits, s["lh_tries"], u.kills, u.deaths, s["trades"],
                s["pokes"], s["allins"], s["recalls_low"], s["recalls_shop"], ", ".join(u.items) or "-"))
    out.append("")
    downs = [e for e in w.log if e["e"] == "structure_death"]
    out.append("Structures down: " + (", ".join("%s %s" % (e.get("team"), e.get("name")) for e in downs) or "none"))
    out.append("Time inside an enemy structure's range: %.1f s outside fights, %.1f s in dives" % (
        sum(extra["tower_ticks"].values()) / 10, sum(extra.get("dive_ticks", {}).values()) / 10))
    out.append("Dips under 30%% health: %d" % len(extra["low"]))
    out.append("")
    out.append("LH = last hits, try = last-hit attempts rolled by the brain (rating sets the success chance),")
    out.append("back = recalls at low health / recalls to shop.")
    out.append("")
    out.append("Timeline (kills, all-ins, recalls, buys)")
    names = {u: "%s %s" % (TEAM[w.units[u].team], w.units[u].name) for u in b.lanes}
    who = lambda e: "%s %s" % (TEAM.get(e.get("team"), "?"), e.get("name"))
    for e in w.log:
        k = e["e"]
        m, sec = divmod(e["t"], 60)
        ts = "%2d:%04.1f" % (m, sec)
        if k == "hero_death":
            ass = ", ".join(names.get(a, str(a)) for a in e.get("assists", [])) or "none"
            k_ = e.get("killer")
            by = ("%s %s" % (TEAM["B" if e["team"] == "A" else "A"], k_)) if k_ else "troopers or a structure (no Hero credit)"
            out.append("%s  %s killed by %s (assists: %s)" % (ts, who(e), by, ass))
        elif k == "all_in":
            out.append("%s  %s goes all in on %s" % (ts, who(e), e["at"]))
        elif k == "recall_done":
            out.append("%s  %s recalls to base" % (ts, who(e)))
        elif k == "recall_cancel":
            out.append("%s  %s recall cancelled (%s)" % (ts, who(e), e["why"]))
        elif k == "buy":
            out.append("%s  %s buys %s" % (ts, who(e), e["item"]))
        elif k == "sell":
            out.append("%s  %s sells %s" % (ts, who(e), e.get("item")))
        elif k == "structure_death":
            out.append("%s  STRUCTURE DOWN: %s" % (ts, e))
    return "\n".join(out)


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    ra = int(sys.argv[2]) if len(sys.argv) > 2 else 75
    rb = int(sys.argv[3]) if len(sys.argv) > 3 else 75
    w, b, extra = run_laning(seed, ra, rb)
    txt = "Phase 6a laning game: seed %d, Team A rated %d, Team B rated %d, 10 minutes, jungle off (Peace out)\n\n" % (
        seed, ra, rb) + report(w, b, extra)
    os.makedirs("out", exist_ok=True)
    name = "out/phase6a_game.txt" if ra == rb else "out/phase6a_skill_%d_vs_%d.txt" % (ra, rb)
    open(name, "w").write(txt + "\n")
    print(txt[:3000])
