"""Phase 6c-3 (light version, Dan Dec 10): escapes are only Escape-tagged abilities (plus, Dan Dec 16, exit defence:
Self-defence or Peel abilities used on the way out) and are kept for escaping;
the rest fires when ready; ultimates wait for 2+ enemies or a kill."""
import sys
sys.path.insert(0, "tools")
from fightlab import fight
from o2.kits import JOBS

SIX = ["Warden", "Firefighter", "Captain", "Diplomat", "Sunshine", "Peace"]


def _logs(n=8):
    return [fight(SIX, SIX, seed=s, opener=None, formation=True, secs=40)[1] for s in range(n)]


def test_every_test_ability_has_a_primary_tag():
    from o2.kits import KITS
    for h, kit in KITS.items():
        for a in kit:
            prim, secs = JOBS[h][a["name"]]
            assert prim and isinstance(secs, tuple), (h, a["name"])


def test_escapes_use_only_escape_tagged_abilities():
    """Getting out uses Escape-tagged abilities, Blink, or (Dan, Dec 16: exit defence) a Self-defence or Peel
    ability on the nearest enemy Hero first."""
    tagged = {a for h in JOBS for a, (p, s) in JOBS[h].items() if p == "Escape" or "Escape" in s}
    defence = {a for h in JOBS for a, (p, s) in JOBS[h].items()
               if a not in tagged and ("Self-defence" in (p,) + tuple(s) or "Peel" in (p,) + tuple(s))}
    used = [e["using"] for w in _logs() for e in w.log if e["e"] in ("escape", "get_out") and e["using"] != "walk"]
    assert all(u in tagged or u in defence or u == "Blink" for u in used), used


def test_skarn_inkjet_is_kept_for_escaping():
    jobs = [e["job"] for w in _logs() for e in w.log if e["e"] == "job" and e["ability"] == "Skarn Inkjet"]
    assert jobs.count("Escape") >= jobs.count("misused"), jobs
    assert "ready" not in jobs




def test_engage_escapes_are_kept_unless_clearly_winning():
    """Engine step 1 (Dan, Dec 17): an Engage that is also tagged Escape is spent engaging only in a called fight
    at a strength ratio of 1.3+ with the Hero above 50% health; otherwise it is kept for escaping."""
    from types import SimpleNamespace as NS
    from o2 import jobs
    J = [c for c in vars(jobs).values() if isinstance(c, type) and hasattr(c, "_engage_worth_escape")][0]
    ok = lambda hp, f: J._engage_worth_escape(None, NS(hp=hp, max_hp=100.0), f)
    assert ok(80, {"call": "fight", "ratio": 1.3})
    assert not ok(80, {"call": "fight", "ratio": 1.29})         # a normal 1.1 fight is not enough
    assert not ok(50, {"call": "fight", "ratio": 2.0})          # at half health it is kept
    assert not ok(80, {"call": "retreat", "ratio": 2.0}) and not ok(80, None)
    engage_escapes = {a for h in JOBS for a, (p, s) in JOBS[h].items() if p == "Engage" and "Escape" in s}
    assert {"Soulrend", "Gloaming", "Flash Draw", "Change of Scenery", "Stumble Sway", "Rising Palm"} <= engage_escapes


def test_lock_downs_wait_for_a_teammate_in_reach():
    """Engine step 2 (Dan, Dec 17): a non-ultimate Lock-down is used on his own initiative only when another living
    teammate Hero is within his attack range + 3 m of the target."""
    from types import SimpleNamespace as NS
    from o2 import jobs
    J = [c for c in vars(jobs).values() if isinstance(c, type) and hasattr(c, "_follow_up_near")][0]
    me = NS(pos=(0.0, 0.0), range=3.0, alive=True)
    v = NS(pos=(10.0, 0.0))
    near = NS(pos=(16.0, 0.0), range=3.0, alive=True)            # 6 m from the target: 3 m range + 3 m
    far = NS(pos=(16.5, 0.0), range=3.0, alive=True)
    dead = NS(pos=(10.0, 1.0), range=3.0, alive=False)
    assert J._follow_up_near(me, v, [me, near])
    assert not J._follow_up_near(me, v, [me, far])                # out of reach
    assert not J._follow_up_near(me, v, [me, dead])               # dead teammates don't count
    assert not J._follow_up_near(NS(pos=(10.0, 0.5), range=3.0, alive=True), v, [])   # alone
    assert jobs.STEP2 and jobs.FOLLOW_REACH == 3.0
    group_a = {a for h in JOBS for a, (p, s) in JOBS[h].items() if p == "Lock-down"}
    assert {"Hogtie", "Vow Bind", "Thunderclap", "Binding Curse", "Still Point"} <= group_a
