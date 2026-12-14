"""Dan, Dec 13 (fix 2): both teams decide from the same snapshot - the team deciding second sees the first team's
Heroes as they were before this tick's decisions, for team plans as well as Hero decisions."""
import sys

sys.path.insert(0, "tools")


def test_second_team_never_sees_the_first_teams_same_tick_choices(monkeypatch):
    import phase6a
    from o2 import brain as B
    seen = []
    real_plan, real_decide = B.Brain.plan_team, B.Brain._decide

    def plan(self, team):
        w = self.w
        for uid in self.lanes:                    # what this team can see of the other team's Heroes
            u = w.units[uid]
            if u.team != team and getattr(u, "marked_at", None) == w.t:
                seen.append(("plan", w.t, team))
        for uid in self.lanes:
            if w.units[uid].team == team:
                w.units[uid].marked_at = w.t        # a same-tick choice by this team
        return real_plan(self, team)

    def decide(self, u):
        w = self.w
        for uid in self.lanes:
            o = w.units[uid]
            if o.team != u.team and getattr(o, "decided_at", None) == w.t:
                seen.append(("decide", w.t, u.team))
        u.decided_at = w.t
        return real_decide(self, u)
    monkeypatch.setattr(B.Brain, "plan_team", plan)
    monkeypatch.setattr(B.Brain, "_decide", decide)
    phase6a.run_laning(5, 75, 75, minutes=1.0, jungle=True, roster="random")
    assert seen == []


def test_the_old_order_did_leak(monkeypatch):
    import phase6a
    from o2 import brain as B
    monkeypatch.setattr(B, "SAME_SNAPSHOT", False)
    seen = []
    real_plan = B.Brain.plan_team

    def plan(self, team):
        w = self.w
        if any(w.units[uid].team != team and getattr(w.units[uid], "marked_at", None) == w.t for uid in self.lanes):
            seen.append(team)
        for uid in self.lanes:
            if w.units[uid].team == team:
                w.units[uid].marked_at = w.t
        return real_plan(self, team)
    monkeypatch.setattr(B.Brain, "plan_team", plan)
    phase6a.run_laning(5, 75, 75, minutes=1.0, jungle=True, roster="random")
    assert seen and set(seen) == {"B"}                 # every 2 s plan: B planned second and saw A's choices
