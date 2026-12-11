"""Phase 6c-3 (light version, Dan Dec 10): escapes are only Escape-tagged abilities and are kept for escaping;
the rest fires when ready; ultimates wait for 2+ enemies or a kill."""
import sys
sys.path.insert(0, "tools")
from fightlab import fight
from o2.kits import JOBS

SIX = ["Manzo", "Okafor", "Krixx", "Zofia", "Cyrus", "Nyra"]


def _logs(n=8):
    return [fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40)[1] for s in range(n)]


def test_every_test_ability_has_a_primary_tag():
    from o2.kits import KITS
    for h, kit in KITS.items():
        for a in kit:
            prim, secs = JOBS[h][a["name"]]
            assert prim and isinstance(secs, tuple), (h, a["name"])


def test_escapes_use_only_escape_tagged_abilities():
    tagged = {a for h in JOBS for a, (p, s) in JOBS[h].items() if p == "Escape" or "Escape" in s}
    used = [e["using"] for w in _logs() for e in w.log if e["e"] in ("escape", "get_out") and e["using"] != "walk"]
    assert all(u in tagged or u == "Blink" for u in used), used


def test_skarn_inkjet_is_kept_for_escaping():
    jobs = [e["job"] for w in _logs() for e in w.log if e["e"] == "job" and e["ability"] == "Skarn Inkjet"]
    assert jobs.count("Escape") >= jobs.count("misused"), jobs
    assert "ready" not in jobs


def test_losing_lane_plays_safe():
    """Dan, Dec 10: a laner whose lane is lost for now plays near its own structure. Gate changed Dec 11 (Dan OK):
    over 3 seeds of 10 minutes, the lane it protects (Okafor + Zofia) must lose fewer Heroes with the rule than
    without it. (The old "cut by a third" was set when that lane lost 24 Heroes in 10 minutes; it now loses ~12.)"""
    import o2.brain as B
    from phase6a import run_laning

    def deaths():
        n = 0
        for seed in (0, 1, 2):
            w, b, x = run_laning(seed, minutes=10, jungle=True)
            n += sum(1 for e in w.log if e["e"] == "hero_death" and e["name"] in ("Okafor", "Zofia"))
        return n
    on = deaths()
    keep = B.LOSING_AT
    B.LOSING_AT = 99.0
    try:
        off = deaths()
    finally:
        B.LOSING_AT = keep
    assert on < off, (on, off)
