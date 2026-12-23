"""Dan, Dec 23 (defaults since the Dec 23 batches): O2_KILL_SHARE (a more even kill split, feeders worth less) and
O2_JG_PUSH=2 (pushes neither count nor take the jungler before the team groups up)."""
import pytest

import o2.siege as sg
import o2.world as W
from o2.gamemap import GameMap
from o2.nav import Nav
from tests.test_phase4 import arena, hero


@pytest.fixture(scope="module")
def world():
    gm = GameMap()
    return gm, Nav(gm)


def fight(world):
    w = arena(*world)
    k, h, v = (hero(w, "A", "Mara", (100.0, 200.0)), hero(w, "A", "Dorla", (102.0, 200.0)),
               hero(w, "B", "Thalia", (100.0, 206.0)))
    return w, k, h, v


def credit(w, v, k, *hit):
    v.hero_hits = {x.uid: w.t for x in (k,) + hit}
    return w._kill_credit(v, k)


def test_on_by_default_and_the_old_payout_with_it_off(world, monkeypatch):
    assert W.KILL_SHARE and sg.JG_OFF_PUSH
    monkeypatch.setattr(W, "KILL_SHARE", False)
    w, k, h, v = fight(world)
    v.death_run = 5
    c = credit(w, v, k, h)
    assert c["souls"] == 300.0 and c["paid"][k.uid] == pytest.approx(300 * .7906)


def test_even_split_keeps_the_team_total(world, monkeypatch):
    for n in range(2, 7):
        old = W.ASSIST[n][0] + (n - 1) * W.ASSIST[n][1]
        new = W.SHARE_EVEN[n][0] + (n - 1) * W.SHARE_EVEN[n][1]
        assert abs(old - new) < 0.01 and W.SHARE_EVEN[n][0] < W.ASSIST[n][0]
    monkeypatch.setattr(W, "KILL_SHARE", True)
    w, k, h, v = fight(world)
    c = credit(w, v, k, h)
    assert c["paid"][k.uid] == pytest.approx(195.0) and c["paid"][h.uid] == pytest.approx(150.0)


def test_feeders_are_worth_less_until_they_get_a_takedown(world, monkeypatch):
    monkeypatch.setattr(W, "KILL_SHARE", True)
    w, k, h, v = fight(world)
    worth = []
    for run in (0, 1, 2, 3, 9):
        v.death_run = run
        worth.append(credit(w, v, k)["souls"])
    assert worth == pytest.approx([300.0, 240.0, 180.0, 120.0, 120.0])
    credit(w, k, v)                                      # the feeder gets a kill: full price again
    assert v.death_run == 0


def test_dying_counts_up(world):
    w, k, h, v = fight(world)
    v.hero_hits = {k.uid: w.t}
    v.hp = 0.0
    w._die(v, k)
    assert v.death_run == 1
