"""Roster moves (Dan, Dec 20 spec sections 4 and 5; Design Decisions "Free agency signings", "Orgless pickup teams",
"Orgless churn during the season", "Contracts", "Coaches over time").

Every signing, in season or in December, goes through sign(): a shortlist of up to the 5 best available players at the
position within 7.4 points of the best, weighted 31.7 / 24.3 / 19.6 / 14.1 / 10.3, times the nudges (x1.137 if his pool
covers Heroes the team lacks; x1.085 for a young high-potential player when the coach's Development is 70+), his
showcase level (x1.38 orgless match won, x1.62 an orgless team's best performer at an event, x1.19 BvT-TV series won,
never past x1.38 for BvT-TV; the highest level counts), x0.74 for a rookie in his first December window; free agents
rated 65-84 hold out 2.6% per window; 85+ never. After every signing the lineup rule runs: a Sub better than the starter
at his position takes the spot. A starter swapped out is released if the team already has 7, else he becomes the Sub.

Claude's readings, flagged for Dan (the docs don't say):
  * "Young high-potential": 21 or under with High or Elite potential.
  * A team's Sub steps in for a missing starter only if he plays that position; otherwise the team signs a stand-in.
  * A post-Masters 7th player is signed at the position of the team's lowest-rated starter.
  * A returning hiatus player who keeps his spot: the stand-in becomes the Sub, or is released if that makes 8.
  * An orgless player who takes a hiatus leaves his orgless team (it refills the spot).
  * An orgless core that is kept takes a new name half the time.
  * "Reaches a regional event's semifinal" (the 22.2% new-org roll) = finishes in the top 4.
"""
from .league import OLD_MEMBERS, ORGLESS_NAMES, contract_years, coach_contract_years, rng, roll
from .season import POSITIONS, REGIONS

SHORTLIST, WITHIN, SHORT_W = 5, 7.4, (31.7, 24.3, 19.6, 14.1, 10.3)
POOL_NUDGE, YOUNG_NUDGE, YOUNG_DEV = 1.137, 1.085, 70.0
SHOWCASE = {"orgless_win": 1.38, "orgless_best": 1.62, "bvt_win": 1.19}
ROOKIE_X = 0.74
HOLDOUT, HOLDOUT_RANGE = 0.026, (65.0, 85.0)
STANDOUT = 0.125
# Dan, Dec 28: roster moves follow results, player by player; anything random is once in a blue moon
STRUGGLING = 35.0                                   # an average game score under this (an average game is about 50)
SWAP_ONCE, SWAP_TWICE, FORM_GAP = 0.264, 0.528, 5.0 # a pro starter who struggled at this event / at two in a row; how much
                                                    # lower his replacement may be rated
FORM_GAMES, FORM_MIN = 4, 3                         # orgless form: the last 4 BvT-TV games with the team, at least 3
ORGLESS_DROP, ORGLESS_BETTER, SHINING = 0.186, 0.064, 60.0
MOON_PLAYER, MOON_TEAM, MOON_PRO = 0.0001, 0.0001, 0.0001   # a week / a week / an event: about one in two years, all told
FALLING_OUT = ("Left for personal reasons: didn't get along with {mate}", "Left for personal reasons: needed time away",
               "Left for personal reasons: a falling-out over how the team plays")
SEVENTH = 0.372
HIATUS_MONTHLY, HIATUS_MONTHS, HIATUS_KEEP = 0.0005, (1, 2, 3, 4), 3
# Dan, Dec 29 (8 of 17 split in May): one bad month mostly means roster moves; two winless months in a row can end a team.
ORGLESS_CORE = {"even": 0.0, "mixed": 0.338, "winless": 0.526, "winless twice": 0.338}
ORGLESS_APART = {"even": 0.0, "mixed": 0.148, "winless": 0.148, "winless twice": 0.526}
RENAME_LOST = 3                                     # a new name only when this many of the six go at once (Dan, Dec 29)
ORGLESS_LOST = 0.142                                # more for each player lost that month
ORGLESS_GUT, ORGLESS_GUTTED = 3, 0.384              # a winning team that lost this many of its six
ORGLESS_NEW = ((1, 0.462), (2, 0.297), (3, 0.074), (0, 0.167))
CORE_RENAME = 0.5                                   # flagged reading
NEW_ORG = 0.222
BUYOUT, BUYOUT_PLACES = 0.286, ("1st", "2nd", "3rd", "4th")   # Dan, Dec 27
COACH_FIRE_MID = 0.147
MIN_ROSTER, MAX_ROSTER = 6, 7


# ---------------- looking things up ----------------
def team_of(lg, handle):
    for r in REGIONS:
        for t in lg.teams[r]:
            if handle in lg.roster(t):
                return t
    return None


def orgless_of(lg, handle):
    for r in REGIONS:
        for t in lg.orgless[r]:
            if handle in lg.roster(t):
                return t
    return None


def coach_dev(lg, team):
    c = lg.coaches.get(team.get("coach")) if team else None
    return c["development"] if c else None


def roster_size(lg, team):
    return len(lg.roster(team))


# ---------------- signing ----------------
def showcase_x(player):
    lv = player.get("showcase") or {}
    xs = [SHOWCASE[k] for k, on in lv.items() if on]
    return max(xs) if xs else 1.0


def candidates(lg, region, pos, holdouts=()):
    pro = lg.on_pro_roster(region)
    return [p for p in lg.free(region) + [lg.players[h] for h in lg.on_orgless(region)]
            if p["pos"] == pos and p["handle"] not in pro and p["handle"] not in holdouts and not p.get("retired")
            and not p.get("hiatus_months_left")]


def sign(lg, team, pos, r, month, reason, holdouts=(), better_than=None, december=False, not_him=None,
         never=()):
    """Pick a player for team at pos through the shortlist; returns the handle or None. better_than: only players
    rated above this (struggling-team swaps)."""
    region = team["region"]
    pool = [p for p in candidates(lg, region, pos, holdouts)
            if (better_than is None or p["overall"] > better_than) and p["handle"] != not_him and
            p["handle"] not in never]
    if not pool:
        return None
    pool.sort(key=lambda p: (-p["overall"], p["handle"]))
    best = pool[0]["overall"]
    short = [p for p in pool[:SHORTLIST] if p["overall"] >= best - WITHIN]
    have = set().union(*[set(lg.players[h].get("pool", {})) for h in lg.roster(team)]) if lg.roster(team) else set()
    dev = coach_dev(lg, team)
    weights = []
    for i, p in enumerate(short):
        w = SHORT_W[i]
        if set(p.get("pool", {})) - have:
            w *= POOL_NUDGE
        if p["age"] <= 21 and p.get("potential") in ("High", "Elite") and dev is not None and dev >= YOUNG_DEV:
            w *= YOUNG_NUDGE
        w *= showcase_x(p)
        if december and p.get("rookie_year") == lg.year:
            w *= ROOKIE_X
        weights.append(w)
    pick = r.choices(short, weights=weights)[0]
    place(lg, team, pick["handle"], pos, month, reason)
    return pick["handle"]


def place(lg, team, handle, pos, month, reason):
    """Put a signed player on a pro team: an open starting spot at his position, else the Sub spot."""
    p = lg.players[handle]
    orgs = [t for r in REGIONS for t in lg.orgless[r] if handle in lg.roster(t)]
    if team["starters"].get(pos) is None:
        team["starters"][pos] = handle
    elif team.get("sub") is None:
        team["sub"] = handle
    else:
        raise ValueError(f"{team['name']} has no room for {handle}")
    for org in orgs:       # after he is on the pro roster, so the orgless refill can't pick him straight back
        leave_orgless(lg, org, handle, month, f"Signed by {team['name']}")
    p["contract_years"] = contract_years(p["overall"])
    p["pro_roster_this_year"] = True
    p["showcase"] = {}
    lg.note(month, team["region"], "sign", handle, team["name"], reason)
    lineup_rule(lg, team, month)


def lineup_rule(lg, team, month):
    """A Sub better than the starter at his position takes the spot."""
    sub = team.get("sub")
    if not sub:
        return
    pos = lg.players[sub]["pos"]
    st = team["starters"].get(pos)
    if st is not None and team.get("benched") == sub:       # benched for form: his rating doesn't put him straight back
        return
    if st is None or lg.players[sub]["overall"] > lg.players[st]["overall"]:
        team["starters"][pos], team["sub"] = sub, st
        lg.note(month, team["region"], "lineup", sub, team["name"],
                f"Starts at {pos} over {st}" if st else f"Starts at {pos}")


def release(lg, team, handle, month, reason):
    if team.get("sub") == handle:
        team["sub"] = None
    for pos, h in team["starters"].items():
        if h == handle:
            team["starters"][pos] = None
    lg.players[handle]["contract_years"] = 0
    lg.note(month, team["region"], "release", handle, team["name"], reason)


def prospect(p):
    """A young player a team keeps (Dan, Dec 29: Hanil cut Jeongwoo, 17, for a 21-year-old no better than him)."""
    return p["age"] <= 19 or (p["age"] <= 21 and p.get("potential") in ("High", "Elite"))


def swap_out(lg, team, handle, month, reason):
    """A starter swapped out: released if the team already has 7, otherwise he becomes the Sub."""
    pos = next(p for p, h in team["starters"].items() if h == handle)
    if roster_size(lg, team) >= MAX_ROSTER:
        release(lg, team, handle, month, reason + "; released (roster full)")
    else:
        team["starters"][pos] = None
        team["sub"] = handle
        lg.note(month, team["region"], "bench", handle, team["name"], reason + "; now the Sub")
    return pos


# ---------------- stand-ins ----------------
def fill_missing(lg, month, r):
    """Any time: a pro team missing a starter plays its Sub if he plays that position, else signs a stand-in."""
    for region in REGIONS:
        for t in lg.teams[region]:
            for pos in POSITIONS:
                if t["starters"].get(pos):
                    continue
                sub = t.get("sub")
                if sub and lg.players[sub]["pos"] == pos and not lg.players[sub].get("hiatus_months_left"):
                    t["starters"][pos], t["sub"] = sub, None
                    lg.note(month, region, "lineup", sub, t["name"], f"Sub steps in at {pos}")
                    continue
                if roster_size(lg, t) >= MAX_ROSTER and sub:
                    release(lg, t, sub, month, "Released to make room for a stand-in")
                # never the player who just left this team (Dan, Jan 2: Sparkle was signed as his own stand-in), unless
                # there is nobody else
                left = {e["who"] for e in lg.log if e["kind"] == "release" and e["team"] == t["name"] and
                        e["month"] == month and e["year"] == lg.year}
                why = f"Stand-in at {pos}"
                h = sign(lg, t, pos, r, month, why, never=left) or sign(lg, t, pos, r, month, why)
                if h:
                    t.setdefault("standins", {})[pos] = h


# ---------------- orgless teams ----------------
def leave_orgless(lg, team, handle, month, reason, refill=True):
    """refill: fill his seat now. After an event (lg.hold_seats) it stays open until orgless_monthly has decided the team's
    future (Dan, Dec 28: Nowhere joined Team Sign Us and was cut the same day; SuNiu joined Nerf Jungle as it broke up)."""
    for pos, h in list(team["starters"].items()):
        if h == handle:
            team["starters"][pos] = None
    lg.note(month, team["region"], "orgless-leave", handle, team["name"], reason)
    if refill and not getattr(lg, "hold_seats", False):
        lg.fill_orgless(team, team["region"], rng(lg.year, month, "orgless-refill", team["name"], handle),
                        exclude=(handle,), month=month)


def drop_orgless(lg, team, month, reason):
    lg.remember_names(team["region"])
    lg.orgless[team["region"]].remove(team)
    lg.note(month, team["region"], "orgless-apart", team["name"], team["name"], reason)


def fix_orgless_names(lg, records):
    """Once per running season (Dan, Dec 27): learn which names were used and by whom, and give a team that renamed itself
    to another squad's old name its own name back. Returns [(wrong name, own name)]."""
    if hasattr(lg, "orgless_names_used"):
        return []
    region_of = {n: reg for reg, names in ORGLESS_NAMES.items() for n in names}
    squads, back = {}, []                                    # name -> last six seen under it before the rename
    done = {e["team"] for e in lg.log if e["kind"] == "orgless-rename"}
    renamed_at = {n: max(e["month"] for e in lg.log if e["kind"] == "orgless-rename" and e["team"] == n
                         and e["year"] == lg.year) for n in done
                  if any(e["kind"] == "orgless-rename" and e["team"] == n and e["year"] == lg.year for e in lg.log)}
    for g in records:
        for side, name in (("A", g["blue"]), ("B", g["red"])):
            if name in region_of and g["ctx"].get("month", 0) <= renamed_at.get(name, 99):
                six = [x["handle"] for x in g.get("rows") or [] if x["team"] == side]
                if six:
                    squads[name] = six
    for e in [e for e in lg.log if e["kind"] == "orgless-rename"]:
        t = next((t for t in lg.orgless[e["region"]] if t["name"] == e["team"]), None)
        i = next(k for k, x in enumerate(lg.log) if x is e)
        before = any(e["team"] in (x["team"], x["who"]) and x["region"] == e["region"] for x in lg.log[:i])
        if not t or not (before or e["team"] in squads):
            continue
        own = e["who"]
        if len(set(lg.roster(t)) & set(squads.get(e["team"], ()))) >= OLD_MEMBERS \
                or any(o["name"] == own for o in lg.orgless[e["region"]]):
            continue
        for x in lg.log[i + 1:]:
            if x["region"] == e["region"]:
                x["team"] = own if x["team"] == e["team"] else x["team"]
                x["who"] = own if x["who"] == e["team"] else x["who"]
        lg.log.remove(e)
        t["name"] = own
        back.append((e["team"], own))
    used = {reg: {} for reg in REGIONS}
    seen = [n for e in lg.log if e["kind"].startswith("orgless") for n in (e["who"], e["team"])]
    for n in list(squads) + seen:
        if n in region_of:
            used[region_of[n]].setdefault(n, squads.get(n, []))
    lg.orgless_names_used = used
    for reg in REGIONS:
        lg.remember_names(reg)
    return back


def orgless_record(lg, month, events, bvt):
    """How each orgless team's month went (Dan, Dec 28): {name: "winning" / "mixed" / "winless" / None (played nothing)}.
    Winning: a BvT-TV title, a series won against a pro team at a regional event, or a top 4 there. Mixed: at least one
    BvT-TV game won. Even (Dan, Dec 29: Team Sign Us went 3-3 with a final and split over a "poor month"): at least half of
    all its games won, BvT-TV and the event. Winless twice: no BvT-TV win last month either. bvt: region -> its BvT-TV."""
    names = {t["name"] for r in REGIONS for t in lg.orgless[r]}
    win = {w["champion"] for b in bvt.values() for w in b.weeks if w.get("month") == month}
    for ev in events:
        win |= {t for t, p in ev["placements"].items() if p in BUYOUT_PLACES}
        win |= {s["winner"] for s in ev.get("series", []) if s["loser"] not in names}
    games, last = {}, {}
    for g in lg.scores.bvt:                                  # one row per player: every game counts six times
        if g["month"] in (month, month - 1):
            (games if g["month"] == month else last).setdefault(g["team"], []).append(g["win"])
    all_games = {n: list(x) for n, x in games.items()}
    for ev in events:
        for s in ev.get("series", []):
            for n in {s["winner"], s["loser"]} & set(all_games):
                w, l = (int(x) for x in str(s.get("score") or "2-0").split("-"))
                all_games[n] += [True] * 6 * (w if n == s["winner"] else l) + [False] * 6 * (l if n == s["winner"] else w)

    def how(n):
        if n in win:
            return "winning"
        if n not in games:
            return None
        if not any(games[n]):
            return "winless twice" if n in last and not any(last[n]) else "winless"
        return "even" if 2 * sum(all_games[n]) >= len(all_games[n]) else "mixed"
    return {n: how(n) for n in names}


def orgless_form(lg, month):
    """handle -> average game score over the month's BvT-TV games: who played worst when a team rebuilds."""
    t = {}
    for g in lg.scores.bvt:
        if g["month"] == month and g.get("score") is not None:
            t.setdefault(g["handle"], []).append(g["score"])
    return {h: sum(x) / len(x) for h, x in t.items()}


def recent_form(lg, team):
    """handle -> average game score over the last 4 BvT-TV games played for this team (at least 3)."""
    t = {}
    for g in lg.scores.bvt:
        if g["team"] == team["name"] and g.get("score") is not None:
            t.setdefault(g["handle"], []).append(g["score"])
    return {h: sum(t[h][-FORM_GAMES:]) / len(t[h][-FORM_GAMES:]) for h in lg.roster(team) if len(t.get(h, ())) >= FORM_MIN}


def out_early_twice(lg, team):
    """Lost its first game at the last two BvT-TVs it played."""
    wk = {}
    for g in lg.scores.bvt:
        if g["team"] == team["name"]:
            wk.setdefault(g["week"], []).append(g["win"])
    last = sorted(wk)[-2:]
    return len(last) == 2 and not any(any(wk[w]) for w in last)


def break_up_chance(record, lost):
    """Dan, Dec 28: a team breaks up for a reason. lost: players signed away or who walked away this month."""
    if record is None:
        return 0.0
    if record in ("winning", "even"):
        return ORGLESS_GUTTED if lost >= ORGLESS_GUT else 0.0
    return min(1.0, ORGLESS_APART[record] + ORGLESS_LOST * lost)


def rebuild_core(hs, form, keep):
    """Who a rebuilding team keeps: the worst of the month go, but never someone who hasn't played yet (Dan, Dec 30:
    Lasko joined in week 27 and was cut in week 28 without a game)."""
    new = [h for h in hs if h not in form]
    played = sorted((h for h in hs if h in form), key=lambda h: (-form[h], h))
    return set(new + played[:max(0, keep - len(new))])


def orgless_monthly(lg, month, events=(), bvt=None):
    """After each month's event: break up / rebuild / stay by how the month went, then new teams, never past 6, floor 3."""
    from .league import ORGLESS_MAX, ORGLESS_MIN
    record, form = orgless_record(lg, month, events, bvt or {}), orgless_form(lg, month)
    left = [e["team"] for e in lg.log if e["kind"] == "orgless-leave" and e["month"] == month and e["year"] == lg.year
            and not e["reason"].startswith("Dropped")]              # a player the team let go isn't one it lost
    for region in REGIONS:
        r = rng(lg.year, month, "orgless-month", region)
        for t in list(lg.orgless[region]):
            rec, lost = record[t["name"]], left.count(t["name"])
            x, apart = r.random(), break_up_chance(rec, lost)
            if x < apart:
                why = {"winning": "Broke up after losing too many players", "even": "Broke up after losing too many players",
                       "winless": "Broke up after a winless month", "mixed": "Broke up after a poor month",
                       "winless twice": "Broke up after two winless months in a row"}[rec]
                drop_orgless(lg, t, month, why + (f" ({lost} left)" if lost and rec not in ("winning", "even") else ""))
            elif rec in ORGLESS_CORE and x < apart + ORGLESS_CORE[rec]:
                keep = r.choice((2, 3, 4))
                hs = [h for h in t["starters"].values() if h]
                core = rebuild_core(hs, form, keep)
                gone = [h for h in hs if h not in core]
                for pos, h in list(t["starters"].items()):
                    if h and h not in core:
                        t["starters"][pos] = None
                if r.random() < CORE_RENAME and len(POSITIONS) - len(core) >= RENAME_LOST:
                    old = t["name"]
                    t["name"] = lg.free_orgless_name(region, r, core)
                    lg.note(month, region, "orgless-rename", old, t["name"], "New name after losing players")
                lg.fill_orgless(t, region, r, month=month, exclude=gone)
                lg.note(month, region, "orgless-core", t["name"], t["name"],
                        f"Kept {', '.join(h for h in hs if h in core)}" + (f"; out: {', '.join(gone)}" if gone else ""))
                lg.log[-1]["players"] = lg.roster(t)
            elif not all(t["starters"].values()):            # it stays: seats lost this month are filled now
                away = [e["who"] for e in lg.log if e["kind"] == "orgless-leave" and e["team"] == t["name"]
                        and (e["year"], e["month"]) == (lg.year, month)]
                lg.fill_orgless(t, region, r, exclude=away, month=month)
        for _ in range(roll(r, ORGLESS_NEW)):
            if len(lg.orgless[region]) < ORGLESS_MAX:
                lg.form_orgless(region, month, r)
        while len(lg.orgless[region]) < ORGLESS_MIN:
            lg.form_orgless(region, month, r)


def undo_walks(lg, names=("Sigh", "Larg3")):
    """Once per running season (Dan, Dec 28): two orgless players left on the old flat roll, for no reason. They go back to
    the team they left, if still free. Returns [(player, team, who had replaced him)]."""
    if getattr(lg, "walks_undone", False):
        return []
    lg.walks_undone, back = True, []
    for h in names:
        e = next((e for e in reversed(lg.log) if e["kind"] == "orgless-leave" and e["who"] == h
                  and e["reason"] == "Walked away from the team" and (e["year"], e["month"]) == (1, 4)), None)
        t = e and next((t for t in lg.orgless[e["region"]] if t["name"] == e["team"]), None)
        if not t or h not in {p["handle"] for p in lg.free(e["region"])}:
            continue
        pos = lg.players[h]["pos"]
        new = t["starters"].get(pos)
        t["starters"][pos] = h
        lg.log.remove(e)
        j = next((x for x in lg.log if x["kind"] == "orgless-join" and x["who"] == new and x["team"] == t["name"]), None)
        if j:
            lg.log.remove(j)
        back.append((h, t["name"], new))
    return back


def open_titles(lg, bvt):
    """A BvT-TV champion that no longer exists doesn't defend (Dan, Dec 28): its title is left open."""
    for region, b in bvt.items():
        c = b.champion
        if c is not None and c["kind"] == "orgless" and c["name"] not in {t["name"] for t in lg.orgless[region]}:
            b.champion, b.streak = None, 0


def bring_back(lg, region="China", name="Nerf Jungle Esports"):
    """Once per running season (Dan, Dec 28): Nerf Jungle won BvT-TV 9 and beat two pro teams, then broke up on a roll that
    ignored results. They return with the same six, if all six are still free. Returns the six, or None."""
    if getattr(lg, "brought_back", False):
        return None
    lg.brought_back = True
    e = next((e for e in reversed(lg.log) if e["kind"] == "orgless-apart" and e["team"] == name and e["region"] == region
              and (e["year"], e["month"]) == (1, 3)), None)
    six = getattr(lg, "orgless_names_used", {}).get(region, {}).get(name, [])
    free = {p["handle"] for p in lg.free(region)}
    if e is None or len(six) != 6 or not set(six) <= free or any(t["name"] == name for t in lg.orgless[region]):
        return None
    at = {lg.players[h]["pos"]: h for h in six}
    if set(at) != set(POSITIONS):
        return None
    lg.orgless[region].append({"name": name, "region": region, "kind": "orgless", "coach": None,
                               "starters": {p: at[p] for p in POSITIONS}, "sub": None, "formed": (1, 2)})
    lg.log.remove(e)
    return six


def orgless_weekly(lg, month, week_no):
    """After each BvT-TV week (Dan, Dec 28: it has to be logical). A struggling player is dropped 18.6% (worst first, one a
    week per team); one who shines on a team that went out first round two weeks running leaves 6.4%. Once in a blue moon
    a player leaves or a team splits (0.01% each) for personal reasons. Teams refill; floor 3."""
    from .league import ORGLESS_MIN
    for region in REGIONS:
        r = rng(lg.year, week_no, "orgless-week", region)
        for t in list(lg.orgless[region]):
            if r.random() < MOON_TEAM:
                drop_orgless(lg, t, month, "Split up over a falling-out between the players")
                continue
            form, out = recent_form(lg, t), out_early_twice(lg, t)
            for h in sorted(form, key=lambda h: (form[h], h)):
                if form[h] < STRUGGLING and r.random() < ORGLESS_DROP:
                    leave_orgless(lg, t, h, month, f"Dropped after averaging {form[h]:.1f} over the last "
                                                   f"{min(FORM_GAMES, sum(g['team'] == t['name'] and g['handle'] == h for g in lg.scores.bvt))} games")
                    break
            for h in [h for h in lg.roster(t) if form.get(h, 0.0) >= SHINING and out]:
                if r.random() < ORGLESS_BETTER:
                    leave_orgless(lg, t, h, month, f"Left to find a better team after averaging {form[h]:.1f} on a losing one")
            for h in lg.roster(t):
                if r.random() < MOON_PLAYER:
                    leave_orgless(lg, t, h, month, personal(lg, t, h, r))
        while len(lg.orgless[region]) < ORGLESS_MIN:
            lg.form_orgless(region, month, r)


def personal(lg, team, handle, r):
    return r.choice(FALLING_OUT).format(mate=r.choice([h for h in lg.roster(team) if h != handle] or ["the coach"]))


# ---------------- after each event ----------------
def bottom_two(season, region):
    order, _ = season.standings(region)
    return {t["name"] for t in order[-2:]}


def bottom_two_twice(lg, season, region, month):
    """Orgs in the bottom two after this regional event and after the one before it, last place first. The first event of
    a year has none before it, so nobody."""
    before = [e["month"] for e in lg.history if e["year"] == lg.year and e.get("region") == region and e["month"] < month]
    if not before:
        return []
    then = {t["name"] for t in season.standings(region, (1, max(before)))[0][-2:]}
    return [t for t in reversed(season.standings(region)[0][-2:]) if t["name"] in then]


def fix_may(lg):
    """Once per running season (Dan, Dec 29), for year1h's May: a team that lost fewer than 3 players gets its name back,
    Team Sign Us (3-3, a final) comes back with its six, and Hanil Rampage keep Jeongwoo (Plum returns to Cowboys).
    Returns what changed, in words."""
    if getattr(lg, "may_fixed", False):
        return []
    lg.may_fixed, said = True, []
    may = lambda e: (e["year"], e["month"]) == (1, 5)
    find = lambda kind, who, team: next((e for e in reversed(lg.log) if may(e) and (e["kind"], e["who"], e["team"]) == (kind, who, team)), None)

    # 1. Jeongwoo for Plum never happened
    cut, got = find("release", "Jeongwoo", "Hanil Rampage"), find("sign", "Plum", "Hanil Rampage")
    left = find("orgless-leave", "Plum", "Cowboys")
    hanil = next((t for t in lg.teams["Korea"] if t["name"] == "Hanil Rampage"), None)
    cow = next((t for t in lg.orgless["Korea"] if t["name"] == "Cowboys"), None)
    if cut and got and left and cow and hanil["starters"].get("Jungle") == "Plum" \
            and "Jeongwoo" in {p["handle"] for p in lg.free("Korea")} | {cow["starters"].get("Jungle")}:
        new = cow["starters"].get("Jungle")
        hanil["starters"]["Jungle"], cow["starters"]["Jungle"] = "Jeongwoo", "Plum"
        hanil["benched"] = None
        a, b = lg.players["Jeongwoo"], lg.players["Plum"]
        a["contract_years"], a["pro_roster_this_year"] = contract_years(a["overall"]), True
        b["contract_years"], b["pro_roster_this_year"], b["showcase"] = 0, False, {"orgless_win": True}
        gone = [cut, got, left, find("orgless-join", new, "Cowboys")]
        lg.log[:] = [e for e in lg.log if not any(e is g for g in gone)]
        said.append(f"Jeongwoo is back on Hanil Rampage, Plum is back on Cowboys"
                    + ("" if new in (None, "Jeongwoo") else f" ({new} is a free agent again)"))

    # 2. a new name takes 3 lost players
    for e in [e for e in lg.log if e["kind"] == "orgless-rename" and may(e)]:
        old, new, region = e["who"], e["team"], e["region"]
        t = next((t for t in lg.orgless[region] if t["name"] == new), None)
        joined = [x for x in lg.log if x["kind"] == "orgless-join" and may(x) and x["team"] == new and x["who"] in lg.roster(t or {"starters": {}})]
        if t is None or len(joined) >= RENAME_LOST or any(o["name"] == old for o in lg.orgless[region]):
            continue
        for x in lg.log[next(i for i, x in enumerate(lg.log) if x is e) + 1:]:
            if x["region"] == region:
                x["team"], x["who"] = (old if x["team"] == new else x["team"]), (old if x["who"] == new else x["who"])
        lg.log[:] = [x for x in lg.log if x is not e]
        t["name"] = old
        getattr(lg, "orgless_names_used", {}).get(region, {}).pop(new, None)
        said.append(f"{new} are {old} again")

    # 3. Team Sign Us
    name, region = "Team Sign Us", "China"
    e = find("orgless-apart", name, name)
    six = getattr(lg, "orgless_names_used", {}).get(region, {}).get(name, [])
    at = {lg.players[h]["pos"]: h for h in six}
    pro = lg.on_pro_roster(region)
    if e and set(at) == set(POSITIONS) and not set(six) & pro and not any(t["name"] == name for t in lg.orgless[region]):
        lost = []                                            # a new team that took some of them picks again
        for t in lg.orgless[region]:
            for pos, h in list(t["starters"].items()):
                if h in six:
                    t["starters"][pos] = None
                    if t not in lost:
                        lost.append(t)
        lg.orgless[region].append({"name": name, "region": region, "kind": "orgless", "coach": None,
                                   "starters": {p: at[p] for p in POSITIONS}, "sub": None, "formed": (1, 2)})
        lg.log[:] = [x for x in lg.log if x is not e]
        for t in lost:
            lg.fill_orgless(t, region, rng(lg.year, 5, "team-sign-us-back", t["name"]), when=5)
            for x in lg.log:
                if x["kind"] == "orgless" and may(x) and x["team"] == t["name"]:
                    x["players"] = lg.roster(t)
        said.append(f"Team Sign Us are back together: {', '.join(lg.roster(lg.orgless[region][-1]))}"
                    + (f" ({', '.join(t['name'] for t in lost)} picked new players)" if lost else ""))
    lg.remember_names("China")
    return said


def orgless_buyout(lg, season, month, ev):
    """Dan, Dec 27: an org in the bottom two after two events in a row has a 28.6% chance to drop its whole roster and sign
    the orgless team that made the top 4 at the second one. Never off one bad result; once a year per org. The org keeps
    its name, coach and points; the released players are free agents. Returns [(org name, orgless name)]."""
    region, out = ev["region"], []
    for team in bottom_two_twice(lg, season, region, month):
        if team.get("buyout_year") == lg.year:
            continue
        up = sorted((o for o in lg.orgless[region] if ev["placements"].get(o["name"]) in BUYOUT_PLACES),
                    key=lambda o: BUYOUT_PLACES.index(ev["placements"][o["name"]]))
        if not up or rng(lg.year, month, "orgless-buyout", team["name"]).random() >= BUYOUT:
            continue
        org, old = up[0], lg.roster(team)
        for h in old:
            release(lg, team, h, month, f"Released: {team['name']} signed {org['name']}")
        for p in lg.players.values():                    # a player away on a break has no team to come back to
            if p.get("hiatus_team") == team["name"]:
                p.pop("hiatus_team")
        lg.remember_names(region)
        lg.orgless[region].remove(org)
        team["starters"], team["sub"], team["standins"] = dict(org["starters"]), None, {}
        team["buyout_year"] = lg.year
        six = lg.roster(team)
        for h in six:
            p = lg.players[h]
            p["contract_years"], p["pro_roster_this_year"], p["showcase"] = contract_years(p["overall"]), True, {}
        lg.pending_orgs = [q for q in getattr(lg, "pending_orgs", [])
                           if len(set(q["players"].values()) & set(six)) < OLD_MEMBERS]
        lg.note(month, region, "buyout", org["name"], team["name"],
                f"{org['name']} finished {ev['placements'][org['name']]} at {ev['event']}")
        lg.log[-1].update(players=six, released=old)
        out.append((team["name"], org["name"]))
    return out


def event_form(lg, scores, region, event, month=None):
    """(handle, team) -> average game score at one regional event."""
    t = {}
    for g in scores.event_games(event, region):
        if month is None or g["month"] == month:
            t.setdefault((g["handle"], g["team"]), []).append(g["score"])
    return {k: sum(x) / len(x) for k, x in t.items()}


def struggling_moves(lg, season, scores, month, event_name_by_region, skip=(), placements=None):
    """After each regional event (Dan, Dec 28: results, not a flat roll). A starter who averaged under 35 there is swapped
    out 26.4%, or 52.8% if he also did at the event before; worst first, one a team. Never on a team that made the top 4.
    The new player may be rated up to 5 lower. Bottom-two teams sign an orgless standout 12.5%, only over a starter he
    outscored. Once in a blue moon (0.01%) a pro walks out for personal reasons."""
    for region in REGIONS:
        ev = event_name_by_region.get(region)
        if not ev:
            continue
        r = rng(lg.year, month, "struggle", region)
        bottom, now = bottom_two(season, region), event_form(lg, scores, region, ev, month)
        prev = [e for e in lg.history if e["year"] == lg.year and e.get("region") == region and e["month"] < month]
        before = event_form(lg, scores, region, prev[-1]["event"], prev[-1]["month"]) if prev else {}
        before = {h: s for (h, _), s in before.items()}
        for t in lg.teams[region]:
            if t["name"] in skip:                        # it just signed a whole new team
                continue
            t["benched"] = None                          # another event is over: a benched player can win his spot back
            form = {h: now[(h, t["name"])] for h in t["starters"].values() if h and (h, t["name"]) in now}
            top4 = (placements or {}).get(region, {}).get(t["name"]) in BUYOUT_PLACES
            for h in [] if top4 else sorted(form, key=lambda h: (form[h], h)):
                twice = before.get(h, 100.0) < STRUGGLING
                if form[h] >= STRUGGLING or r.random() >= (SWAP_TWICE if twice else SWAP_ONCE):
                    continue
                slot = next(p for p, x in t["starters"].items() if x == h)
                if prospect(lg.players[h]) and roster_size(lg, t) >= MAX_ROSTER:
                    continue                             # not a top-4 team: it would have to cut him, so he stays
                low = lg.players[h]["overall"] - FORM_GAP
                if not any(p["overall"] > low for p in candidates(lg, region, lg.players[h]["pos"])):
                    continue
                why = f"averaged {form[h]:.1f} at {ev}" + (f" and {before[h]:.1f} at {prev[-1]['event']}" if twice else "")
                swap_out(lg, t, h, month, f"Struggling: {why}")
                t["benched"] = h
                sign(lg, t, slot, r, month, f"Replaces {h}, who {why}", better_than=low, not_him=h)
                break
            else:
                if t["name"] in bottom and not top4 and r.random() < STANDOUT:
                    sign_standout(lg, t, region, ev, now, month)
            for h in [h for h in t["starters"].values() if h]:
                if r.random() < MOON_PRO:
                    release(lg, t, h, month, personal(lg, t, h, r))


def sign_standout(lg, t, region, ev, form, month):
    """The best orgless player of the event who outscored this team's starter there. Only a contending team, top 4 there,
    would move a prospect aside to win now (Dan, Dec 29), and those teams don't come here."""
    org = {o["name"] for o in lg.orgless[region]}
    for (h, _), s in sorted(((k, s) for k, s in form.items() if k[1] in org), key=lambda x: (-x[1], x[0])):
        p = lg.players[h]
        st = t["starters"].get(p["pos"])
        his = form.get((st, t["name"]))
        if orgless_of(lg, h) and st and his is not None and s > his and not prospect(lg.players[st]) and \
                p["overall"] > lg.players[st]["overall"] - FORM_GAP:
            swap_out(lg, t, st, month, f"Outplayed by an orgless standout at {ev} ({his:.1f} to {s:.1f})")
            t["benched"] = st
            place(lg, t, h, p["pos"], month, f"Orgless standout: averaged {s:.1f} at {ev}")
            return


def seventh_player(lg, month, holdouts):
    """Post-Masters window: a team carrying 6 signs a 7th 37.2% of the time (at its lowest-rated starter's
    position, flagged reading), then the lineup rule runs."""
    for region in REGIONS:
        r = rng(lg.year, month, "seventh", region)
        order = list(lg.teams[region])
        r.shuffle(order)                                # teams pick in a random order each window
        for t in order:
            if roster_size(lg, t) == MIN_ROSTER and r.random() < SEVENTH:
                weakest = min((h for h in t["starters"].values() if h), key=lambda h: lg.players[h]["overall"])
                sign(lg, t, lg.players[weakest]["pos"], r, month, "Post-Masters window: 7th player", holdouts)


def roll_holdouts(lg, month):
    hold = set()
    for region in REGIONS:
        r = rng(lg.year, month, "holdouts", region)
        for p in sorted(lg.unsigned(region), key=lambda p: p["handle"]):
            if HOLDOUT_RANGE[0] <= p["overall"] < HOLDOUT_RANGE[1] and r.random() < HOLDOUT:
                hold.add(p["handle"])
    return hold


def end_window(lg):
    for p in lg.players.values():
        p["showcase"] = {}


# ---------------- hiatuses ----------------
def hiatus_monthly(lg, month):
    """Each player on a pro or orgless roster: 0.05% a month to step away for 1-4 months (even odds). Returning
    players come back; a break past 3 months loses the spot (the stand-in keeps it; he returns as the Sub, or is
    released if the roster is full)."""
    from .comfort import decay
    r = rng(lg.year, month, "hiatus")
    returning = []
    for h, p in sorted(lg.players.items()):
        if p.get("hiatus_months_left"):
            p["hiatus_months_left"] -= 1
            p["hiatus_away"] = p.get("hiatus_away", 0) + 1
            if p["hiatus_months_left"] == 0:
                returning.append(h)
    for h in returning:
        p = lg.players[h]
        away = p.pop("hiatus_away", 1)
        decay(p, set(), months=away)                       # comfort rust: 1 per month away, same floors
        t = p.pop("hiatus_team", None)
        team = next((x for x in lg.teams[p["region"]] if x["name"] == t), None) if t else None
        if team is None:
            lg.note(month, p["region"], "hiatus-return", h, None, f"Back after {away} months, now a free agent")
            continue
        pos = p["pos"]
        stand = (team.get("standins") or {}).pop(pos, None)
        if away <= HIATUS_KEEP:
            cur = team["starters"].get(pos)
            team["starters"][pos] = h
            if cur and cur != h:
                if team.get("sub") is None:
                    team["sub"] = cur
                else:
                    release(lg, team, cur, month, "Stand-in released: starter back from hiatus")
            lg.note(month, p["region"], "hiatus-return", h, team["name"], f"Back after {away} months, starting")
        else:
            if team.get("sub") is None:
                team["sub"] = h
                lg.note(month, p["region"], "hiatus-return", h, team["name"], f"Back after {away} months, now the Sub")
            else:
                lg.note(month, p["region"], "hiatus-return", h, team["name"],
                        f"Back after {away} months; released (roster full)")
                p["contract_years"] = 0
    for region in REGIONS:
        for t in lg.teams[region] + lg.orgless[region]:
            for h in list(lg.roster(t)):
                if r.random() < HIATUS_MONTHLY:
                    p = lg.players[h]
                    months = r.choice(HIATUS_MONTHS)
                    p["hiatus_months_left"] = months
                    if t["kind"] == "orgless":
                        leave_orgless(lg, t, h, month, f"Stepped away for {months} months")
                    else:
                        p["hiatus_team"] = t["name"]
                        if t.get("sub") == h:
                            t["sub"] = None
                        for pos, x in t["starters"].items():
                            if x == h:
                                t["starters"][pos] = None
                        lg.note(month, region, "hiatus", h, t["name"], f"Stepped away for {months} months")


# ---------------- coaches ----------------
def hire_coach(lg, team, r, month, reason, interim=False):
    """The coach shortlist: the 5 best available coaches in the region, weighted like players."""
    used = {t["coach"] for reg in REGIONS for t in lg.teams[reg] if t.get("coach")}
    pool = sorted((c for h, c in lg.coaches.items() if h not in used and not c.get("retired")
                   and c.get("region", team["region"]) == team["region"]),
                  key=lambda c: (-c["overall"], c["handle"]))
    if not pool:
        return None
    short = pool[:SHORTLIST]
    pick = r.choices(short, weights=SHORT_W[:len(short)])[0]
    team["coach"] = pick["handle"]
    pick["contract_years"] = coach_contract_years(pick["overall"])
    pick["interim"] = interim
    lg.note(month, team["region"], "coach-hire", pick["handle"], team["name"], reason)
    return pick["handle"]


def expected_ranks(lg, scores, region):
    """Region rank of each team's average starter rating so far, weighted by games played (player-games)."""
    tot = {}
    for g in scores.games:
        if g["region"] == region or any(g["team"] == t["name"] for t in lg.teams[region]):
            if any(g["team"] == t["name"] for t in lg.teams[region]):
                s, n = tot.get(g["team"], (0.0, 0))
                tot[g["team"]] = (s + lg.players[g["handle"]]["overall"], n + 1)
    avg = {t["name"]: (tot[t["name"]][0] / tot[t["name"]][1] if t["name"] in tot else
                       sum(lg.players[h]["overall"] for h in t["starters"].values() if h) / 6.0)
           for t in lg.teams[region]}
    order = sorted(avg, key=lambda n: -avg[n])
    return {n: i + 1 for i, n in enumerate(order)}


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def midseason_firing(lg, season, scores, month):
    """After Summer Masters: a bottom-two team sitting 3+ places below its expected rank fires its coach 14.7%; an
    interim coach from the pool finishes the year."""
    for region in REGIONS:
        r = rng(lg.year, month, "coach-fire-mid", region)
        order, _ = season.standings(region)
        place = {t["name"]: i + 1 for i, t in enumerate(order)}
        exp = expected_ranks(lg, scores, region)
        for t in order[-2:]:
            if place[t["name"]] - exp[t["name"]] >= 3 and r.random() < COACH_FIRE_MID:
                old = t["coach"]
                if old:
                    lg.coaches[old]["contract_years"] = 0
                t["coach"] = None
                lg.note(month, region, "coach-fire", old, t["name"],
                        f"Fired mid-season: {ordinal(place[t['name']])}, roster expected {ordinal(exp[t['name']])}")
                hire_coach(lg, t, r, month, "Interim coach for the rest of the year", interim=True)
