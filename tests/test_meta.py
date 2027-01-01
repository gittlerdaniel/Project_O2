"""Dan, Dec 25: every team has its own sense of the meta; pro results nudge it; picks weigh rating, comp and comfort;
nobody has a signature he can't play."""
import statistics
from collections import Counter

from o2 import meta
from o2.drafter import fits
from o2.league import setup_year0
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory
from tools.o2_season import refresh_signatures


def season(weeks):
    y = Year(setup_year0(), load_truth(), fake_factory)
    for _ in range(weeks):
        y.run_step()
    return y


def test_teams_keep_their_own_meta_all_year():
    y = season(12)
    reads = [y.read_for(t) for t in y.all_teams()]
    hs = [h for h in y.truth if h not in y.live["locked"]]      # the Spring drop is out until May
    top = [set(sorted(hs, key=lambda h: -r.rating(h))[:6]) for r in reads]
    shared = statistics.mean(len(a & b) for i, a in enumerate(top) for b in top[i + 1:])
    assert 2.0 < shared < 4.2                                  # a general sense of what's strong, not one list
    best = Counter(max(hs, key=lambda h: r.rating(h)) for r in reads)
    assert len(best) >= 3
    seen = Counter(h for g in y.records for h in [x[1] for x in g["draft"]["picks"]] + [x[1] for x in g["draft"]["bans"]])
    assert set(seen) == set(hs) and min(seen.values()) >= 0.01 * len(y.records)


def test_play_style_follows_the_coach():
    early = next(c for c in map(str, range(99)) if meta.style({"coach": c}) == "early")
    late = next(c for c in map(str, range(99)) if meta.style({"coach": c}) == "late")
    a = meta.own_view({"name": "T", "coach": early}, ["Allegro", "Seira"], lambda h: "1")
    b = meta.own_view({"name": "T", "coach": late}, ["Allegro", "Seira"], lambda h: "1")
    assert a["Allegro"] - b["Allegro"] == 2 * meta.STYLE and b["Seira"] - a["Seira"] == 2 * meta.STYLE


def test_a_patch_makes_teams_think_again_about_the_changed_heroes_only():
    y = season(4)
    y.patches = {"1.1": (dict(y.truth), ["Vaelos"])}
    team = y.all_teams()[0]
    before = dict(y.read_for(team).own)
    for _ in range(4):
        y.run_step()
    y.run_step()                                               # March: patch 1.1
    after = y.read_for(team).own
    assert after["Vaelos"] != before["Vaelos"] and after["Mara"] == before["Mara"]


def test_pro_results_nudge_and_never_decide():
    s = meta.pro_shift({"Vaelos": [193, 70], "Bluffstone": [1, 1], "Qadir": [66, 41], "Mara": [6, 0]})
    assert -meta.PRO_CAP <= s["Vaelos"] < -2.0 and 2.4 < s["Qadir"] < 4.8
    assert s["Bluffstone"] == s["Mara"] == 0.0         # Dan, Dec 25: 0-6 isn't enough to tell you anything
    assert meta.pro_shift({"X": [900, 0]})["X"] == -meta.PRO_CAP
    y = season(6)
    n = sum(st["games"] for st in y.steps[-meta.PRO_WEEKS:])
    assert sum(g for g, _ in y.pro_record().values()) == 12 * n and sum(w for _, w in y.pro_record().values()) == 6 * n


def test_two_bad_months_make_teams_pass_and_teams_differ():
    """Dan, Dec 25: a Hero rated strong whose results stay poor is slowly passed on, more by some teams than others."""
    record = {"Nia": [90, 34], "Rev": [60, 30], "Mara": [60, 30]}
    lost, won = {"Nia": [10, 2]}, {"Nia": [10, 7]}
    keen, stubborn = meta.pro_shift(record, lost, 1.6)["Nia"], meta.pro_shift(record, won, 0.4)["Nia"]
    assert keen == -meta.PRO_CAP and -1.5 < stubborn < 0
    shift = {}
    for week in range(8):
        shift = meta.pro_step(shift, {"Nia": keen})
        assert abs(shift["Nia"]) <= meta.PRO_STEP * (week + 1) + 1e-9
    assert abs(shift["Nia"] - keen) < 1e-9
    assert meta.pro_step(shift, {}, {"Nia"})["Nia"] == 0.0      # a patch to her wipes the slate
    y = season(4)
    assert len({meta.listen(t) for t in y.all_teams()}) > 8


def test_comp_fit():
    ad = {"Tank": "Grimstag", "ADC": "Zhari"}                  # both AD, both early
    rhomir, vaelos = meta.comp_fit("Rhomir", "SDC", ad), meta.comp_fit("Vaelos", "SDC", ad)
    assert rhomir > vaelos > 0                                  # SD is wanted either way; the early Hero fits better
    assert meta.comp_fit("Uma", "Flex", {"Tank": "Rev"}) > meta.comp_fit("Uma", "Flex", {"Tank": "Rev", "Jungle": "Yago"})
    assert meta.comp_fit("Uma", "Tank", {}) == 0.0
    for h in meta.heroes():
        for m in ({"Tank": "Uma"}, {"Tank": "Rev", "SDC": "Vaelos"}, ad):
            assert abs(meta.comp_fit(h, "Flex", m)) <= 2.01


def test_coaches_differ_on_signatures_and_nobody_is_all_meta_or_all_comfort():
    """Dan, Dec 29: no expected share. It varies a lot by team and falls as the roster grows, so this only checks that "play
    your best Hero" coaches pick open signatures more than "meta first" coaches, and that the average isn't extreme."""
    y = season(8)
    sig = {h: p.get("signature") for h, p in y.league.players.items()}
    team = {t["name"]: [y.read_for(t).trust, 0, 0] for t in y.all_teams()}    # trust, played, passed
    for g in y.records:
        d, taken = g["draft"], {h for _, h in g["draft"]["bans"]}
        who = {}
        for s, side in (("B", "A"), ("R", "B")):
            for (h, _, _), handle in zip(g["job"]["roster"][side][0], g["lineups"][s]):
                who[s, h] = handle
        for s, h, p in d["picks"]:
            x = sig[who[s, h]]
            row = team.setdefault(g["blue"] if s == "B" else g["red"], [None, 0, 0])
            if h == x:
                row[1] += 1
            elif x and x not in taken and fits(x, p):
                row[2] += 1
            taken.add(h)
    share = lambda ts: sum(t[1] for t in ts) / sum(t[1] + t[2] for t in ts)
    ts = sorted(t for t in team.values() if t[0] is not None and t[1] + t[2])    # not the teams that broke up
    third = len(ts) // 3
    assert share(ts[-third:]) > share(ts[:third])
    assert 0.15 < share(ts) < 0.65


def test_everyone_can_play_his_signature_and_a_running_season_is_fixed_once():
    y = Year(setup_year0(), load_truth(), fake_factory)
    ps = [p for p in y.league.players.values() if p.get("signature")]
    assert all(fits(p["signature"], p["pos"]) and p["signature"] in p["pool"] for p in ps)
    assert all(fits(h, p["pos"]) for p in ps for h in p["pool"]) and min(len(p["pool"]) for p in ps) >= 3
    n = Counter(p["signature"] for p in ps)
    assert n["Miyabi"] >= 6 and n["Yago"] >= 6
    assert not refresh_signatures(y)                           # already done
    p = next(p for p in ps if p["pos"] == "Tank")
    p["signature"], p["pool"]["Miyabi"] = "Miyabi", 100
    del y.league.signatures_fixed                              # a season saved before the fix
    assert any(m[0] == p["handle"] for m in refresh_signatures(y)) and fits(p["signature"], "Tank")
    y.run_step()


def test_a_season_saved_before_this_plays_on():
    y = season(1)
    for r in y.reads.values():
        del r.own, r.pro, r.trust
    y.__dict__.pop("changed_step", None)
    y.run_step()
    assert y.read_for(y.all_teams()[0]).own


def test_patch_day_guesses_are_better_from_better_drafters():
    """Dan, Dec 28 (1.2): a poor drafter misses a new Hero by about 6 points, a great one by about 1."""
    def misses(drafting, new=True):
        return [abs(meta.patch_guess(f"T{i}", drafting, "Hildy", 54.0, "1-1.2", new) - 54.0) for i in range(400)]
    mean = lambda x: sum(x) / len(x)
    poor, avg, great = (mean(misses(d)) for d in (40, 64, 95))
    assert 4.0 < poor < 6.0 and 1.5 < avg < 2.5 and 0.6 < great < 1.0
    assert max(misses(40)) <= 7.2 and max(misses(95)) <= 1.2
    assert abs(mean(misses(64, False)) - avg / 2) < 0.1                       # a changed Hero: half of it
    signs = [meta.patch_guess(f"T{i}", 64, "Hildy", 54.0, "1-1.2", True) > 54.0 for i in range(400)]
    assert 150 < sum(signs) < 250                                             # too high as often as too low


def test_results_are_judged_against_what_the_team_expects():
    """Dan, Dec 30 (1.3): the test batch is the undercurrent; results nudge from there."""
    rec = {"Nia": [194, 97], "Ivar": [97, 59], "Uma": [194, 97]}
    base = {"Nia": 55.8, "Ivar": 47.0, "Uma": 50.0}
    old, new = meta.pro_shift(rec), meta.pro_shift(rec, base=base)
    assert old["Nia"] == 0.0 and -2.5 < new["Nia"] < -1.0          # rated high, wins half: a letdown
    assert new["Ivar"] > old["Ivar"] > 0 and new["Uma"] == 0.0
