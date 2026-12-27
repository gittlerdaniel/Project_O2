"""Dan, Dec 27: two squads never share an orgless name. Passionfruit had renamed itself Nightmare on Main Street a month
after another squad dropped that name. A used name comes back only with two or more of its old six."""
import random

from o2 import rosters as ro
from o2.league import ORGLESS_NAMES, setup_year0
from o2.season import REGIONS
from o2.year import Year, load_truth
from tests.fake_engine import fake_factory


def six(lg, t):
    return [h for h in t["starters"].values() if h]


def test_a_used_name_needs_two_of_its_old_six():
    lg = setup_year0()
    t = lg.orgless["Americas"][0]
    old, had = t["name"], six(lg, t)
    ro.drop_orgless(lg, t, 1, "test")
    r = random.Random(1)
    lg.orgless_names_used["Americas"] = {n: ["nobody"] for n in ORGLESS_NAMES["Americas"]}
    lg.orgless_names_used["Americas"][old] = had
    assert {lg.free_orgless_name("Americas", r, had[:2]) for _ in range(20)} == {old}
    lg.orgless_names_used["Americas"].pop(fresh := next(n for n in ORGLESS_NAMES["Americas"]
                                                        if n != old and n not in {x["name"] for x in lg.orgless["Americas"]}))
    assert {lg.free_orgless_name("Americas", r, had[:1]) for _ in range(20)} == {fresh}


def test_when_every_name_is_used_the_longest_unused_comes_back():
    lg = setup_year0()
    active = {t["name"] for t in lg.orgless["Korea"]}
    lg.orgless_names_used["Korea"] = {n: [] for n in reversed(ORGLESS_NAMES["Korea"])}
    want = next(n for n in reversed(ORGLESS_NAMES["Korea"]) if n not in active)
    assert lg.free_orgless_name("Korea", random.Random(1)) == want


def test_no_name_goes_to_a_new_squad_over_a_season():
    y = Year(setup_year0(), load_truth(), fake_factory)
    lg, last = y.league, {}
    for _ in range(16):
        y.run_step()
        for r in REGIONS:
            fresh = len(lg.orgless_names_used[r]) < len(ORGLESS_NAMES[r])
            for t in lg.orgless[r]:
                was = last.get(t["name"])
                if fresh and was and was[0] is not t:
                    assert len(set(six(lg, t)) & set(was[1])) >= 1, t["name"]     # two of them at the naming
        for r in REGIONS:
            for t in lg.orgless[r]:
                last[t["name"]] = (t, six(lg, t))


def test_a_running_season_gives_the_wrong_rename_back_once():
    y = Year(setup_year0(), load_truth(), fake_factory)
    lg = y.league
    a, b = lg.orgless["Americas"][:2]
    kept, taken = a["name"], b["name"]
    records = [{"blue": taken, "red": kept, "ctx": {"month": 1},
                "rows": [{"team": s, "handle": h} for s, t in (("A", b), ("B", a)) for h in six(lg, t)]}]
    ro.drop_orgless(lg, b, 1, "test")
    a["name"] = taken
    lg.note(2, "Americas", "orgless-rename", kept, taken, "Core of 3 renamed")
    lg.note(2, "Americas", "orgless-core", taken, taken, "Kept a core of 3, refilled")
    del lg.orgless_names_used                                        # a save from before the rule
    assert ro.fix_orgless_names(lg, records) == [(taken, kept)]
    assert a["name"] == kept and lg.log[-1]["team"] == kept
    assert {kept, taken} <= set(lg.orgless_names_used["Americas"])
    assert ro.fix_orgless_names(lg, records) == []


def test_a_running_season_keeps_a_fair_rename():
    lg = setup_year0()
    a = lg.orgless["Europe"][0]
    old = a["name"]
    a["name"] = next(n for n in ORGLESS_NAMES["Europe"] if n not in {t["name"] for t in lg.orgless["Europe"]})
    new = a["name"]
    lg.note(2, "Europe", "orgless-rename", old, new, "Core of 3 renamed")
    del lg.orgless_names_used
    assert ro.fix_orgless_names(lg, []) == [] and a["name"] == new
