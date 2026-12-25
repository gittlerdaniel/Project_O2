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
    hs = list(y.truth)
    top = [set(sorted(hs, key=lambda h: -r.rating(h))[:6]) for r in reads]
    shared = statistics.mean(len(a & b) for i, a in enumerate(top) for b in top[i + 1:])
    assert 2.0 < shared < 4.2                                  # a general sense of what's strong, not one list
    best = Counter(max(hs, key=lambda h: r.rating(h)) for r in reads)
    assert len(best) >= 3
    seen = Counter(h for g in y.records for h in [x[1] for x in g["draft"]["picks"]] + [x[1] for x in g["draft"]["bans"]])
    assert set(seen) == set(hs) and min(seen.values()) >= 0.03 * len(y.records)      # Miyabi and Yago included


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
    s = meta.pro_shift({"Vaelos": [193, 70], "Bluffstone": [1, 1], "Qadir": [66, 41], "X": [900, 0]})
    assert -1.5 <= s["Vaelos"] < -1.0 and abs(s["Bluffstone"]) < 0.2 and 0.8 < s["Qadir"] < 1.2 and s["X"] == -1.5
    y = season(6)
    n = sum(st["games"] for st in y.steps[-meta.PRO_WEEKS:])
    assert sum(g for g, _ in y.pro_record().values()) == 12 * n and sum(w for _, w in y.pro_record().values()) == 6 * n


def test_comp_fit():
    ad = {"Tank": "Grimstag", "ADC": "Zhari"}                  # both AD, both early
    rhomir, vaelos = meta.comp_fit("Rhomir", "SDC", ad), meta.comp_fit("Vaelos", "SDC", ad)
    assert rhomir > vaelos > 0                                  # SD is wanted either way; the early Hero fits better
    assert meta.comp_fit("Uma", "Flex", {"Tank": "Rev"}) > meta.comp_fit("Uma", "Flex", {"Tank": "Rev", "Jungle": "Yago"})
    assert meta.comp_fit("Uma", "Tank", {}) == 0.0
    for h in meta.heroes():
        for m in ({"Tank": "Uma"}, {"Tank": "Rev", "SDC": "Vaelos"}, ad):
            assert abs(meta.comp_fit(h, "Flex", m)) <= 2.01


def test_an_open_signature_is_played_about_two_times_in_five():
    y = season(8)
    sig = {h: p.get("signature") for h, p in y.league.players.items()}
    played = passed = 0
    for g in y.records:
        d, taken = g["draft"], {h for _, h in g["draft"]["bans"]}
        who = {}
        for s, side in (("B", "A"), ("R", "B")):
            for (h, _, _), handle in zip(g["job"]["roster"][side][0], g["lineups"][s]):
                who[s, h] = handle
        for s, h, p in d["picks"]:
            x = sig[who[s, h]]
            if h == x:
                played += 1
            elif x and x not in taken and fits(x, p):
                passed += 1
            taken.add(h)
    assert 0.33 < played / (played + passed) < 0.47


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
