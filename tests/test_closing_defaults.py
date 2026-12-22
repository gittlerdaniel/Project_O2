"""Dan, Dec 22: tower gradient (Watchtowers x0.6, Ramparts x0.85, Roosts and Effigy unchanged), an ahead team counts the
sieged structure at half in its 'outnumbered' check, and a laner may push its own lane's tower in laning."""
import o2.gamemap as gm
import o2.siege as sg


def test_tower_gradient():
    assert gm.STRUCTURE_HP == {"pillar": 2592, "bastion": 5508, "battery": 8640, "mainframe": 12960}


def test_siege_defaults():
    assert sg.AHEAD_STRUCT_W == 0.5
    assert sg.LANE_PUSH
