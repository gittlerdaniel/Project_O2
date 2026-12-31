"""How each team sees the meta, and what else goes into a draft pick (Dan, Dec 25).

"Teams should basically have their own sense of the meta ... let the win rates of the tournaments and BvT pave the way a
little bit, but it should not be just like now these results mean this is what the pick is."

A team's rating of a Hero, in win-rate points, is four parts:
  1. the general meta   its MetaRead (o2/drafter.py): Dan's test batches, with the coach's reading error
  2. play style         its coach is an early-game, balanced or late-game coach: up to +/- STYLE by the Hero's power spike.
                        A new coach brings his own style
  3. team opinion       a lasting like or dislike of each Hero (spread OPINION). It never fades; a patch that changes the
                        Hero, or a new year, makes the team think again
  4. pro results        two months of BvT-TV and events (PRO_WEEKS). The Hero's win rate across all teams, times how much
                        this coach listens to results (LISTEN), plus the team's own record on the Hero; at most PRO_CAP.
                        It builds up by PRO_STEP a week, so one bad event does little and two bad months do a lot
Parts 2-4 are worked out fresh before each week, so a coach change or a patch shows at once.

A pick also counts team comp (comp_fit: damage mix, a second front-liner, Heroes that peak together; at most about 2) and
the coach's trust in his player's signature (SIGNATURE_PICK x TRUST: a plus or a minus). Comfort already counts.
"""
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STYLE = 2.0                  # Dan, Dec 25 ("numbers look good")
OPINION, OPINION_CAP = 2.4, 4.8      # PICK: was 1.5, 3.3 until the ratings table stopped being squashed toward 50 (Dec 25)
# Dan, Dec 25: "if Nia goes through 2 months of being considered strong, but her results are clearly pretty poor ... we're
# not having success on her, so we're willing to pass on her"; "different teams should have different interpretations".
PRO_WEEKS = 8                        # two months
PRO_WEIGHT, PRO_PRIOR = 0.80, 100.0  # 0.80 from 1.2 (Dan, Dec 28; was 0.50): results count for more, but not fully. PICK: every team's results; PRO_PRIOR extra even games steady a short run
OWN_WEIGHT, OWN_PRIOR = 0.15, 20.0   # PICK: the team's own results on the Hero
LISTEN = (0.4, 1.6)                  # PICK: from coaches who trust their own view to coaches who follow results
PRO_CAP, PRO_STEP = 6.4, 1.0         # from 1.2 (Dan, Dec 28; was 4.0 and 0.5). PICK: the most results can move a rating in all, and in one week
EXPECT = 0.5                         # from 1.3 (Dan, Dec 30): the test batches are the undercurrent and results nudge from
                                     # there. A Hero is judged against a point this far from 50 to what the team thinks he
                                     # is worth: a 55.8 Hero who wins half his games is a letdown (was: judged against 50)
PRO_ENOUGH = 0.5                     # PICK: a Hero with under half the average Hero's games is left out
# Patch day (Dan, Dec 28): every coach makes his own guess at how strong each new or changed Hero is. How far off he is, by
# Drafting: a poor drafter by about 6 points, a great one by about 1; a changed Hero, whom everyone knows, by half that.
# The weekly catch-up (four quick weeks after a patch) and pro results then correct it.
GUESS_MISS = ((40, 6.0), (64, 2.4), (95, 1.0))
GUESS_SPREAD, CHANGED_MISS = (0.4, 1.2), 0.5
STYLES = (("early", 3), ("balanced", 4), ("late", 3))                     # PICK: how common each style is
SPIKE = {"Early": -1.0, "Early/Mid": -0.5, "Mid": 0.0, "Mid/Late": 0.5, "Late": 1.0}
LEANS = {"early": -1.0, "balanced": 0.0, "late": 1.0}
DAMAGE_FIT, FRONT_FIT, PEAK_FIT = 0.8, 0.6, 0.6      # PICK: the three parts of team comp ("up to about +2")
SIGNATURE_PICK = 1.0         # PICK, with TRUST: coaches differ on open signatures; no target share (Dan, Dec 29)
TRUST = (-1.0, 1.4)          # coaches run from "the meta comes first" (holds signatures back) to "play your best Hero"

_HEROES = {}


def heroes():
    if not _HEROES:
        _HEROES.update(json.load(open(os.path.join(ROOT, "data", "dragnarok_heroes.json")))["heroes"])
    return _HEROES


def spike(hero):
    return SPIKE.get(heroes().get(hero, {}).get("power_spike"), 0.0)


def _who(team):
    """A style belongs to the coach; a team without one (orgless) has its own."""
    return team.get("coach") or team["name"]


def style(team):
    return random.Random("style-" + _who(team)).choices([s for s, _ in STYLES], [n for _, n in STYLES])[0]


def trust(team):
    return round(random.Random("trust-" + _who(team)).uniform(*TRUST), 3)


def opinion(team_name, hero, stamp):
    """stamp: the year and the last patch that changed this Hero."""
    x = random.Random(f"opinion-{team_name}-{hero}-{stamp}").gauss(0.0, OPINION)
    return max(-OPINION_CAP, min(OPINION_CAP, x))


def own_view(team, names, stamps):
    """{Hero: play style + opinion} for one team."""
    lean = STYLE * LEANS[style(team)]
    return {h: lean * spike(h) + opinion(team["name"], h, stamps(h)) for h in names}


def patch_guess(name, drafting, hero, strength, stamp, new):
    """What this team thinks a new or changed Hero is worth on patch day."""
    from .drafter import _interp
    r = random.Random(f"guess-{stamp}-{name}-{hero}")
    miss = _interp(GUESS_MISS, drafting) * r.uniform(*GUESS_SPREAD) * (1.0 if new else CHANGED_MISS)
    return strength + r.choice((-1.0, 1.0)) * miss


def listen(team):
    return round(random.Random("listen-" + _who(team)).uniform(*LISTEN), 3)


def _pull(games, wins, prior, expect=50.0):
    """Win rate minus what was expected, with `prior` extra games that went as expected."""
    return (100.0 * wins + expect * prior) / (games + prior) - expect


def pro_shift(record, own=None, listens=1.0, base=None):
    """{Hero: points added to one team's rating}. record: {Hero: [games, wins]} for all teams; own: the same for this
    team. base: {Hero: this team's read of the general meta}, what it expects of him (EXPECT). A Hero with under PRO_ENOUGH of the average Hero's games gets nothing from the first part: 0-6 says nothing when
    the others have 20 or 30 (Dan, Dec 25)."""
    out, own = {}, own or {}
    expect = {h: 50.0 + EXPECT * ((base or {}).get(h, 50.0) - 50.0) for h in record}
    enough = PRO_ENOUGH * sum(g for g, _ in record.values()) / max(1, len(record))
    for h, (g, w) in record.items():
        x = listens * PRO_WEIGHT * _pull(g, w, PRO_PRIOR, expect[h]) if g >= enough else 0.0
        if h in own:
            x += OWN_WEIGHT * _pull(*own[h], OWN_PRIOR, expect[h])
        out[h] = max(-PRO_CAP, min(PRO_CAP, x))
    return out


def pro_step(was, aim, fresh=()):
    """This week's shift: PRO_STEP at most from last week's. A Hero just patched (fresh) starts over at once."""
    out = {}
    for h in set(was) | set(aim):
        a, b = was.get(h, 0.0), aim.get(h, 0.0)
        out[h] = b if h in fresh else a + max(-PRO_STEP, min(PRO_STEP, b - a))
    return out


def comp_fit(hero, pos, mates):
    """What this Hero adds to the Heroes its team already has ({position: Hero})."""
    if not mates:
        return 0.0
    H = heroes()
    me, rest = H.get(hero, {}), [H.get(h, {}) for h in mates.values()]
    side = {"AD": 1.0, "SD": -1.0}
    tilt = sum(side.get(x.get("damage_type"), 0.0) for x in rest) / len(rest)
    fit = -DAMAGE_FIT * tilt * side.get(me.get("damage_type"), 0.0)          # against an all-AD team, SD is worth more
    front = ("Frontliner", "Bruiser")
    if pos == "Flex" and me.get("role") in front and sum(x.get("role") in front for x in rest) < 2:
        fit += FRONT_FIT
    fit += PEAK_FIT * spike(hero) * sum(spike(h) for h in mates.values()) / len(mates)
    return fit


# ---------------- signatures a player can play ----------------
MIN_POOL, FILL_COMFORT = 3, 85.0
NEW_SIGNATURES = {"Miyabi": 6, "Yago": 6}     # Dan, Dec 25: both became Jungle only, and no Jungler had them (one did)


def fix_signatures(league):
    """Dan, Dec 25: 32 pros had a signature their position can't play (Heroes changed position after the pool was made).
    Each takes the best Hero he already knows and can play; then the Junglers who suit Miyabi and Yago best take them as
    signatures. Runs once per league. Returns [(player, position, old signature, new signature)]."""
    from .drafter import fits
    if getattr(league, "signatures_fixed", False):
        return []
    league.signatures_fixed = True
    moved = []
    live = {h: p for h, p in sorted(league.players.items()) if not p.get("retired")}
    names = sorted({h for p in live.values() for h in p.get("affinity", {})})
    rostered = {h for r in league.teams for t in league.teams[r] + league.orgless[r] for h in league.roster(t)}
    aff = lambda p, h: p.get("affinity", {}).get(h, 0.0)
    for handle, p in live.items():
        pool, old = p.get("pool", {}), p.get("signature")
        if not pool:
            continue
        for h in [h for h in pool if not fits(h, p["pos"])]:
            pool.pop(h)
        while len(pool) < MIN_POOL:
            left = [h for h in names if h not in pool and fits(h, p["pos"])]
            if not left:
                break
            pick = max(left, key=lambda h: (aff(p, h), h))
            pool[pick] = max(FILL_COMFORT, p.get("comfort_extra", {}).pop(pick, 0.0))
        if old and not fits(old, p["pos"]):
            p["signature"] = max(pool, key=lambda h: (pool[h], aff(p, h), h))
            moved.append((handle, p["pos"], old, p["signature"]))
    done = {m[0] for m in moved}
    for hero, n in sorted(NEW_SIGNATURES.items()):
        have = sum(p.get("signature") == hero for p in live.values())
        free = [h for h, p in live.items() if p["pos"] == "Jungle" and h not in done and
                p.get("signature") not in NEW_SIGNATURES and p.get("pool")]
        free.sort(key=lambda h: (-(aff(live[h], hero) + (3.0 if h in rostered else 0.0)), h))   # suits him, plays now
        for handle in free[:max(0, n - have)]:
            p = live[handle]
            old = p["signature"]
            p["pool"][hero] = max(p["pool"].get(hero, 0.0), p.get("comfort_extra", {}).pop(hero, 0.0),
                                  p["pool"].get(old, 95.0))      # as sure on it as on his old signature
            p["signature"] = hero
            done.add(handle)
            moved.append((handle, "Jungle", old, hero))
    return moved
