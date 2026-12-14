"""The six test dummies' kits (Dan, Dec 14: the OVERDRIVE test Heroes renamed - Okafor -> Firefighter, Krixx -> Captain,
Cyrus -> Sunshine, Manzo -> Warden, Nyra -> Peace, Zofia -> Diplomat). They keep their kits, stats and ability names as a
library of mechanics for tests and future Heroes and are never picked in a draft or real game (o2/draft.py).
Converted from OVERDRIVE to Project O2 on Dan, Dec 9.

Source: the OVERDRIVE Roster export of Dec 8 (Roster Pt1 rev 4983, Pt2 rev 2240). Every number below is the
Roster's own number. Each stat is written as its value at (Base, T1, T2, T3): the value after that many tiers,
so a tier that doesn't change a stat repeats the previous value.

Conversions (Dan, Dec 9):
- Gun Scaling -> Attack Damage Scaling ("ad"): a share of the Hero's basic attack hit (League style).
- Spirit Scaling -> Spell Damage Scaling ("sd"; SD = Spell Damage, its resist is SD Resist, Dan Dec 10): per point of spell power (2 per level).
- Damage type follows what it scales with: gun / AD scaling -> AD damage; spirit / SD scaling -> SD damage.
- Fire rate -> attack speed; weapon range -> attack range; Diplomat's +3 per bullet -> +11.4 per hit.
- Stamina drain -> +10% slow (Warden's Aura Farm T1: 20% -> 30%; Sunshine's Solar Flare T1: 30% -> 40%).
- Peace's Staggering Blow: +100% attack range and her next basic attack stuns; heavy-melee stun dropped.
- Bullet Resist shred -> AD Resist shred.

Numbers NOT in the Roster are marked PLACEHOLDER (they were never needed in OVERDRIVE's dice sim).
"""

T = lambda *v: tuple(v) if len(v) == 4 else (v[0],) * 4       # T(x) = the same at every tier

KITS = {
    "Warden": [
        {"name": "Discipline", "kind": "self_barrier", "cd": T(36, 36, 16, 16),
         "barrier": T(200, 200, 200, 320), "sd": T(0.8), "duration": T(5, 5, 8, 8),
         "move_pct": T(0.15, 0.30, 0.30, 0.30), "attack_speed": T(0, 0, 0, 0.20)},
        {"name": "Aura Farm", "kind": "aura", "cd": T(15), "radius": T(7.5), "duration": T(8),
         "min_dps": T(18, 18, 34, 34), "max_dps": T(108, 108, 160, 160), "ramp": T(5, 5, 5, 3),
         "sd_min": T(0.15), "sd_max": T(0.8), "slow": T(0.20, 0.30, 0.30, 0.30)},
        {"name": "Freight Drop", "kind": "leap_slam", "cd": T(28, 20, 20, 20), "distance": T(18, 18, 25, 25),
         "radius": T(6, 6, 6, 10), "damage": T(140), "ad": T(1.5, 1.5, 1.5, 2.2), "stun": T(1.5),
         "leap_time": T(0.6)},                                                   # leap_time: PLACEHOLDER
        {"name": "Tether Shackles", "kind": "tether", "ult": True, "cd": T(150, 150, 100, 100),
         "radius": T(12, 12, 12, 20), "tether": T(2.5), "slow": T(0.30), "pull_to": T(3.0),
         "damage": T(120, 210, 210, 210), "sd": T(0.8), "unstoppable": T(False, False, False, True),
         "pull_time": T(0.3)},                                                   # pull_time: PLACEHOLDER
    ],
    "Firefighter": [
        {"name": "Splinter Spin", "kind": "spin", "cd": T(19, 13, 13, 13), "delay": T(0.2),
         "radius": T(5, 5, 7.5, 7.5), "damage": T(95, 95, 150, 150), "sd": T(0.6),
         "disarm": T(1.25, 1.25, 1.25, 2.0), "move_decay": T(0, 0, 0, 0.25), "decay_time": T(2.5)},
        {"name": "Frost Foam", "kind": "chill_cone", "cd": T(23, 23, 23, 16), "range": T(18.5), "width": T(6),
         "delay": T(0.25), "slow": T(0.20, 0.30, 0.30, 0.30), "amp": T(0.10, 0.15, 0.15, 0.15),
         "duration": T(3, 3, 3, 4.5), "lifesteal": T(0, 0, 0.40, 0.40)},
        {"name": "Smoke Eater", "kind": "drain_cone", "cd": T(36, 21, 21, 21), "range": T(9, 9, 9, 12),
         "width": T(6), "duration": T(4, 4, 6.5, 6.5), "dps": T(29), "sd": T(0.45, 0.45, 0.45, 0.75),
         "tick": T(0.25), "heal_hero": T(0.60), "heal_npc": T(0.30)},
        {"name": "Flashover", "kind": "self_bomb", "ult": True, "cd": T(170, 170, 120, 120), "delay": T(3),
         "radius": T(13, 13, 19.5, 19.5), "damage": T(175, 175, 175, 290), "sd": T(0.9, 0.9, 0.9, 1.25),
         "stun": T(1.25, 1.25, 1.25, 1.75), "lifesteal": T(0, 1.0, 1.0, 1.0)},
    ],
    "Diplomat": [
        {"name": "Forward March", "kind": "self_buff", "cd": T(28, 28, 16, 16), "duration": T(6),
         "range_pct": T(0.20, 0.20, 0.20, 0.40), "attack_speed": T(0.25, 0.25, 0.25, 0.40),
         "move_flat": T(1.5, 1.5, 1.5, 3.0), "bonus_hit": T(0, 11.4, 11.4, 11.4), "bonus_ad": T(0, 0.10, 0.10, 0.10)},
        {"name": "Diplomatic Immunity", "kind": "reflect_barrier", "cd": T(32, 22, 22, 22),
         "barrier_pct": T(0.30), "return": T(0.15, 0.15, 0.25, 0.25), "duration": T(6, 6, 8, 8),
         "move_decay": T(0, 0, 0, 0.20), "decay_time": T(3)},
        {"name": "Detain", "kind": "net", "cd": T(30, 30, 30, 15), "damage": T(40, 80, 80, 80), "ad": T(0.35),
         "range": T(24, 24, 32, 32), "speed": T(45), "slow": T(0.30, 0.30, 0.45, 0.45), "slow_time": T(2),
         "recoil": T(6), "recoil_time": T(0.25)},                                # recoil_time: PLACEHOLDER
        {"name": "Fig Leaf Trap", "kind": "trap", "ult": True, "cd": T(70, 45, 45, 45), "reveal": T(1.5),
         "damage": T(80), "ad": T(0.20), "bleed_pct": T(0.015), "bleed_every": T(0.5), "bleed_time": T(3),
         "disarm": T(2), "root": T(0, 0, 2, 2), "radius": T(15), "hp": T(110), "life": T(90),
         "charges": T(1, 1, 1, 3), "cdr_trigger": T(0, 0, 0, 3), "trigger": T(1.0)},   # trigger: PLACEHOLDER
    ],
    "Peace": [
        {"name": "Reprimand", "kind": "cone_strike", "cd": T(13, 13, 7, 7), "range": T(21), "angle": T(60),
         "damage": T(145, 250, 250, 250), "ad": T(1.55), "close": T(8), "close_bonus": T(40), "sd_bonus": T(1.4),
         "attack_speed_after": T(0, 0, 0, 0.45), "after_time": T(4)},
        {"name": "Rising Palm", "kind": "launch", "cd": T(24, 14, 14, 14), "distance": T(22, 22, 52, 52),
         "travel": T(0.6, 0.6, 1.5, 1.5), "blast": T(0, 0, 0, 105), "blast_radius": T(3.5),
         "ad": T(0, 0, 0, 1.45)},
        {"name": "Staggering Blow", "kind": "stance", "cd": T(24, 24, 10, 10), "range_pct": T(1.0),
         "duration": T(4), "move_pct": T(0.50), "stun": T(1, 1, 1, 1.5), "shred": T(0, 0.35, 0.35, 0.35),
         "shred_time": T(5.5), "max_hp": T(0.05)},
        {"name": "Harsh Discipline", "kind": "kick", "ult": True, "cd": T(115, 115, 65, 65), "range": T(12),
         "windup": T(0.5), "damage": T(310), "ad": T(2.55), "max_hp": T(0, 0, 0, 0.14),
         "knockback": T(12, 18, 18, 18), "kb_time": T(0.8), "line": T(0.8), "wall_stun": T(2),
         "line_width": T(2.0)},                                                  # line_width: PLACEHOLDER
    ],
    "Captain": [
        {"name": "Anchor Bolt", "kind": "bolt", "cd": T(20, 10, 10, 10), "range": T(28),
         "speed": T(60, 60, 60, 75), "radius": T(5), "root": T(1.5), "damage": T(125, 125, 250, 250),
         "sd": T(0.85, 0.85, 0.85, 1.25)},
        {"name": "Skarn Inkjet", "kind": "ink", "cd": T(16, 16, 16, 8), "range": T(7.5), "angle": T(120),
         "jet": T(6), "jet_time": T(0.25), "damage": T(55, 95, 95, 95), "sd": T(0.4, 0.55, 0.55, 0.55),
         "slow": T(0.40), "slow_time": T(2), "regen": T(5, 5, 7.5, 7.5), "regen_time": T(3.5, 3.5, 5, 5),
         "charges": T(2, 2, 2, 3)},
        {"name": "Broadside Blast", "kind": "orb", "cd": T(18, 18, 10, 10), "range": T(35),
         "speed": T(80, 100, 100, 100), "radius": T(4.5, 4.5, 7, 7), "damage": T(205, 315, 315, 315),
         "sd": T(1.4, 1.4, 1.4, 1.9)},
        {"name": "Dread Tide", "kind": "global_pulse", "ult": True, "cd": T(145, 145, 145, 70), "delay": T(1),
         "radius": T(24, 34, 34, 34), "damage": T(290, 290, 530, 530), "sd": T(1.2),
         "disarm": T(2.25, 2.25, 3, 3)},
    ],
    "Sunshine": [
        {"name": "Pressure Relief", "kind": "spray", "cd": T(24, 14, 14, 14), "dps": T(55, 70, 70, 70),
         "sd": T(0.25, 0.25, 0.25, 0.25), "shred": T(0, 0, 0.10, 0.10), "backblast": T(95, 95, 170, 170),
         "bb_sd": T(0.65, 0.65, 0.65, 0.95), "range": T(14), "duration": T(4.5, 4.5, 4.5, 6),
         "bb_radius": T(8), "tick": T(0.25), "width": T(6), "shove": T(4)},     # width, shove: PLACEHOLDER
        {"name": "Radiation Throb", "kind": "pulse", "cd": T(18, 18, 18, 9), "radius": T(7, 7, 7, 10),
         "damage": T(70, 70, 110, 110), "heal": T(55, 55, 95, 95), "sd": T(0.5), "heal_sd": T(0.5),
         "self_heal": T(0.6), "slow": T(0, 0.15, 0.15, 0.15), "slow_time": T(1.5)},
        {"name": "Revel", "kind": "rally", "cd": T(28, 28, 20, 20), "radius": T(5.5, 8, 8, 8),
         "temp_hp": T(130, 130, 130, 235), "move_pct": T(0.20), "duration": T(6, 6, 6, 7.5), "sd": T(0.5)},
        {"name": "Solar Flare", "kind": "slam", "ult": True, "cd": T(170, 170, 125, 125), "radius": T(12, 12, 12, 16),
         "damage": T(285), "sd": T(1.2, 1.2, 1.2, 1.53), "slow": T(0.30, 0.40, 0.40, 0.40), "slow_time": T(2),
         "disarm": T(0, 1.5, 1.5, 1.5), "cdr_per_hero": T(8)},
    ],
}

# Mechanic placeholders shared by every kit (not in the Roster)
# Skill order (Dan, Dec 9): the basic abilities (slots 0-2) in the order each character raises them; any character
# not listed raises slot 0, then 1, then 2. Test Heroes' orders approved by Dan, Dec 9.
SKILL_ORDER = {
    "Warden": [1, 2, 0],      # Aura Farm, Freight Drop, Discipline (Dan: Aura Farm first for farming)
    "Sunshine": [0, 1, 2],      # Pressure Relief, Radiation Throb, Revel
    "Captain": [2, 0, 1],      # Broadside Blast, Anchor Bolt, Skarn Inkjet (one point in the escape until late)
    "Diplomat": [0, 2, 1],      # Forward March, Detain, Diplomatic Immunity
    "Firefighter": [2, 0, 1],     # Smoke Eater, Splinter Spin, Frost Foam
    "Peace": [0, 2, 1],       # Reprimand, Staggering Blow, Rising Palm
}

PROJECTILE_HIT_RADIUS = 1.0      # m: a projectile hits a unit whose centre passes within this distance
SPIRIT_PER_LEVEL = 2.0           # Dan, Dec 9: spirit power starts at 0 and grows 2 per level


def stat(ab, key, tier):
    """Value of `key` for ability `ab` at `tier` (0 = Base, 1..3 = T1..T3)."""
    return ab[key][max(0, min(3, tier))]


# Job tags (Dan, Dec 10; words from the Project O2: Glossary): ability -> (primary, secondaries).
# The brain uses an ability for its primary job when that job is called for; a secondary job only when the
# primary isn't, and a held primary (Escape, Peel, Self-defence, Finisher) isn't likely to be needed soon.
JOBS = {
    "Warden": {"Discipline": ("Self-defence", ()), "Aura Farm": ("Area", ("Waveclear",)),
              "Freight Drop": ("Engage", ("Lock-down",)), "Tether Shackles": ("Engage", ("Lock-down",))},
    "Firefighter": {"Splinter Spin": ("Area", ("Peel",)), "Frost Foam": ("Lock-down", ("Peel",)),
               "Smoke Eater": ("Self-defence", ("Area",)), "Flashover": ("Area", ())},
    "Diplomat": {"Forward March": ("Burst", ("Escape",)), "Diplomatic Immunity": ("Self-defence", ()),
              "Detain": ("Peel", ("Escape", "Poke")), "Fig Leaf Trap": ("Zone", ("Peel",))},
    "Peace": {"Reprimand": ("Burst", ("Poke", "Finisher")), "Rising Palm": ("Engage", ("Escape",)),
             "Staggering Blow": ("Lock-down", ()), "Harsh Discipline": ("Finisher", ("Peel",))},
    "Captain": {"Anchor Bolt": ("Lock-down", ("Peel", "Poke")), "Skarn Inkjet": ("Escape", ()),
              "Broadside Blast": ("Poke", ("Finisher", "Waveclear")), "Dread Tide": ("Area", ())},
    "Sunshine": {"Pressure Relief": ("Poke", ("Waveclear",)), "Radiation Throb": ("Team buff", ("Area",)),
              "Revel": ("Team buff", ()), "Solar Flare": ("Area", ("Peel",))},
}


# Dan's six baseline O2 Heroes (Dec 10) join the tables; the test Heroes stay for the existing tests.
from .kits_o2 import KITS_O2, JOBS_O2, SKILL_ORDER_O2      # noqa: E402
KITS.update(KITS_O2)
JOBS.update(JOBS_O2)
SKILL_ORDER.update(SKILL_ORDER_O2)
