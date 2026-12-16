"""Test switch O2_UNLOCK (Dan, Dec 16): locked Heroes play as if released in a launch batch before their patch,
without changing data/live_roster.json."""


def test_unlock_switch(monkeypatch):
    from o2.draft import built_heroes, pools
    from o2.drafter import live_roster
    from o2.public_rates import _meta
    monkeypatch.delenv("O2_UNLOCK", raising=False)
    assert "Flynn" not in built_heroes() and "Flynn" in live_roster()["locked"]
    monkeypatch.setenv("O2_UNLOCK", "Flynn,Crucible,Hildy")
    b = built_heroes()
    assert {"Flynn", "Crucible", "Hildy"} <= set(b) and "Vyx" not in b
    assert "Flynn" in pools()["Support"] and "Crucible" in pools()["Tank"] and "Hildy" in pools()["Jungle"]
    assert "Flynn" not in live_roster()["locked"] and "Vyx" in live_roster()["locked"]
    assert "Flynn" in _meta() and "Vyx" not in _meta()
