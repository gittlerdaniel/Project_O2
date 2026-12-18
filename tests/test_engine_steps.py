"""Engine steps 3-5 (Dan, Dec 18).
Step 3: a lock-down our side lands on an enemy Hero starts a fight on it at a strength ratio of 0.9+ (the normal start
line is ~1.1), and follow-up counts every lock kind (stun, root, knock-up, tether, fear, taunt, leash; not silence).
Step 4: aimed abilities lead the target (where it will be after the cast time and travel time, going the way it moved
last tick), within range; a Hero aims with 50% (Aim 45) to 100% (Aim 98) of that lead.
Step 5: in a fight, an enemy with every escape on cooldown is a punish target (Fighting-skill read); a group starts a
fight at 0.9+ on an enemy within reach with its escapes down and under 50% health."""
import pytest

from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero


@pytest.fixture(scope="module")
def gm():
    return GameMap()


@pytest.fixture(scope="module")
def nav(gm):
    return Nav(gm)


def _setup(gm, nav, monkeypatch, ratio):
    """One A Hero 8 m from one B Hero; the A side's strength is `ratio` times the B side's, read exactly."""
    import o2.brain as B
    from o2.brain import Brain
    w = arena(gm, nav)
    a = hero(w, "A", "Thalia", (100.0, 200.0))
    b = hero(w, "B", "Mara", (100.0, 208.0))
    w.update_vision(force=True)
    br = Brain(w, {a.uid: "mid", b.uid: "mid"})
    monkeypatch.setattr(B, "judge_spread", lambda s: 0.0)
    monkeypatch.setattr(type(br), "_side_strength", lambda self, hs: ratio if hs and hs[0].team == "A" else 1.0)
    return w, a, b, br


def test_step3_lock_down_starts_a_fight_at_0_9(gm, nav, monkeypatch):
    import o2.fights as F
    assert F.STEP3 and F.LOCK_START == 0.90
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None                  # 0.95: under the normal start line, no lock
    w.add_status(b, "fear", 1.0, 2.0, src=a)                      # feared by our side
    br.fight_pass("A")
    f = br.state[a.uid]["fight"]
    assert f and f["call"] == "fight" and f["kind"] == "lock" and f["target"] == b.uid


def test_step3_needs_0_9_and_our_lock(gm, nav, monkeypatch):
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.85)
    w.add_status(b, "stun", 1.0, 2.0, src=a)
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None                  # 0.85: too weak even with the lock
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    w.add_status(b, "stun", 1.0, 2.0, src=b)                      # not our lock (e.g. its own side's)
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    w.add_status(b, "silence", 1.0, 2.0, src=a)                   # silence is not a lock-down
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None


def test_step3_switch_off(gm, nav, monkeypatch):
    import o2.fights as F
    monkeypatch.setattr(F, "STEP3", False)
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    w.add_status(b, "stun", 1.0, 2.0, src=a)
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None


def test_step3_follow_up_counts_every_lock_kind(gm, nav, monkeypatch):
    import o2.fights as F
    w, a, b, br = _setup(gm, nav, monkeypatch, 1.0)
    monkeypatch.setattr(type(br), "reads", lambda self, g, k, f: False)     # no peel/punish read
    for k in ("tethered", "fear", "taunt", "leash"):
        w, a, b, br = _setup(gm, nav, monkeypatch, 1.0)
        w.add_status(b, k, 1.0, 2.0, src=a)
        assert br.moment([a], [b]) == ("follow", b), k
        monkeypatch.setattr(F, "STEP3", False)
        assert br.moment([a], [b]) == (None, None), k              # before step 3: only stun, root, knock-up
        monkeypatch.setattr(F, "STEP3", True)
    w, a, b, br = _setup(gm, nav, monkeypatch, 1.0)
    w.add_status(b, "silence", 1.0, 2.0, src=a)
    assert br.moment([a], [b]) == (None, None)


def _hogtie(gm, nav, monkeypatch, target_at=(100.0, 210.0), step=(1.0, 0.0)):
    """Zhari 10 m from Mara, who moved last tick at her walking speed in direction `step` (a unit vector).
    Hogtie: cast 0.25 s, 25 m/s, range 12 at T0."""
    from o2.brain import Brain
    from o2.world import DT
    w = arena(gm, nav)
    z = hero(w, "A", "Zhari", (100.0, 200.0))
    m = hero(w, "B", "Mara", target_at)
    sp = w.eff_speed(m)
    w._start = {z.uid: z.pos, m.uid: (m.pos[0] - step[0] * sp * DT, m.pos[1] - step[1] * sp * DT)}
    w.update_vision(force=True)
    br = Brain(w, {z.uid: "mid", m.uid: "mid"})
    i = next(k for k, a in enumerate(z.kit) if a["name"] == "Hogtie")
    return w, z, m, br, z.kit[i], z.ab[i]["tier"]


def test_step4_leads_a_moving_hero(gm, nav, monkeypatch):
    import o2.jobs as J
    from o2.abilities import stat
    assert J.STEP4
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch)
    ok, kw = br._reach(z, a, t, m)
    eta = stat(a, "cast", t) + 10.0 / stat(a, "speed", t)          # 0.25 + 0.4 = 0.65 s
    full = w.eff_speed(m) * eta
    assert ok and abs(kw["point"][0] - (100.0 + full * J.lead_frac(z))) < 1e-6 and abs(kw["point"][1] - 210.0) < 1e-9
    z.skills = {"aim": 98}
    assert abs(br._reach(z, a, t, m)[1]["point"][0] - (100.0 + full)) < 1e-6         # Aim 98: the full lead
    z.skills = {"aim": 45}
    assert abs(br._reach(z, a, t, m)[1]["point"][0] - (100.0 + full * 0.5)) < 1e-6   # Aim 45: half


def test_step4_lead_by_aim():
    """Dec 18: 50% of the full lead at Aim 45, 100% at 98, the line going on down to the skill floor (25)."""
    from types import SimpleNamespace
    from o2.jobs import lead_frac
    f = lambda a: lead_frac(SimpleNamespace(skills={"aim": a}))
    assert f(45) == 0.5 and f(98) == 1.0 and f(110) == 1.0
    assert abs(f(25) - (0.5 - 0.5 * 20 / 53)) < 1e-9 and f(10) == f(25)
    assert f(70) < f(75) < f(80)


def test_step4_no_lead_when_still_held_blinking_or_switched_off(gm, nav, monkeypatch):
    import o2.jobs as J
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch)
    w.add_status(m, "root", 1.0, 2.0, src=z)
    assert br._reach(z, a, t, m)[1]["point"] == m.pos               # rooted: aimed where it stands
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch, step=(0.0, 0.0))
    assert br._reach(z, a, t, m)[1]["point"] == m.pos               # didn't move last tick
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch, step=(3.0, 0.0))
    assert br._reach(z, a, t, m)[1]["point"] == m.pos               # moved 3x its walk speed: a blink, not a walk
    m.path, m.wp = [m.pos, (130.0, 210.0)], 1                       # a walking route alone is not used (Dec 18 fix)
    w._start[m.uid] = m.pos
    assert br._reach(z, a, t, m)[1]["point"] == m.pos
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch)
    monkeypatch.setattr(J, "STEP4", False)
    assert br._reach(z, a, t, m)[1]["point"] == m.pos               # switch off: the old aim


def test_step4_lead_stays_within_reach(gm, nav, monkeypatch):
    from o2.abilities import stat
    from o2.jobs import _d
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch, target_at=(100.0, 211.5), step=(0.0, 1.0))
    ok, kw = br._reach(z, a, t, m)                                  # 11.5 m away walking straight out
    assert ok and abs(_d(z.pos, kw["point"]) - stat(a, "range", t)) < 1e-6     # clamped to the 12 m range


def test_step4_closing_hero_led_only_until_in_reach(gm, nav, monkeypatch):
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch)
    ally = hero(w, "A", "Thalia", (104.0, 210.0))                   # Mara walks at Thalia, 4 m ahead
    m.target = ally.uid
    stop = max(0.0, 4.0 - w._reach(m, ally))
    z.skills = {"aim": 98}                                          # full lead, so the stop is exact
    assert abs(br._reach(z, a, t, m)[1]["point"][0] - (100.0 + stop)) < 1e-6


def test_step4_escape_abilities_not_led(gm, nav, monkeypatch):
    w, z, m, br, a, t = _hogtie(gm, nav, monkeypatch)
    monkeypatch.setattr(type(br), "job_tags", lambda self, u, a: ("Escape", ()))
    assert br._reach(z, a, t, m)[1]["point"] == m.pos               # an Escape's point is where the caster goes


def test_rushing_current_is_an_escape(gm, nav):
    """Dec 18: Rushing Current is tagged Escape but the escape AI had no aim for it, so Maelyn never ran with it."""
    from o2.brain import Brain
    w = arena(gm, nav)
    u = hero(w, "A", "Maelyn", (100.0, 200.0))
    f = hero(w, "B", "Mara", (100.0, 206.0))
    w.update_vision(force=True)
    br = Brain(w, {u.uid: "mid", f.uid: "mid"})
    assert br.escape_ability(u, f, (100.0, 180.0)) == "Rushing Current"


def _spend(w, u, name):
    i = next(k for k, a in enumerate(u.kit) if a["name"] == name)
    u.ab[i]["cd_until"] = w.t + 10.0


def test_step5_escapes_down(gm, nav, monkeypatch):
    w, a, b, br = _setup(gm, nav, monkeypatch, 1.0)
    assert not br.escapes_down(b)                                 # Mara's Slip Roll is ready
    _spend(w, b, "Slip Roll")
    assert br.escapes_down(b)
    v = hero(w, "B", "Torvar", (100.0, 212.0))
    assert not br.escapes_down(v)                                 # no Escape-tagged ability: never counts


def test_step5_starts_a_fight_on_a_hurt_enemy_with_escapes_down(gm, nav, monkeypatch):
    import o2.fights as F
    assert not F.STEP5 and F.SPENT_START == 0.90 and F.SPENT_LOW == 0.50   # on hold: off by default (Dan, Dec 18)
    monkeypatch.setattr(F, "STEP5", True)
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    _spend(w, b, "Slip Roll")
    b.hp = 0.6 * b.max_hp
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None                  # above half health: no
    b.hp = 0.4 * b.max_hp
    br.fight_pass("A")
    f = br.state[a.uid]["fight"]
    assert f and f["call"] == "fight" and f["kind"] == "spent" and f["target"] == b.uid
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    b.hp = 0.4 * b.max_hp                                         # escape ready: no
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None
    w, a, b, br = _setup(gm, nav, monkeypatch, 0.95)
    _spend(w, b, "Slip Roll")
    b.hp = 0.4 * b.max_hp
    monkeypatch.setattr(F, "STEP5", False)
    br.fight_pass("A")
    assert br.state[a.uid].get("fight") is None                  # switch off


def test_step5_spent_enemy_is_a_target_when_read(gm, nav, monkeypatch):
    import o2.fights as F
    monkeypatch.setattr(F, "STEP5", True)
    w, a, b, br = _setup(gm, nav, monkeypatch, 1.0)
    _spend(w, b, "Slip Roll")
    monkeypatch.setattr(type(br), "reads", lambda self, g, k, f: k == "spent")
    assert br.moment([a], [b]) == ("spent", b)
    monkeypatch.setattr(type(br), "reads", lambda self, g, k, f: False)
    assert br.moment([a], [b]) == (None, None)                    # not read: no moment
    monkeypatch.setattr(type(br), "reads", lambda self, g, k, f: True)
    monkeypatch.setattr(F, "STEP5", False)
    assert br.moment([a], [b])[0] != "spent"


def test_no_brain_method_is_defined_twice():
    """Dec 18: step 4's aim helper was first named _lead, hiding the siege mixin's _lead(team) (the soul lead) and
    crashing every game at the first objective check. No two of the Brain's parts may share a method name."""
    import collections
    from o2.brain import Brain
    seen = collections.defaultdict(list)
    for c in Brain.__mro__:
        for k, v in vars(c).items():
            if not k.startswith("__") and (callable(v) or isinstance(v, (staticmethod, classmethod))):
                seen[k].append(c.__name__)
    assert not {k: v for k, v in seen.items() if len(v) > 1}
