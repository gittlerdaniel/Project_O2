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
    """Dan, Dec 10: a laner whose lane is lost for now (the enemies there would fight it) plays near its own
    structure. In the unswapped game, Manzo + Cyrus against Okafor + Zofia killed Okafor and Zofia 24 times in
    10 minutes without this; it must at least cut that by a third."""
    import o2.brain as B
    from phase6a import run_laning

    def deaths():
        w, b, x = run_laning(0, minutes=10, jungle=True)
        return sum(1 for e in w.log if e["e"] == "hero_death" and e["name"] in ("Okafor", "Zofia"))
    on = deaths()
    keep = B.LOSING_AT
    B.LOSING_AT = 99.0
    try:
        off = deaths()
    finally:
        B.LOSING_AT = keep
    assert on <= off * 2 / 3, (on, off)
