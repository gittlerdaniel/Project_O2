"""Dan's six baseline O2 Heroes (Dec 10): Grimstag, Rev, Vaelos, Mara, Allegro, Lilith.

Source: Project O2: Hero Roster doc, rev 139. Every number is the Roster's own, written as (Base, T1, T2, T3) values
after that many tiers (a tier that doesn't change a stat repeats the previous value), like kits.py.
Ranges and radii are metres on O2's scale. "ad" = share of the Hero's AD; "sd" = per point of spell power.

Numbers NOT in the Roster are marked PICK (Claude's, Dan Dec 10: "You got this"):
- Rough Estimate: the slow and the speed last 5 s (as the shred); "worth more in souls" adds +2 points at every tier.
- Hook Drag: the pull takes 0.25 s.
- Ascendant Form: the longer crowd control is Rev's own (as in the 5e Elder Champion it is built from).
"""

T = lambda *v: tuple(v) if len(v) == 4 else (v[0],) * 4

KITS_O2 = {
    "Grimstag": [
        {"name": "Rough Estimate", "kind": "appraise", "range": T(9), "cd": T(15, 15, 12, 12),
         "damage": T(90, 90, 140, 140), "ad": T(0.45), "shred": T(0.10, 0.10, 0.10, 0.20),    # T3 +10% (Dec 15; was +20%)
         "shred_rich": T(0.02), "shred_time": T(5), "slow": T(0, 0.10, 0.10, 0.10),
         "self_move": T(0, 0.10, 0.10, 0.10), "move_time": T(5)},                # shred_rich, move_time: PICK
        {"name": "Hook Drag", "kind": "hook", "range": T(9, 9, 12, 12), "width": T(1.5), "cast": T(0.3),
         "cd": T(17, 17, 17, 12), "damage": T(75, 110, 110, 110), "ad": T(0.5), "pull_to": T(1.5),
         "pull_time": T(0.25)},                                                   # pull_time: PICK
        {"name": "Spiked Sweep", "kind": "sweep", "range": T(5), "angle": T(120), "cast": T(0.25),
         "cd": T(15, 12, 12, 12), "damage": T(65, 65, 95, 95), "ad": T(0.35), "trooper_bonus": T(0.5),
         "slow": T(0, 0, 0, 0.40), "slow_time": T(1.2)},
        {"name": "Rally", "kind": "banner", "ult": True, "cast": T(0.8), "cd": T(135, 115, 115, 115),
         "run": T(6), "self_move": T(0.25), "trail_width": T(4), "trail_life": T(4), "ally_move": T(0.20),
         "keep": T(2), "damage": T(125), "ad": T(0.7), "radius": T(20, 20, 24, 24), "banner_time": T(8, 8, 10, 10),
         "dmg_resist": T(0, 0, 0, 0.1)},
    ],
    "Rev": [
        {"name": "Vow Bind", "kind": "empower", "reach": T(4.5), "window": T(4), "cd": T(14, 11, 11, 11),
         "damage": T(70, 105, 105, 105), "sd": T(0.6, 0.6, 0.6, 1.1), "root": T(1.2, 1.2, 2.0, 2.0)},
        {"name": "Argent Pillar", "kind": "ground_zone", "range": T(9), "cast": T(0.3), "land": T(0),
         "cd": T(20, 20, 15, 15), "radius": T(4), "duration": T(5, 5, 5, 7), "dps": T(40, 60, 60, 60),
         "sd": T(0.3), "trooper_bonus": T(0, 0.40, 0.40, 0.40)},
        {"name": "Warden's Veil", "kind": "ward", "cd": T(16, 11, 11, 11), "radius": T(8), "duration": T(5, 5, 7, 7),
         "sd_resist": T(0.20, 0.20, 0.30, 0.30), "move_pct": T(0, 0, 0, 0.15), "move_time": T(3)},
        {"name": "Ascendant Form", "kind": "ascend", "ult": True, "cd": T(120, 120, 120, 75),
         "duration": T(10, 10, 15, 15), "regen": T(25, 25, 30, 30), "sd": T(0.2), "recover": T(0.5),
         "cc_ext": T(0.3), "cc_radius": T(8), "dispel": T(0, 1, 1, 1),
         "perm_move": T(0, 0.10, 0.10, 0.10), "perm_sd_resist": T(0, 0, 0.10, 0.10), "perm_spell": T(0, 0, 0, 0.10)},
    ],
    "Vaelos": [
        # Dec 15 (Dan): Skyfall's -20 s moved from T2 to T3 to match the Roster. Vaelos nerf - Cinder Burst 14 s (T2 -2 s), 85 (T2 +40), 70% SD; Cold Cone 35 (T3 +25); Skyfall 125 s; Cinder Burst radius 3 m (T1 +1);
        # Chain Lightning 11 s, 3 jumps (T1 +1), T3 scaling +15%; Chain Lightning 20 (T3 +10), 25% SD (T3 +20%;
        # the T3 scaling had been applied from T2 here, against the Roster); Cold Cone 75; Skyfall 85 dps
        {"name": "Cinder Burst", "kind": "fireball", "range": T(8, 11, 11, 11), "radius": T(3, 4, 4, 4),
         "cast": T(0.4), "land": T(0.6), "cd": T(14, 14, 12, 12), "damage": T(70, 70, 95, 95), "sd": T(0.70),
         "second": T(0, 0, 0, 0.75), "second_delay": T(1.0)},
        {"name": "Chain Lightning", "kind": "chain", "range": T(13), "cast": T(0.25), "hop": T(0.15), "jump": T(6),
         "jumps": T(4, 5, 5, 5), "cd": T(12), "damage": T(25, 25, 25, 35), "sd": T(0.25, 0.25, 0.25, 0.40),
         "minion_more": T(0.75),   # 1.1 (Dan, Dec 27): 150% to troopers
         "stun": T(0, 0, 0.5, 0.5)},
        {"name": "Cold Cone", "kind": "sweep", "range": T(8, 8, 8, 11), "angle": T(90), "cast": T(0.35),
         "cd": T(15, 15, 12, 12), "damage": T(35, 35, 35, 60), "sd": T(0.80), "slow": T(0.15, 0.25, 0.25, 0.25),
         "slow_time": T(1.5, 2.0, 2.0, 2.0)},
        {"name": "Skyfall", "kind": "ground_zone", "ult": True, "range": T(18), "cast": T(0.8), "land": T(0.5),
         "cd": T(125, 125, 125, 105), "radius": T(8, 10, 10, 10), "duration": T(4, 5, 5, 5),
         "dps": T(55, 55, 70, 70), "sd": T(0.6, 0.6, 0.85, 0.85), "max_hp": T(0, 0, 0, 0.01)},
    ],
    "Mara": [
        {"name": "Splitshot", "kind": "sweep", "range": T(10, 10, 10, 13), "angle": T(70), "cast": T(0.25),
         "cd": T(12, 10, 10, 10), "damage": T(80, 80, 105, 105), "ad": T(0.55, 0.55, 0.70, 0.70)},
        {"name": "Quarry", "kind": "mark", "range": T(13), "cd": T(14, 10, 10, 10), "duration": T(6),
         "bonus": T(55, 55, 75, 75), "ad": T(0.0), "slow": T(0, 0, 0, 0.60), "slow_time": T(1)},   # 1.2.2 (Dan, Dec 28)
        {"name": "Slip Roll", "kind": "roll", "distance": T(6, 8, 8, 8), "dash_time": T(0.3), "cd": T(18, 18, 18, 14),
         "attack_speed": T(0, 0, 0.25, 0.25), "as_time": T(2)},
        {"name": "Hailfire", "kind": "hailfire", "ult": True, "cd": T(140, 140, 100, 100), "duration": T(7, 9, 9, 9),
         "attack_speed": T(0.80), "range_flat": T(3), "refund": T(0, 0, 0, 10)},
    ],
    "Allegro": [
        {"name": "Heckle", "kind": "heckle", "range": T(8, 10, 10, 10), "cast": T(0.25), "cd": T(12, 12, 10, 10),
         "damage": T(55, 55, 55, 85), "sd": T(0.35), "weaken": T(0.15), "weaken_time": T(3, 3, 4, 4),
         "slow": T(0, 0, 0, 0.30), "slow_time": T(1)},
        {"name": "Fanfare", "kind": "inspire", "range": T(12, 14, 14, 14), "cast": T(0.25), "cd": T(14, 12, 12, 12),
         "duration": T(5), "bonus": T(15, 15, 25, 25), "sd": T(0.2, 0.2, 0.3, 0.3), "move_pct": T(0, 0, 0, 0.15),
         "move_time": T(2)},
        {"name": "Lullaby", "kind": "ally_heal", "range": T(10), "cast": T(0.25), "cd": T(14, 12, 12, 12), "charges": T(1, 1, 1, 2),
         "heal": T(70), "sd": T(0.35, 0.35, 0.5, 0.5), "self_share": T(0, 0.4, 0.4, 0.4)},
        {"name": "Fan Favorite", "kind": "fan", "ult": True, "radius": T(6, 9, 9, 9), "cast": T(0.5), "cd": T(150),
         "heal": T(110, 110, 160, 160), "sd": T(0.65, 0.65, 1.10, 1.10), "ad_pct": T(0.20, 0.20, 0.20, 0.25),
         "move_pct": T(0.10, 0.10, 0.10, 0.15), "duration": T(5, 5, 5, 6)},
    ],
    "Lilith": [
        {"name": "Ambush", "kind": "strike", "range": T(10, 10, 10, 12), "cast": T(0.25), "cd": T(11, 11, 8, 8),
         "damage": T(75, 120, 120, 120), "ad": T(0.8), "isolated": T(0.5, 0.5, 0.5, 1.0), "iso_radius": T(6)},
        {"name": "Infect", "kind": "dot", "range": T(6, 8, 8, 8), "cd": T(10, 8, 8, 8), "duration": T(4),
         "dps": T(10, 10, 15, 15), "ad": T(0.20, 0.20, 0.30, 0.30), "bounce": T(0, 0, 0, 3)},
        {"name": "Vanish", "kind": "vanish", "distance": T(6, 8, 8, 8), "dash_time": T(0.25), "cd": T(14, 14, 14, 10),
         "invisible": T(2, 3, 3, 3), "attack_speed": T(0, 0, 0.40, 0.40), "as_time": T(3)},
        {"name": "Assassinate", "kind": "strike", "ult": True, "range": T(9, 9, 12, 12), "cast": T(0.4),
         "cd": T(110, 90, 90, 90), "damage": T(200, 200, 250, 250), "ad": T(1.5, 1.5, 1.5, 1.8), "missing": T(0.25)},
    ],
    # ---- Phase 1 (Dec 13), from the Hero Roster ----
    "Yago": [
        {"name": "Liquid Courage", "kind": "chug", "cast": T(0.5), "cd": T(13, 13, 8, 8),
         "dr": T(0.15, 0.20, 0.20, 0.20), "dr_time": T(3, 4, 4, 4), "window": T(6),
         "bonus": T(50, 50, 50, 65), "ad": T(0.25, 0.25, 0.25, 0.35)},
        {"name": "Cask Bomb", "kind": "cask", "range": T(6, 8, 8, 8), "cast": T(0.25), "cd": T(9, 9, 9, 6),
         "speed": T(25), "damage": T(80, 130, 130, 130), "ad": T(0.5, 0.5, 0.5, 0.8), "radius": T(2, 2, 3, 3),
         "silence": T(1.5, 1.5, 2.0, 2.0)},                                     # speed: PICK
        {"name": "Stumble Sway", "kind": "roll", "distance": T(6, 8, 8, 8), "dash_time": T(0.5),
         "cd": T(13, 13, 7, 7), "attack_speed": T(0), "as_time": T(0)},      # the weave is look only (Plan)
        {"name": "Shared Round", "kind": "shared_round", "ult": True, "radius": T(7), "cast": T(0.5),
         "lifesteal": T(1.0), "cd": T(90, 70, 70, 70), "stun": T(3, 3, 3, 4), "dps": T(40, 80, 80, 80), "ad_ps": T(0.3, 0.3, 0.3, 0.6),
         "regen": T(0, 0, 10, 10), "regen_time": T(6),
         "self_resist": T(0.10), "self_resist_time": T(3)},   # dps per second: the Roster's per-0.5 s tick x 2; Dec 16 (Dan): 6% AD/SD Resist for 3 s on cast
    ],
    "Hester": [
        {"name": "Bright Tonic", "kind": "tonic", "range": T(10, 12, 12, 12), "cast": T(0.25), "cd": T(13, 13, 13, 11),
         "hps": T(20, 20, 25, 25), "sd": T(0.10, 0.10, 0.15, 0.15), "duration": T(4, 4, 4, 5)},
        {"name": "Whetstone Dust", "kind": "whet", "range": T(10, 12, 12, 12), "cast": T(0.25), "cd": T(14, 14, 12, 12),
         "duration": T(3, 3, 4, 4), "attack_speed": T(0.30, 0.30, 0.30, 0.40), "ad_pct": T(0.10, 0.10, 0.10, 0.15)},
        {"name": "Hardening Powder", "kind": "powder", "range": T(10), "cast": T(0.25), "cd": T(16, 16, 16, 11),
         "radius": T(3, 4, 4, 4), "barrier": T(70), "barrier_sd": T(0.30, 0.30, 0.45, 0.45), "barrier_time": T(3),
         "damage": T(50, 70, 70, 70), "sd": T(0.35, 0.35, 0.55, 0.55)},     # bursts as the cast ends (PICK)
        {"name": "Quarry Haze", "kind": "ground_zone", "ult": True, "range": T(12), "cast": T(0.5), "land": T(0),
         "cd": T(120, 120, 120, 90), "radius": T(12, 12, 15, 15), "duration": T(5, 6, 6, 6),
         "dps": T(40, 50, 50, 50), "sd": T(0.25, 0.25, 0.25, 0.35), "nearsight_all": T(1)},
    ],
    "Maelyn": [
        {"name": "Breach", "kind": "breach", "range": T(12, 18, 18, 18), "cast": T(0.5), "cd": T(16, 16, 12, 12),
         "radius": T(3), "damage": T(55), "sd": T(0.60, 0.60, 0.60, 0.95), "knockback": T(4, 4, 4, 7),
         "knock_time": T(1.0)},
        {"name": "Rushing Current", "kind": "current", "range": T(14, 14, 14, 20), "width": T(3, 3, 4, 4),
         "cast": T(0.5), "cd": T(14, 14, 12, 12), "life": T(4), "damage": T(45, 80, 80, 80), "sd": T(0.35),
         "move_pct": T(0.15, 0.15, 0.15, 0.25), "linger": T(1)},
        {"name": "Deluge", "kind": "ground_zone", "range": T(12), "cast": T(0.5), "land": T(0), "cd": T(18, 18, 18, 15),
         "radius": T(6, 6, 8, 8), "duration": T(3, 3, 3, 5), "dps": T(30, 30, 40, 40), "sd": T(0.20),
         "slow": T(0.30, 0.40, 0.40, 0.40), "self_resist": T(0.15)},
        {"name": "Maelstrom Shell", "kind": "shell", "ult": True, "range": T(14), "cast": T(0.5), "cd": T(130, 115, 115, 115),
         "wrap": T(3.5), "overhealth": T(200, 200, 300, 300), "move_pct": T(0.15), "radius": T(7.5),
         "damage": T(100, 100, 175, 175), "sd": T(0.45, 0.45, 0.45, 0.75), "stun": T(1.5),
         "heal": T(250), "heal_sd": T(0.40, 0.40, 0.40, 0.75)},
    ],
    "Thalia": [
        {"name": "Rune Shot", "kind": "pierce_line", "range": T(16, 20, 20, 20), "width": T(1.0, 1.0, 1.0, 1.5),
         "cast": T(0.75), "cast_move": T(0.40), "cd": T(10, 10, 10, 8), "damage": T(45, 45, 65, 65), "ad": T(0.8)},
        {"name": "Trailblazer", "kind": "trailblazer", "cast": T(0.25), "cd": T(32, 32, 25, 25),
         "as_per": T(0.02, 0.03, 0.03, 0.03), "max_stacks": T(5, 5, 5, 6), "stack_time": T(3),
         "strip": T(6), "reveal_time": T(4)},              # the arrow reveals its whole path at once (PICK: no speed given)
        {"name": "Wild Gallop", "kind": "gallop", "cd": T(20, 20, 16, 16), "duration": T(4),
         "move_pct": T(0.30, 0.40, 0.40, 0.40), "ad_flat": T(10, 10, 10, 20), "takedown_reset": T(0)},
        {"name": "Rootbreaker", "kind": "root_fan", "ult": True, "range": T(12, 15, 15, 15), "width": T(1), "fan": T(30),
         "lines": T(3), "cast": T(0.5), "cd": T(115, 115, 90, 90), "damage": T(80, 80, 125, 125),
         "ad": T(0.7, 0.7, 0.7, 0.9), "root": T(1.5, 1.5, 1.5, 2.0)},
    ],
    "Kairon": [
        {"name": "Broad Stroke", "kind": "band", "range": T(13, 16, 16, 16), "band": T(6), "depth": T(1.5),
         "cast": T(0.25), "cd": T(7), "charges": T(1, 1, 1, 2), "damage": T(25, 25, 30, 30),
         "sd": T(0.20, 0.20, 0.30, 0.30)},                  # the band sweeps its whole range at once (PICK: no speed)
        {"name": "Inkblot", "kind": "ink_blot", "range": T(12), "cast": T(0.25), "cd": T(12, 10, 10, 10),
         "speed": T(25), "damage": T(70, 70, 70, 95), "sd": T(0.50, 0.50, 0.50, 0.85), "radius": T(3, 3, 5, 5),
         "splash": T(0.5), "disarm": T(1.5, 1.5, 2.0, 2.0)},                       # speed: PICK
        {"name": "Wet Paint", "kind": "paint_wall", "range": T(10), "cast": T(0.25), "cd": T(18, 18, 14, 14),
         "length": T(8, 8, 8, 12), "life": T(4, 5, 5, 5), "damage": T(45), "sd": T(0.25, 0.25, 0.25, 0.50),
         "ally_resist": T(0.06), "ally_regen": T(6), "ally_time": T(4), "shred": T(0.10), "shred_time": T(4, 5, 5, 5)},    # the wall runs across his aim (PICK)
        {"name": "Portrait Paint", "kind": "portrait", "ult": True, "range": T(14), "leash": T(20), "cd": T(65, 65, 50, 50),
         "duration": T(5, 5, 7, 7), "heal": T(60, 100, 100, 100), "heal_sd": T(0.15, 0.15, 0.15, 0.45),
         "move_pct": T(0.25), "dps": T(40, 55, 55, 55), "sd": T(0.15, 0.15, 0.15, 0.30), "slow": T(0.25)},
    ],
    "Bluffstone": [
        # Dec 15 (Dan): Bluffstone nerf - Faultline 13 s, hits 35 / 60 (T3 +20 / +25); Inner Vessel 60% SD
        {"name": "Faultline", "kind": "faultline", "range": T(12, 15, 15, 15), "width": T(5, 7, 7, 7), "cast": T(0.4),
         "cd": T(15, 15, 12, 12), "delay": T(1), "first": T(50, 50, 50, 85), "first_sd": T(0.5),
         "second": T(80, 80, 80, 130), "second_sd": T(0.7)},       # the crack starts at his feet (PICK)
        {"name": "Quicksand Pit", "kind": "pit", "range": T(14), "radius": T(6, 6, 8, 8), "cast": T(0.25),
         "cd": T(15, 11, 11, 11), "duration": T(3, 3, 4, 4), "slow": T(0.40, 0.40, 0.40, 0.50), "root_after": T(1.5),
         "root": T(1, 1, 1, 1.5)},
        {"name": "Inner Vessel", "kind": "vessel", "cast": T(0.25), "cd": T(20), "duration": T(2, 2, 2, 2.5),
         "radius": T(8, 8, 8, 10), "damage": T(60, 80, 80, 80), "sd": T(0.6, 0.8, 0.8, 0.8),
         "move_pct": T(0, 0, 0.25, 0.25), "move_time": T(2)},     # he holds the full time (PICK)
        {"name": "Deep Wish", "kind": "wish", "ult": True, "range": T(12), "radius": T(8), "cast": T(0.5),
         "cd": T(140, 140, 110, 110), "duration": T(4, 4, 4, 6), "heal_pct": T(0, 0.05, 0.05, 0.05)},
    ],
    "Ivar": [
        {"name": "Gloaming", "kind": "gloaming", "cd": T(25, 25, 17, 17), "fade": T(1), "duration": T(8, 10, 10, 10),
         "move_pct": T(0.10, 0.10, 0.10, 0.20), "seen_within": T(3), "bonus": T(0.15, 0.15, 0.15, 0.25),
         "bonus_time": T(4, 5, 5, 5), "takedown_reset": T(5)},
        {"name": "Barbed Bolt", "kind": "barbed_bolt", "range": T(12, 16, 16, 16), "cast": T(0.3), "cd": T(10),
         "speed": T(30), "damage": T(65, 65, 100, 100), "ad": T(0.9), "slow": T(0.25, 0.25, 0.35, 0.35), "slow_time": T(2),
         "low_bonus": T(0, 0, 0, 0.40), "low_at": T(0.40)},                    # speed: PICK
        {"name": "Murk Flask", "kind": "murk", "range": T(12, 15, 15, 15), "cast": T(0.25), "damage": T(30), "ad": T(0.15), "npc_mult": T(1.7), "cd": T(18, 18, 18, 12),
         "radius": T(5, 5, 7, 7), "duration": T(4, 4, 5, 5), "self_move": T(0.15)},
        {"name": "Nailstorm", "kind": "nailstorm", "ult": True, "keeps_hidden": True, "cd": T(130, 130, 100, 100),
         "duration": T(6, 6, 6, 9), "bonus": T(25, 35, 35, 35), "pierce": T(0.70, 0.85, 0.85, 0.85),
         "range_flat": T(3.5), "pierce_width": T(1.0)},                          # pierce_width: PICK
    ],
    "Puck": [
        {"name": "Ripple Slam", "kind": "ripple", "radius": T(4), "cd": T(15, 15, 10, 10), "damage": T(85, 135, 135, 135),
         "ad": T(0.5), "knockup": T(0.75, 0.75, 0.75, 1.25)},
        {"name": "Shelter Step", "kind": "shelter", "distance": T(3, 3, 4, 4), "range": T(10, 10, 12, 12),
         "dash_time": T(0.25), "cd": T(15, 11, 11, 11), "barrier": T(80), "sd": T(0.30, 0.30, 0.30, 0.60),
         "barrier_time": T(3)},                                           # dash_time: PICK
        {"name": "Kinship", "kind": "kinship", "range": T(12), "cd": T(6), "duration": T(60), "bonds": T(1, 2, 2, 2),
         "resist": T(0.05, 0.05, 0.07, 0.07), "per50": T(0.01, 0.01, 0.01, 0.02), "close": T(6)},
        {"name": "Respite", "kind": "respite", "ult": True, "radius": T(8, 10, 10, 10), "cd": T(125, 125, 90, 90),
         "weaken": T(0.12), "weaken_time": T(4), "ad_per": T(20, 20, 20, 15)},
    ],
    # ---- Phase 2 (Dec 13) ----
    "Torvar": [
        {"name": "Headlong", "kind": "headlong", "range": T(6, 6, 9, 9), "cast": T(0.25), "leap_time": T(0.4),
         "radius": T(3, 3, 4, 4), "cd": T(14, 10, 10, 10), "damage": T(85, 85, 85, 130), "ad": T(0.65, 0.65, 0.65, 0.85),
         "frenzy_hero": T(20), "frenzy_minion": T(10), "frenzy_time": T(4)},
        {"name": "Whirling Axe", "kind": "whirl", "radius": T(4, 4, 5, 5), "cast": T(0.25), "cd": T(10, 10, 10, 8),
         "damage": T(65, 100, 100, 100), "ad": T(0.5), "trooper_bonus": T(0.5, 0.5, 0.7, 0.7),
         "heal": T(30, 30, 30, 45), "heal_rage": T(0.5),
         "rage_as": T(0.005), "rage_heal": T(0.0012)},   # Rage, part of Whirling Axe (Dan, Dec 18; was a passive)
        {"name": "Longhaul", "kind": "longhaul", "range": T(12, 16, 16, 16), "width": T(1), "cast": T(0.3),
         "speed": T(30), "damage": T(50), "ad": T(0.45, 0.45, 0.45, 0.75), "chain": T(4), "break": T(12, 12, 16, 16),
         "break_min": T(3), "launch_time": T(0.3), "launch_damage": T(55), "launch_ad": T(0.75, 0.75, 0.75, 1.15),
         "frenzy": T(15), "frenzy_time": T(4), "cd": T(18, 14, 14, 14),
         "launch_shield": T(30), "launch_shield_ad": T(0.9), "launch_shield_time": T(4)},     # speed: PICK
        {"name": "Warpath", "kind": "warpath", "ult": True, "cd": T(120, 120, 75, 75), "duration": T(6, 8, 8, 8),
         "rage_floor": T(50), "attack_speed": T(0.4), "heal_mult": T(1.75), "cleave_radius": T(3),
         "cleave_ad": T(0.4, 0.4, 0.4, 0.6), "range_flat": T(0, 0, 0, 2)},
    ],
    "Jiao": [
        {"name": "Still Point", "kind": "still_point", "window": T(4), "reach": T(4.5, 4.5, 5.5, 5.5), "cd": T(13, 13, 13, 10),
         "bonus": T(60, 85, 85, 85), "ad": T(0.40, 0.40, 0.55, 0.55), "missing": T(0.08, 0.125, 0.125, 0.125), "root": T(1.25)},
        {"name": "Crane Vault", "kind": "vault", "range": T(7), "vault_time": T(0.5), "radius": T(4, 4, 4, 5),
         "slow": T(0.55), "slow_time": T(1.5, 1.5, 1.5, 2), "window": T(3), "dash_range": T(6), "dash_time": T(0.2),
         "damage": T(110, 110, 165, 165), "ad": T(0.65), "cd": T(16, 11, 11, 11),
         "land": T(75), "land_ad": T(0.35)},   # 1.3 (Dan, Dec 31): the landing hurts minions and monsters only
        {"name": "Deflection", "kind": "deflect", "duration": T(1.5, 1.5, 2.5, 2.5), "cd": T(18, 18, 18, 13),
         "attack_speed": T(0.25, 0.40, 0.40, 0.40), "as_time": T(3, 4, 4, 4)},
        {"name": "Typhoon", "kind": "typhoon", "ult": True, "duration": T(3, 4, 4, 4), "radius": T(4), "cd": T(105),
         "knockup": T(0.75, 1.25, 1.25, 1.25), "dps": T(65, 65, 85, 85), "ad_ps": T(0.25), "dr": T(0.25, 0.25, 0.35, 0.35),
         "move_pct": T(0, 0, 0, 0.65)},
    ],
    "Syrelle": [
        {"name": "Binding Curse", "kind": "curse", "range": T(12), "width": T(1, 2, 2, 2), "cast": T(0.25),
         "cd": T(13, 11, 11, 11), "speed": T(30), "damage": T(60, 60, 100, 100), "sd": T(0.35, 0.35, 0.35, 0.65),
         "silence": T(1.25, 1.25, 1.25, 1.75)},                                   # speed: PICK
        {"name": "Soulrend", "kind": "soulrend", "distance": T(3, 5, 5, 5), "lunges": T(3), "window": T(2),
         "dash_time": T(0.15), "damage": T(40, 40, 40, 60), "sd": T(0.40, 0.40, 0.40, 0.60), "same": T(0.25),
         "cd": T(15, 15, 10, 10)},                                                # dash_time: PICK
        {"name": "Soul Sentinels", "kind": "sentinels", "count": T(2, 2, 2, 3), "duration": T(6, 6, 9, 9),
         "damage": T(12, 12, 12, 27), "sd": T(0.35), "cd": T(16, 12, 12, 12),
         "monster_bonus": T(1.4)},   # 1.0.11 (Dan, Dec 19): sentinels strike camps on her attacks, 240% to monsters (+140%)
        {"name": "Hexfall", "kind": "hexfall", "ult": True, "charge": T(3), "charge_move": T(0.30),
         "range_min": T(8), "range_max": T(14), "width_min": T(2.5, 2.5, 2.5, 4.0), "width_max": T(5, 5, 5, 6.5),
         "dmg_min": T(100, 125, 125, 125), "dmg_max": T(250, 280, 280, 280), "sd_min": T(0.45), "sd_max": T(1.05),
         "execute": T(0.12, 0.12, 0.12, 0.18), "cd": T(120, 120, 100, 100)},
    ],
    "Rhomir": [
        # Dec 15 (Dan): Rhomir buff - Grand Salvo 45 dmg, 15% SD (T3 +10%); Shove Off 70 (100 at T1); Change of Scenery 30% SD (T2 +15%)
        {"name": "Grand Salvo", "kind": "salvo", "range": T(12, 12, 12, 15), "missiles": T(5, 7, 7, 7), "gap": T(0.15),
         "cast": T(0.25), "speed": T(35), "damage": T(55), "sd": T(0.25, 0.25, 0.25, 0.35), "cd": T(12, 12, 8, 8)},
        {"name": "Forcecage", "kind": "cage", "range": T(12, 14, 14, 14), "cast": T(0.25), "delay": T(0.5), "radius": T(6),
         "duration": T(4, 5, 5, 5), "slow": T(0.60), "slow_time": T(2.5, 2.5, 2.5, 3.5), "cd": T(16, 16, 12, 12)},
        {"name": "Shove Off", "kind": "shove", "radius": T(4, 4, 4, 5), "cast": T(0.25), "damage": T(70, 95, 95, 95),
         "sd": T(0.40), "knockback": T(4, 4, 4, 6), "knock_time": T(0.5), "as_slow": T(0.3, 0.5, 0.5, 0.5),
         "as_time": T(3), "cd": T(13, 13, 9, 9)},
        {"name": "Change of Scenery", "kind": "swap", "ult": True, "range": T(15, 20, 20, 20), "cast": T(0.25),
         "lock": T(1), "damage": T(110, 110, 150, 150), "sd": T(0.30, 0.30, 0.45, 0.45), "heal": T(175, 235, 235, 235),
         "heal_taken": T(0.30), "taken_window": T(4), "cd": T(130, 130, 130, 85)},
    ],
    "Nadaar": [
        {"name": "Iron Scales", "kind": "scales", "cast": T(0.25), "duration": T(5, 7, 7, 7), "barrier": T(85, 85, 135, 135),
         "sd": T(0.50, 0.50, 0.50, 0.75), "thorns": T(20), "ad": T(0.25, 0.25, 0.25, 0.40), "cd": T(14, 14, 10, 10)},
        {"name": "Warding Bond", "kind": "warding", "cast": T(0.25), "radius": T(8, 8, 10, 10), "duration": T(4),
         "share": T(0.30, 0.30, 0.30, 0.45), "resist": T(0.10, 0.15, 0.15, 0.15), "burst": T(70), "burst_sd": T(0.40),
         "burst_radius": T(5), "stored": T(0.30, 0.30, 0.30, 0.50), "stored_cap": T(500), "cd": T(22, 22, 16, 16)},
        {"name": "Quelling Roar", "kind": "roar", "cast": T(0.3), "radius": T(6), "weaken": T(0.12),
         "weaken_time": T(3, 3, 3, 5), "slow": T(0.20, 0.30, 0.30, 0.30), "slow_time": T(2, 2, 2, 3), "cd": T(15, 15, 12, 12),
         "damage": T(50), "sd": T(0.15)},   # Dec 16 (Dan): deals damage; 50 since 1.1
        {"name": "Draconic Dominion", "kind": "dominion", "ult": True, "range": T(12), "cast": T(0.5), "leash": T(7),
         "duration": T(5, 7, 7, 7), "steal": T(0.15), "steal_resist": T(0.15), "steal_move": T(0, 0, 0, 0.15),
         "cd": T(120, 120, 80, 80)},
    ],
    "Ormund": [
        {"name": "Overcharge", "kind": "overcharge", "duration": T(5, 5, 6, 6), "move_pct": T(0.20, 0.20, 0.20, 0.30),
         "regen_pct": T(0.01, 0.01, 0.015, 0.015), "bonus": T(10), "sd": T(0.20, 0.20, 0.20, 0.25), "cd": T(17, 14, 14, 14)},
        {"name": "Thunderclap", "kind": "thunderclap", "radius": T(6, 6, 6, 8), "damage": T(55, 55, 55, 80), "sd": T(0.40),
         "taunt": T(1, 1, 1.5, 1.5), "weaken": T(0, 0.10, 0.10, 0.10), "cd": T(18, 18, 14, 14)},
        {"name": "Ball Lightning", "kind": "ball", "range": T(12), "cast": T(0.25), "size": T(1.5, 2.5, 2.5, 2.5),
         "speed": T(25), "slow_speed": T(3), "slow": T(0.30, 0.40, 0.40, 0.40), "linger": T(1), "dps": T(30, 30, 40, 40),
         "sd": T(0.20, 0.20, 0.30, 0.30), "cd": T(13, 13, 13, 10)},
        {"name": "Magnet Pull", "kind": "magnet", "ult": True, "range": T(10), "duration": T(3, 4, 4, 4), "pull": T(3),
         "break": T(14, 14, 14, 21), "dps": T(40), "sd": T(0.20, 0.20, 0.35, 0.35), "cd": T(125, 125, 105, 105)},
    ],
    "Qadir": [
        # Dec 15 (Dan): Qadir - range 10.5 m, SD Resist 10%; Shooting Stars 25% SD per hit, up to 2 stars hit the arrow's target,
        # 12 s (T1 -2 s), T2 range +2 m, T3 +1 star; Starlit Chalice 22 s; Celestial Blessing 8 s window, 85 s; Starfire Breath 10 m,
        # 35 dps (45 at T1), 30% SD per second; empowered breath 14 m
        {"name": "Shooting Stars", "kind": "stars", "range": T(10, 10, 12, 12), "cast": T(0.25), "speed": T(30),
         "stars": T(4, 4, 4, 5), "star_travel": T(5), "bounces": T(2), "star_speed": T(20), "damage": T(25, 25, 35, 35),
         "sd": T(0.25), "cd": T(14, 11, 11, 11)},
        {"name": "Starlit Chalice", "kind": "chalice", "passive_regen": T(0.004, 0.004, 0.004, 0.012), "passive_below": T(0.5),
         "heal": T(90, 115, 115, 115), "sd": T(0.30, 0.40, 0.40, 0.40), "cd": T(22, 22, 14, 14)},
        {"name": "Starfire Breath", "kind": "breath", "duration": T(3), "length": T(10), "angle": T(60),
         "move_pct": T(-0.40, -0.40, -0.40, -0.10), "dps": T(35, 45, 45, 45), "sd": T(0.25), "linger": T(1, 1, 3, 3),
         "cd": T(14, 14, 14, 12)},
        {"name": "Celestial Blessing", "kind": "blessing", "ult": True, "window": T(8, 10, 10, 10), "refund": T(0.5),
         "sd_pct": T(0, 0, 0.10, 0.10), "arrows": T(3, 3, 3, 5), "fan": T(20), "extra_stars": T(2), "hit_cap": T(12),
         "immune": T(1, 1, 1, 2), "breath_time": T(5, 5, 5, 6), "breath_length": T(14), "cd": T(90, 80, 80, 80)},
    ],
    "Dorla": [
        {"name": "Rot Bloom", "kind": "rot", "range": T(10), "cast": T(0.25), "duration": T(6, 6, 8, 8),
         "dps": T(15, 15, 15, 18), "sd": T(0.10, 0.10, 0.10, 0.15), "heal_cut": T(0.30, 0.30, 0.40, 0.40), "cd": T(12, 10, 10, 10)},
        {"name": "Sporecoat", "kind": "sporecoat", "range": T(12), "cast": T(0.25), "duration": T(5),
         "shield": T(60, 60, 105, 105), "sd": T(0.45, 0.45, 0.45, 0.70), "regen": T(4, 6, 6, 6),
         "regen_sd": T(0.05, 0.05, 0.05, 0.10), "cd": T(14, 14, 11, 11)},
        {"name": "Puffball", "kind": "puffball", "range": T(10), "cast": T(0.25), "charges": T(2), "cd": T(24, 24, 24, 18),
         "gap": T(1), "arm": T(1), "life": T(60, 90, 90, 90), "trigger": T(1.5), "radius": T(4), "duration": T(4, 4, 5, 5),
         "dps": T(10, 10, 15, 15), "sd": T(0.05), "slow": T(0.30), "slow_time": T(3), "reveal": T(4), "hp": T(3)},
        {"name": "Infestation", "kind": "infestation", "ult": True, "cast": T(0.5), "cast_move": T(0), "reach": T(25),
         "infested": T(22, 22, 22, 32), "damage": T(120, 150, 150, 150), "sd": T(0.70), "heal": T(100, 140, 140, 140),
         "heal_sd": T(0.60), "ally_dr": T(0.10), "dr_time": T(4), "shred": T(0.10), "shred_time": T(4),
         "splash": T(3), "splash_pct": T(0.5), "cd": T(100, 100, 80, 80)},
    ],
    "Wickward": [
        {"name": "Pepperbox", "kind": "turret", "range": T(8), "cast": T(0.25), "reach": T(8), "life": T(8, 10, 10, 10),
         "hp": T(120, 120, 200, 200), "damage": T(10, 10, 10, 20), "ad": T(0.20, 0.20, 0.20, 0.40), "rate": T(1),
         "hero_rate": T(2), "cd": T(17, 17, 14, 14)},
        {"name": "Proof Charge", "kind": "proof", "range": T(14), "cast": T(1), "cast_move": T(0.40, 0.20, 0.20, 0.20),
         "speed": T(40), "damage": T(70, 70, 100, 100), "ad": T(1.20), "low_damage": T(30, 30, 40, 40), "low_ad": T(0.60),
         "cd": T(13, 13, 13, 10)},
        {"name": "Kickback", "kind": "kickback", "cast": T(0.2), "length": T(6), "angle": T(90), "damage": T(30, 30, 30, 70),
         "ad": T(0.55), "knockback": T(4), "knock_time": T(0.3), "distance": T(8, 8, 8, 10), "dash_time": T(0.3),
         "ad_pct": T(0, 0, 0.15, 0.15), "ad_time": T(3), "cd": T(16, 12, 12, 12)},
        {"name": "Eldritch Cannon", "kind": "cannon", "ult": True, "range": T(30), "cast": T(1), "width": T(5, 5, 8, 8),
         "speed": T(75, 75, 90, 90), "damage": T(185, 185, 185, 260), "ad": T(1.30, 1.30, 1.30, 1.45), "cd": T(125, 90, 90, 90)},
    ],
    "Miyabi": [
        {"name": "Echo Strike", "kind": "echo", "duration": T(4, 4, 4, 6), "share": T(0.70, 0.90, 0.90, 0.90), "cd": T(17, 17, 12, 12)},
        {"name": "Stillness", "kind": "stillness", "duration": T(3), "dr": T(0.15, 0.30, 0.30, 0.30),
         "heal_pct": T(0.05, 0.05, 0.05, 0.08), "refund": T(0.5), "cd": T(20, 20, 16, 16)},
        {"name": "Flash Draw", "kind": "draw", "charge": T(1.5), "slow_self": T(0.60), "min_dist": T(4, 4, 6, 6),
         "max_dist": T(10, 10, 15, 15), "dash_time": T(0.25), "width": T(1.5), "damage": T(100), "ad": T(0.65, 0.65, 0.65, 1.00),
         "slow": T(0.30, 0.45, 0.45, 0.45), "slow_time": T(1.5), "cd": T(15, 15, 15, 12)},
        {"name": "Kitsunebi", "kind": "kitsune", "ult": True, "duration": T(8, 8, 12, 12), "overhealth": T(0.15, 0.15, 0.15, 0.20),
         "move_pct": T(0.20, 0.30, 0.30, 0.30), "burn": T(5), "burn_ad": T(0.06), "stacks": T(5), "burn_time": T(2, 3, 3, 3),
         "cd": T(105, 105, 105, 85)},
    ],
    "Ghasha": [
        {"name": "Kindle", "kind": "kindle", "range": T(10), "cast": T(0.25), "speed": T(35), "radius": T(2, 3, 3, 3),
         "damage": T(95, 125, 125, 125), "ad": T(0.35), "heat_hero": T(10, 10, 10, 20), "heat_npc": T(5, 5, 5, 10),
         "cd": T(8, 8, 6, 6)},
        {"name": "Emberwall", "kind": "emberwall", "range": T(9), "cast": T(0.4), "length": T(6, 6, 8, 8), "thick": T(1),
         "damage": T(90, 90, 130, 130), "sd": T(0.30), "duration": T(4, 4, 4, 6), "heat_cost": T(30), "heat_time": T(2),
         "heat_hero": T(10), "heat_npc": T(5), "cd": T(19, 15, 15, 15)},
        {"name": "Flicker", "kind": "flicker", "distance": T(4, 4, 4, 6), "dash_time": T(0.25), "radius": T(2, 2, 3, 3),
         "damage": T(60, 60, 90, 90), "ad": T(0.30), "move_pct": T(0.20), "move_time": T(1.5, 1.5, 1.5, 3),
         "heat_cost": T(40), "heat_heal": T(70), "heat_hero": T(10), "heat_npc": T(5), "cd": T(16, 13, 13, 13)},
        {"name": "Flamewake", "kind": "flamewake", "ult": True, "passive": True, "protect": T(0.5), "hp": T(200, 200, 350, 350),
         "radius": T(5), "damage": T(200), "sd": T(0.40), "vuln": T(0.25, 0.25, 0.25, 0), "vuln_time": T(2),
         "cd": T(150, 120, 120, 120)},
    ],

    "Elowen": [                                                 # phase 3 (Dan, Dec 15; Hero Roster)
        # Dec 15 (Dan): Elowen buff - AD 55, attack speed growth 2.6%, health 635; Skipping Stone 7 s (5 s at T2), 70 dmg
        # (110 at T1), 70% SD, +40% to minions; Magical Friends 120 s (95 s at T2)
        {"name": "Skipping Stone", "kind": "skip_stone", "range": T(12), "width": T(1.0), "cast": T(0.25),
         "damage": T(75, 110, 110, 110), "sd": T(0.60), "minion_more": T(0.40), "disarm": T(0, 0, 0, 1.0),
         "cd": T(8, 8, 6, 6)},
        {"name": "Traveling Tune", "kind": "tune", "cast": T(0.25), "duration": T(4, 6, 6, 6),
         "move_in": T(0.20, 0.20, 0.20, 0.30), "move_out": T(0.40, 0.40, 0.40, 0.60), "ooc": T(3.0), "cd": T(17, 17, 11, 11)},
        {"name": "Backing Choir", "kind": "choir", "range": T(15, 18, 18, 18), "cast": T(0.25), "charges": T(2, 3, 4, 5),
         "cd": T(18, 18, 16, 16), "duration": T(5, 5, 5, 7), "minion_dmg": T(0.30), "minion_resist": T(0.20),
         "hero_resist": T(0.10), "hero_move": T(0.10),
         "hero_shield": T(45), "hero_shield_sd": T(0.15), "hero_shield_time": T(3)},   # Dec 15 (Dan): shield on an ally Hero
        {"name": "Magical Friends", "kind": "nymphs", "ult": True, "reach": T(12), "cast": T(1.0), "cd": T(120, 120, 95, 95),
         "count": T(5, 7, 7, 7), "big": T(0, 0, 0, 2), "strength": T(2.0), "big_strength": T(4.0),
         "souls": T(0.5), "big_souls": T(1.0)},
    ],
    "Nia": [                                                    # phase 3 (Dan, Dec 15; Hero Roster)
        {"name": "Scatterquill", "kind": "scatter", "feathers": T(3, 3, 5, 5), "range": T(10), "cast": T(0.25),
         "fan": T(20), "width": T(1.0), "damage": T(35, 50, 50, 50), "sd": T(0.2, 0.2, 0.2, 0.3), "life": T(9),
         "max": T(6, 6, 10, 10), "cd": T(6, 6, 6, 4)},
        {"name": "Feathercarve", "kind": "carve", "leap": T(4, 4, 6, 6), "leap_time": T(0.3), "width": T(1.0),
         "per_hit": T(45, 65, 65, 65), "sd": T(0.3), "max_hits": T(5), "slow": T(0.15), "slow_time": T(0.5),
         "barrier": T(0, 0, 0, 75), "barrier_sd": T(0, 0, 0, 0.30), "barrier_time": T(2.5), "cd": T(12, 12, 8, 8)},
        {"name": "Night Flight", "kind": "flight", "cast": T(0.5), "duration": T(6), "move": T(0.40, 0.50, 0.50, 0.50),
         "land_as": T(0, 0, 0.15, 0.15), "land_as_time": T(3), "cd": T(23, 23, 23, 18)},
        {"name": "Waning Crescent", "kind": "crescent", "ult": True, "strikes": T(3, 3, 4, 4), "window": T(8),
         "gap": T(1), "range": T(10, 12, 12, 12), "width": T(3, 4, 4, 4), "damage": T(85), "true": T(25),
         "sd": T(0.35, 0.35, 0.5, 0.5), "cd": T(110, 110, 110, 80)},
    ],
    "Seira": [                                                  # phase 3 (Dan, Dec 15; Hero Roster)
        # Dec 15 (Dan): Seira - Mind's Eye 50 (T2 +25), 65% SD (T3 +25%); Pact's Power 23 s (T2 -7 s), no T3 SD bonus,
        # T3 attack speed +15%
        {"name": "Mind's Eye", "kind": "minds_eye", "range": T(25, 25, 25, 35), "cast": T(0.5), "delay": T(1.0),
         "radius": T(8), "damage": T(40, 40, 65, 65), "sd": T(0.75, 0.75, 0.75, 1.00), "vision": T(4, 8, 8, 8),
         "cd": T(17, 17, 13, 13)},
        {"name": "Phase Shot", "kind": "phase_shot", "distance": T(8, 8, 8, 10), "cast": T(0.25), "strike": T(11.5),
         "damage": T(60, 60, 60, 110), "sd": T(0), "barrier": T(0, 0, 90, 90), "barrier_sd": T(0, 0, 0.30, 0.30),
         "barrier_time": T(2), "ad": T(0.60), "cd": T(18, 14, 14, 14)},
        {"name": "Pact's Power", "kind": "pact", "passive_sd": T(0.08), "duration": T(5, 7, 7, 7),
         "attack_speed": T(0.25, 0.25, 0.25, 0.40), "bonus": T(25, 35, 35, 35), "bonus_sd": T(0.10),
         "cd": T(21, 21, 14, 14)},
        {"name": "Dimension Door", "kind": "door", "ult": True, "wait": T(3), "lockout": T(5), "dmg_ok": T(0, 0, 1, 1),
         "arrive_as": T(0, 0, 0, 0.20), "arrive_move": T(0, 0, 0, 0.20), "arrive_time": T(5),
         "cd": T(140, 110, 110, 110)},
    ],
    "Zhari": [                                                  # phase 3 (Dan, Dec 15; Hero Roster)
        {"name": "Boarding Swing", "kind": "swing", "hook_range": T(12), "prep": T(2.0), "speed": T(14.7),
         "swing_time": T(1.5), "shot_every": T(0.25), "damage": T(20, 30, 30, 30), "ad": T(0.10),
         "dismount_after": T(0.5), "dismount": T(6), "jump_time": T(0.2), "shot_range": T(11.5),
         "shield": T(0, 0, 0, 60), "shield_ad": T(0, 0, 0, 0.20), "shield_time": T(3), "cd": T(18, 18, 14, 14)},
        {"name": "Hogtie", "kind": "hogtie", "range": T(12, 15, 15, 15), "cast": T(0.25), "speed": T(25),
         "damage": T(30, 50, 50, 50), "ad": T(0.50, 0.50, 0.50, 0.65), "root": T(1.5, 1.5, 2.0, 2.0),
         "cd": T(12, 12, 12, 9)},
        {"name": "Ricochet", "kind": "ricochet", "range": T(12), "cast": T(0.25), "speed": T(40),
         "bounces": T(3, 3, 5, 5), "radius": T(5), "delay": T(0.15), "damage": T(70, 85, 85, 85), "ad": T(0.60),
         "falloff": T(0.20, 0.20, 0.20, 0.15), "self_bounce": T(0, 0, 0, 1), "cd": T(9, 7, 7, 7)},
        {"name": "Cannonade", "kind": "cannonade", "ult": True, "reach": T(14), "length": T(25), "width": T(6, 6, 8, 8),
         "windup": T(0.5), "sweep": T(0.5), "damage": T(190, 190, 285, 285), "ad": T(0.75, 0.75, 0.75, 0.90),
         "silence": T(1.5, 1.5, 1.5, 2.5), "cd": T(105, 80, 80, 80)},
    ],
    "Uma": [                                                    # phase 3 (Dan, Dec 14; Hero Roster)
        {"name": "Thick Hide", "kind": "thick_hide", "passive": True, "per_stack": T(0.01, 0.02, 0.02, 0.02),
         "stacks": T(6, 6, 8, 8), "duration": T(5, 5, 5, 7), "cd": T(0)},
        {"name": "Hoofquake", "kind": "hoofquake", "cast": T(0.4), "shield": T(100, 160, 160, 160),
         "shield_ad": T(0.15, 0.15, 0.15, 0.3), "shield_time": T(3), "radius": T(6, 8, 8, 8),
         "damage": T(70, 70, 70, 110), "ad": T(0.45), "ground": T(2), "cd": T(16, 16, 11, 11)},
        {"name": "Bull Rush", "kind": "bull_rush", "distance": T(8, 12, 12, 12), "dash_time": T(0.5), "width": T(1.0),
         "catch_all": T(0, 0, 0, 1), "release": T(2), "hit_damage": T(75, 95, 95, 95), "hit_ad": T(0.30),
         "wall_damage": T(75, 95, 95, 95), "wall_ad": T(0.30),   # Dan, Dec 17: hit + wall, 30% AD each
         "stun": T(1, 1, 1.5, 1.5), "cd": T(19, 19, 16, 16)},
        {"name": "Stampede", "kind": "stampede", "ult": True, "range": T(30), "duration": T(7, 7, 7, 9),
         "speed_from": T(0.30), "speed_to": T(0.80), "turn": T(47.3), "full_dist": T(42.7), "reach": T(2.0),
         "radius": T(4, 4, 4, 6), "damage": T(125, 175, 175, 175), "damage_max": T(250, 350, 350, 350),
         "ad": T(0.50), "ad_max": T(0.90), "knockup": T(1.0), "knockup_max": T(1.75), "cd": T(130, 130, 100, 100)},
    ],
    "Crucible": [                                               # Year 1 Spring drop (Dan, Dec 14-16; Hero Roster)
        {"name": "Stoking Blaze", "kind": "stoking", "passive": True, "combat": T(5), "gain": T(2),
         "cap": T(10, 12, 12, 12), "per_resist": T(0.01, 0.01, 0.012, 0.012), "per_ad": T(2, 2, 2, 4),
         "grace": T(3), "decay": T(2), "cd": T(0)},
        {"name": "Forge Drop", "kind": "forge_drop", "cast": T(0.4), "range": T(9), "width": T(1.5),
         "damage": T(125), "ad": T(0.70, 0.70, 0.70, 0.85), "stun": T(1.25, 1.25, 1.25, 1.75),
         "second": T(0, 1, 1, 1), "second_delay": T(1), "second_hero": T(0.65), "cd": T(13, 13, 11, 11)},
        {"name": "Searing Lava", "kind": "searing_lava", "cast": T(0.3), "range": T(4, 6, 6, 6), "angle": T(60),
         "damage": T(90), "ad": T(0.50), "heal_cut": T(0.25), "cut_time": T(3),
         "per_dmg": T(8, 8, 10, 10), "per_cut": T(0.025, 0.025, 0.03, 0.03), "cd": T(12, 12, 12, 8)},
        {"name": "Molten Pour", "kind": "molten_pour", "ult": True, "cast": T(0.6), "range": T(8), "angle": T(60),
         "damage": T(170, 225, 225, 225), "ad": T(0.75, 0.75, 0.75, 0.90), "duration": T(8, 8, 10, 10),
         "slow": T(0.35, 0.50, 0.50, 0.50), "burn": T(35), "burn_ad": T(0.20, 0.20, 0.20, 0.30),
         "cd": T(125, 125, 110, 110)},
    ],
    "Hildy": [                                                  # Year 1 Spring drop (Dan, Dec 14-16; Hero Roster)
        {"name": "Shatter", "kind": "shatter", "range": T(5, 8, 8, 8), "damage": T(60, 60, 95, 95),
         "sd": T(0.50, 0.50, 0.50, 0.80), "shred": T(0.10), "shred_time": T(4, 4, 5, 5), "cd": T(10, 10, 10, 8),
         "resist_bonus": T(0.8)},   # Resist bonus, part of Shatter (Dan, Dec 18; was a passive)
        {"name": "Runic Ritual", "kind": "ritual", "range": T(8), "radius": T(4, 6, 6, 6), "pulses": T(2, 2, 3, 3),
         "damage": T(55, 55, 55, 75), "sd": T(0.35), "monster_bonus": T(0.30), "silence": T(0, 0, 0, 0.5),
         "cd": T(11)},
        {"name": "Mason's Mark", "kind": "mason", "range": T(10, 10, 13, 13), "stay": T(4, 5, 5, 5),
         "tp_time": T(0.25), "radius": T(2.5), "damage": T(40, 40, 40, 55), "sd": T(0.30, 0.30, 0.30, 0.50),
         "cd": T(14, 12, 12, 12)},
        {"name": "Spirit Break", "kind": "spirit_break", "ult": True, "range": T(6, 8, 8, 8), "last": T(2.5),
         "slow_from": T(0.10), "slow_to": T(0.50), "damage": T(120, 160, 160, 160), "sd": T(0.60),
         "shred": T(0.20, 0.20, 0.20, 0.28), "shred_time": T(6), "splash_radius": T(3), "splash_shred": T(0.08),
         "splash_time": T(5), "cd": T(115, 115, 75, 75)},
    ],
    "Flynn": [                                                  # Year 1 Spring drop (Dan, Dec 14-16): MOUNTED moves
        {"name": "Lasso", "kind": "lasso", "cast": T(0.2), "range": T(10, 12, 12, 12), "width": T(2.0),
         "damage": T(80, 80, 100, 100), "ad": T(0.55), "low_bonus": T(0, 0, 0.5, 0.5), "stun": T(1.0, 1.0, 1.0, 1.5),
         "jerk": T(3, 3, 3, 5), "jerk_time": T(0.2), "cd": T(15, 11, 11, 11)},
        {"name": "Trap Net", "kind": "trap_net", "range": T(10), "land": T(0.4), "radius": T(5, 5, 5, 7),
         "damage": T(50, 70, 70, 70), "ad": T(0.40), "slow": T(0.50, 0.50, 0.65, 0.65),
         "slow_time": T(1.5, 1.5, 1.5, 2.0), "root": T(1), "cd": T(10, 10, 8, 8)},
        {"name": "Outrun", "kind": "outrun", "move_pct": T(0.45, 0.45, 0.45, 0.60), "time": T(1.5, 1.5, 1.5, 2.0),
         "cd_cut": T(0, 1, 1, 1), "heal_time": T(5), "heal_max": T(0.10), "self_missing": T(0.05), "cd": T(16, 16, 10, 10)},
        {"name": "Corral Herd", "kind": "corral", "ult": True, "range": T(14, 14, 16, 16), "speed": T(18),
         "width": T(4.5), "damage": T(170, 170, 215, 215), "ad": T(0.65, 0.65, 0.65, 0.85), "fear": T(1.25),
         "cd": T(115, 90, 90, 90)},
    ],
    "Vyx": [                                                    # Year 1 Summer drop (Dan, Dec 14-16; Hero Roster)
        {"name": "Overcast", "kind": "overcast", "range": T(14, 17, 17, 17), "cloud": T(3), "bolts": T(16, 16, 24, 24),
         "bolt_radius": T(1.0), "first": T(0.25), "gap": T(0.0625), "damage": T(15),       # 1.3 rework (Dan, Dec 31)
         "sd": T(0.10, 0.10, 0.10, 0.15), "structure_penalty": T(0.70), "cd": T(19, 17, 17, 17)},
        {"name": "Electrocution", "kind": "electro", "range": T(15), "width": T(1.3), "charge": T(1.5),
         "charge_slow": T(0.40, 0.40, 0.40, 0.10), "dmg_min": T(80, 95, 95, 95), "dmg_max": T(100, 130, 130, 130),
         "sd": T(0.65), "stun_min": T(0.25), "stun_max": T(1.25), "cd": T(15, 15, 11, 11)},
        {"name": "Tailwind", "kind": "tailwind", "passive_move": T(0.03, 0.05, 0.05, 0.05), "momentum": T(0.08),
         "momentum_after": T(3), "momentum_build": T(4), "distance": T(2.5, 4, 4, 4), "dash_time": T(0.2),
         "length": T(5), "angle": T(60), "damage": T(50, 50, 80, 80), "sd": T(0.40),
         "trooper_bonus": T(0.30, 0.30, 0.40, 0.40), "cd": T(10, 10, 10, 6)},
        {"name": "Perfect Storm", "kind": "storm", "ult": True, "duration": T(4, 4, 5, 5), "bolts": T(20, 20, 25, 25),
         "every": T(0.2), "range": T(14), "width": T(1.0), "damage": T(12, 16, 16, 16), "sd": T(0.08, 0.08, 0.08, 0.12),
         "cd": T(105, 95, 95, 95)},
    ],
    "Perra": [                                                  # Year 1 Summer drop (Dan, Dec 14-16; Hero Roster)
        # Talon Strike: passive while alone (no allied Hero within 12 m) +5 AD and +5% attack speed, +0.5 of each per
        # level; active: AD lifesteal and a cleave on her basic attacks
        {"name": "Talon Strike", "kind": "talon", "alone_radius": T(12), "alone_ad": T(10), "alone_ad_lv": T(0.5),
         "alone_as": T(0.10), "alone_as_lv": T(0.005), "duration": T(5, 5, 6, 6), "lifesteal": T(0.60),
         "cleave_radius": T(2.5), "cleave": T(0.40, 0.40, 0.40, 0.80), "cd": T(16, 12, 12, 12)},
        # Chi Guardian: 1.5 blasts a second, instant (Dan, Dec 16: no dodge), nearest enemy Hero else nearest enemy
        {"name": "Chi Guardian", "kind": "chi_guardian", "duration": T(6, 8, 8, 8), "rate": T(1.5),
         "range": T(8, 8, 8, 10), "damage": T(20, 20, 25, 25), "sd": T(0.15, 0.15, 0.15, 0.20), "cd": T(14, 14, 12, 12)},
        # Wingbeat: 7 m line, first enemy hit; width 1.1 m and 0.25 s cast (Dan, Dec 16); damage split AD/SD (Dan)
        {"name": "Wingbeat", "kind": "wingbeat", "cast": T(0.25), "range": T(7), "width": T(1.1),
         "damage": T(40, 65, 65, 65), "ad": T(0.25), "sd": T(0.25), "slow": T(0.35, 0.35, 0.45, 0.45),
         "slow_time": T(1.5, 1.5, 2.5, 2.5), "distance": T(4), "dash_time": T(0.25), "cd": T(11, 11, 11, 7)},
        # Sky Dive: 0.25 s takeoff (Dan, Dec 16), unstoppable from T1; untargetable flight up to 25 m; slam on
        # the closest enemy Hero to the landing (Dan, Dec 16) + dragonfire on every enemy in the area. 1.3 (Dan,
        # Dec 31): up to 3 s in the air, steering, then a 0.75 s smash on a much larger landing; was 1.25 s and 4 m)
        {"name": "Sky Dive", "kind": "sky_dive", "ult": True, "cast": T(0.25), "unstop_cast": T(0, 1, 1, 1),
         "range": T(25), "air": T(3), "smash": T(0.75), "damage": T(85), "ad": T(1.25, 1.25, 1.40, 1.40), "knockup": T(1),
         "radius": T(8), "blast": T(80), "sd": T(0.95, 0.95, 1.15, 1.15), "cd": T(135, 135, 135, 90)},
    ],
    "Szaro": [                                                  # Year 1 Summer drop (Dan, Dec 14-16; Hero Roster)
        # Fang Bullets: basic attacks pierce a 1 m line (Dan, Dec 16) to his range; later enemies take 50% (90% at
        # T3); each hit leaves a barb, 12 (16 at T1) + 10% AD over 2 s, refreshed not stacked
        {"name": "Fang Bullets", "kind": "fang", "duration": T(4, 4, 6, 6), "pierce": T(0.5, 0.5, 0.5, 0.9),
         "width": T(1.0), "barb": T(12, 15, 15, 15), "barb_ad": T(0.10), "barb_time": T(2), "cd": T(14, 14, 14, 10)},
        # Pinpoint: 0.25 s cast, dodgeable (Dan, Dec 16); first enemy Hero in the line, troopers don't block
        {"name": "Pinpoint", "kind": "pinpoint", "cast": T(0.25), "range": T(8, 10, 10, 10), "width": T(1.0),
         "damage": T(70, 70, 85, 85), "ad": T(0.65, 0.65, 0.80, 0.80), "root": T(1.0, 1.0, 1.0, 1.5),
         "cd": T(18, 18, 18, 15)},
        # Shed Skin: instant, usable while stunned; removes stun, root, tether, leash, taunt and fear from regular moves
        {"name": "Shed Skin", "kind": "shed", "move_pct": T(0.30, 0.30, 0.30, 0.45), "move_time": T(2.5, 2.5, 2.5, 3.5),
         "barrier": T(0, 0, 95, 95), "barrier_ad": T(0, 0, 0.20, 0.20), "barrier_time": T(3), "cd": T(20, 16, 16, 16)},
        # Scout's Edge: walls don't block him; +2 m range (+4 at T2); resets his three moves; +10% move and
        # attack speed, +2% of each per Hero level (1.3, Dan, Dec 31; was 5% from T2); on a wall he sees both sides
        {"name": "Scout's Edge", "kind": "edge", "ult": True, "duration": T(8, 10, 10, 10), "range_flat": T(2, 2, 4, 4),
         "move_pct": T(0.10), "as_pct": T(0.10), "speed_lv": T(0.02), "cd": T(85, 85, 85, 55)},
    ],
}

# Hero passives outside the four moves (Roster "kit tables"). Torvar's Rage follows his lost health (Dec 13).
PASSIVES_O2 = {
}

# Flynn's ON-FOOT moves (Dan, Dec 14-16): the same slots as his mounted moves; each tier upgrades both forms.
# Separate cooldowns per form (Dan, Dec 16); the ultimate's cooldown is shared (Corral Herd / Here Marcy!).
FOOT_KITS_O2 = {
    "Flynn": [
        {"name": "Short Rope", "kind": "short_rope", "range": T(7), "width": T(1.1), "damage": T(30, 30, 55, 55),
         "ad": T(0.30, 0.30, 0.50, 0.50), "tether": T(3), "snap": T(9), "slow": T(0.30, 0.30, 0.30, 0.50),
         "cd": T(9, 6, 6, 6)},
        {"name": "Sharpslinger", "kind": "sling", "range": T(13, 16, 16, 16), "width": T(1.0),
         "damage": T(55, 55, 80, 80), "ad": T(0.50), "refund": T(0, 0, 0, 0.5), "cd": T(6)},
        {"name": "Scramble", "kind": "scramble", "distance": T(4, 6, 6, 6), "dash_time": T(0.3), "width": T(1.0),
         "damage": T(30, 30, 50, 50), "ad": T(0.15), "knock": T(0, 0, 0, 3), "cd": T(10, 10, 8, 8)},
        {"name": "Here Marcy!", "kind": "here_marcy", "ult": True, "back": T(10), "time": T(0.6), "width": T(3),
         "damage": T(85, 85, 85, 120), "ad": T(0.35), "slow": T(0.30, 0.30, 0.30, 0.50), "slow_time": T(1.5),
         "remount": T(0.5), "return_frac": T(0.5), "refund_basic": T(1, 1, 2, 2), "refund_ability": T(2.5, 2.5, 4, 4),
         "cd": T(130, 105, 105, 105)},
    ],
}
MOUNT_O2 = {"Flynn": {"marcy": 0.70, "foot_speed": 6.7, "own": 10}}   # own: health only Flynn has (1.3, Dan)   # Marcy holds 70% of the pair's health (Dan, Dec 15)

# Skill order (PICK): which basic ability unlocks first and gets maxed first.
SKILL_ORDER_O2 = {
    "Grimstag": [2, 1, 0],   # Spiked Sweep (wave clear), Hook Drag, Rough Estimate
    "Rev": [1, 0, 2],        # Argent Pillar (her main damage), Vow Bind, Warden's Veil
    "Vaelos": [1, 0, 2],     # Chain Lightning, Cinder Burst, Cold Cone (Roster, Dec 13)
    "Mara": [0, 1, 2],       # Splitshot, Quarry, Slip Roll
    "Allegro": [2, 1, 0],    # Lullaby, Fanfare, Heckle (Roster, Dec 13)
    "Lilith": [1, 0, 2],     # Infect (camp clear), Ambush, Vanish
    "Yago": [1, 0, 2],       # Cask Bomb, Liquid Courage, Stumble Sway (Roster)
    "Hester": [2, 0, 1],     # Hardening Powder, Bright Tonic, Whetstone Dust (Roster)
    "Maelyn": [2, 0, 1],     # Deluge, Breach, Rushing Current (Roster)
    "Thalia": [0, 1, 2],     # Rune Shot, Trailblazer, Wild Gallop (Roster)
    "Kairon": [1, 0, 2],     # Inkblot, Broad Stroke, Wet Paint (Roster)
    "Bluffstone": [0, 1, 2], # Faultline, Quicksand Pit, Inner Vessel (Roster)
    "Ivar": [0, 1, 2],       # Gloaming, Barbed Bolt, Murk Flask (Roster, as a Jungler; Dan, Dec 15: Jungle/ADC; ADC order in draft.py)
    "Puck": [0, 1, 2],       # Ripple Slam, Shelter Step, Kinship (Roster)
    "Torvar": [1, 0, 2],     # Whirling Axe, Headlong, Longhaul (Roster)
    "Jiao": [0, 1, 2],       # Still Point, Crane Vault, Deflection (Roster)
    "Syrelle": [2, 1, 0],    # Soul Sentinels, Soulrend, Binding Curse (Dan, Jan 1: she clears camps with them)
    "Rhomir": [0, 1, 2],     # Grand Salvo, Forcecage, Shove Off (Roster)
    "Nadaar": [0, 2, 1],     # Iron Scales, Quelling Roar, Warding Bond (Roster)
    "Ormund": [1, 2, 0],     # Thunderclap, Ball Lightning, Overcharge (Roster)
    "Qadir": [0, 2, 1],      # Shooting Stars, Starfire Breath, Starlit Chalice (Roster)
    "Dorla": [1, 0, 2],      # Sporecoat, Rot Bloom, Puffball (Roster)
    "Wickward": [0, 1, 2],   # Pepperbox, Proof Charge, Kickback (Roster)
    "Ghasha": [0, 2, 1],     # Kindle, Flicker, Emberwall (Roster)
    "Miyabi": [2, 0, 1],     # Flash Draw, Echo Strike, Stillness (Roster, as a Tank; Dan, Dec 15: Tank/Jungle; Jungle order in draft.py)
    "Uma": [1, 2, 0],        # Hoofquake, Bull Rush, Thick Hide (Roster)
    "Crucible": [1, 2, 0],   # Forge Drop, Searing Lava, Stoking Blaze (Roster)
    "Hildy": [1, 0, 2],      # Runic Ritual, Shatter, Mason's Mark (Roster)
    "Flynn": [0, 1, 2],      # Lasso/Short Rope, Trap Net/Sharpslinger, Outrun/Scramble (Roster)
    "Vyx": [0, 1, 2],        # Overcast, Electrocution, Tailwind (Roster)
    "Perra": [0, 1, 2],      # Talon Strike, Chi Guardian, Wingbeat (Roster, AD build; SD order in draft.py)
    "Szaro": [0, 1, 2],      # Fang Bullets, Pinpoint, Shed Skin (Roster)
    "Nia": [0, 1, 2],        # Scatterquill, Feathercarve, Night Flight (Roster)
    "Seira": [0, 2, 1],      # Mind's Eye, Pact's Power, Phase Shot (Roster; ADC: Pact first, in draft.py)
    "Zhari": [2, 1, 0],      # Ricochet, Hogtie, Boarding Swing (Roster)
    "Elowen": [2, 0, 1],     # Backing Choir, Skipping Stone, Traveling Tune (Roster; SDC: Stone first, in draft.py)
}

# Job tags (PICK; Glossary words): ability -> (primary, secondaries).
JOBS_O2 = {
    "Grimstag": {"Rough Estimate": ("Burst", ("Self-defence",)), "Hook Drag": ("Engage", ("Peel",)),
                 "Spiked Sweep": ("Area", ("Waveclear",)), "Rally": ("Team buff", ("Engage", "Area"))},
    "Rev": {"Vow Bind": ("Lock-down", ("Peel",)), "Argent Pillar": ("Area", ("Zone", "Waveclear")),
            "Warden's Veil": ("Team buff", ("Self-defence",)), "Ascendant Form": ("Self-defence", ("Area",))},
    "Vaelos": {"Cinder Burst": ("Poke", ("Area", "Finisher")), "Chain Lightning": ("Area", ("Waveclear", "Poke")),
               "Cold Cone": ("Peel", ("Area",)), "Skyfall": ("Area", ("Zone",))},
    "Mara": {"Splitshot": ("Poke", ("Waveclear", "Area")), "Quarry": ("Burst", ("Finisher",)),
             "Slip Roll": ("Escape", ()), "Hailfire": ("Burst", ("Area",))},
    "Allegro": {"Heckle": ("Poke", ("Burst",)), "Fanfare": ("Team buff", ()), "Lullaby": ("Team buff", ()),
                "Fan Favorite": ("Team buff", ("Area",))},
    "Lilith": {"Ambush": ("Burst", ("Engage",)), "Infect": ("Poke", ("Waveclear",)), "Vanish": ("Escape", ()),
               "Assassinate": ("Finisher", ("Burst",))},
    "Yago": {"Liquid Courage": ("Self-defence", ()), "Cask Bomb": ("Poke", ("Area",)),
             "Stumble Sway": ("Engage", ("Escape",)), "Shared Round": ("Lock-down", ())},     # Roster job tags
    "Hester": {"Bright Tonic": ("Team buff", ()), "Whetstone Dust": ("Team buff", ()),
               "Hardening Powder": ("Team buff", ("Area",)), "Quarry Haze": ("Zone", ("Area",))},
    "Maelyn": {"Breach": ("Peel", ("Engage", "Area")), "Rushing Current": ("Team buff", ("Escape",)),
               "Deluge": ("Zone", ("Area", "Self-defence")), "Maelstrom Shell": ("Engage", ("Team buff", "Area"))},
    "Thalia": {"Rune Shot": ("Poke", ("Waveclear",)), "Trailblazer": ("Vision", ("Self-buff",)),
               "Wild Gallop": ("Escape", ("Self-buff",)), "Rootbreaker": ("Lock-down", ("Self-defence", "Area"))},
    "Kairon": {"Broad Stroke": ("Poke", ("Waveclear",)), "Inkblot": ("Poke", ("Peel", "Area")),
               "Wet Paint": ("Zone", ("Poke",)), "Portrait Paint": ("Team buff", ("Self-defence", "Lock-down"))},
    "Bluffstone": {"Faultline": ("Waveclear", ("Area",)), "Quicksand Pit": ("Zone", ("Lock-down",)),
                   "Inner Vessel": ("Self-defence", ()), "Deep Wish": ("Team buff", ("Zone",))},
    "Ivar": {"Gloaming": ("Engage", ("Escape",)), "Barbed Bolt": ("Poke", ("Finisher",)),
             "Murk Flask": ("Zone", ("Peel",)), "Nailstorm": ("Burst", ("Area",))},
    "Puck": {"Ripple Slam": ("Peel", ("Lock-down", "Area")), "Shelter Step": ("Escape", ("Peel", "Team buff")),
             "Kinship": ("Team buff", ("Peel",)), "Respite": ("Area", ("Team buff", "Peel"))},
    "Torvar": {"Headlong": ("Engage", ("Area",)), "Whirling Axe": ("Waveclear", ("Area", "Self-defence")),
               "Longhaul": ("Engage", ("Lock-down",)), "Warpath": ("Area", ("Self-defence",))},
    "Jiao": {"Still Point": ("Lock-down", ("Finisher",)), "Crane Vault": ("Engage", ("Burst", "Waveclear")),
             "Deflection": ("Self-defence", ()), "Typhoon": ("Engage", ("Area", "Self-defence"))},
    "Syrelle": {"Binding Curse": ("Lock-down", ("Poke",)), "Soulrend": ("Engage", ("Burst", "Escape")),
                "Soul Sentinels": ("Burst", ("Self-buff", "Waveclear")), "Hexfall": ("Burst", ("Finisher", "Area"))},
    "Rhomir": {"Grand Salvo": ("Burst", ("Poke",)), "Forcecage": ("Zone", ("Lock-down",)),
               "Shove Off": ("Self-defence", ("Peel", "Area")), "Change of Scenery": ("Engage", ("Escape", "Self-defence"))},
    "Nadaar": {"Iron Scales": ("Self-defence", ()), "Warding Bond": ("Peel", ("Area",)),
               "Quelling Roar": ("Peel", ("Area",)), "Draconic Dominion": ("Lock-down", ())},
    "Ormund": {"Overcharge": ("Self-buff", ("Sustain",)), "Thunderclap": ("Lock-down", ("Peel", "Area")),
               "Ball Lightning": ("Zone", ("Lock-down", "Poke")), "Magnet Pull": ("Lock-down", ("Engage",))},
    "Qadir": {"Shooting Stars": ("Poke", ("Burst", "Waveclear")), "Starlit Chalice": ("Self-defence", ("Sustain",)),
              "Starfire Breath": ("Zone", ("Area", "Waveclear")), "Celestial Blessing": ("Burst", ("Self-defence", "Zone"))},
    "Dorla": {"Rot Bloom": ("Poke", ()), "Sporecoat": ("Team buff", ("Self-defence",)), "Puffball": ("Zone", ("Area",)),
              "Infestation": ("Burst", ("Area", "Team buff"))},
    "Wickward": {"Pepperbox": ("Self-defence", ("Waveclear",)), "Proof Charge": ("Poke", ("Burst",)),
                 "Kickback": ("Escape", ("Self-defence",)), "Eldritch Cannon": ("Burst", ("Finisher",))},
    "Miyabi": {"Echo Strike": ("Self-buff", ("Burst",)), "Stillness": ("Self-defence", ("Sustain",)),
               "Flash Draw": ("Engage", ("Escape", "Area")), "Kitsunebi": ("Self-buff", ("Engage", "Burst"))},
    "Ghasha": {"Kindle": ("Poke", ()), "Emberwall": ("Zone", ()), "Flicker": ("Escape", ("Area",)),
               "Flamewake": ("Self-defence", ("Area",))},
    "Elowen": {"Skipping Stone": ("Poke", ("Waveclear", "Self-defence")), "Traveling Tune": ("Escape", ()),
               "Backing Choir": ("Team buff", ()), "Magical Friends": ("Waveclear", ())},     # Roster job tags
    "Nia": {"Scatterquill": ("Poke", ("Waveclear",)), "Feathercarve": ("Burst", ("Escape", "Area")),
            "Night Flight": ("Engage", ("Escape",)), "Waning Crescent": ("Burst", ("Finisher", "Area"))},   # Roster
    "Seira": {"Mind's Eye": ("Poke", ("Area",)), "Phase Shot": ("Escape", ("Poke", "Self-defence")),
              "Pact's Power": ("Burst", ()), "Dimension Door": ("Escape", ("Engage",))},       # Roster job tags
    "Zhari": {"Boarding Swing": ("Engage", ("Burst",)), "Hogtie": ("Lock-down", ("Poke",)),
              "Ricochet": ("Waveclear", ("Poke",)), "Cannonade": ("Area", ("Lock-down",))},       # Roster job tags
    "Uma": {"Thick Hide": ("Self-defence", ()), "Hoofquake": ("Peel", ("Self-defence", "Area")),
            "Bull Rush": ("Engage", ("Lock-down",)), "Stampede": ("Engage", ("Area", "Lock-down"))},   # Roster job tags
    "Crucible": {"Stoking Blaze": ("Self-buff", ()), "Forge Drop": ("Lock-down", ("Area", "Waveclear", "Peel")),
                 "Searing Lava": ("Anti-heal", ("Burst",)), "Molten Pour": ("Zone", ("Area",))},     # Roster job tags
    "Hildy": {"Shatter": ("Shred", ("Poke",)), "Runic Ritual": ("Waveclear", ("Area",)),
              "Mason's Mark": ("Mobility", ("Engage", "Escape")), "Spirit Break": ("Shred", ("Lock-down",))},  # Roster
    "Flynn": {"Lasso": ("Lock-down", ("Engage",)), "Trap Net": ("Lock-down", ("Area",)), "Outrun": ("Mobility", ()),
              "Corral Herd": ("Engage", ("Area", "Lock-down")), "Short Rope": ("Peel", ()),
              "Sharpslinger": ("Poke", ()), "Scramble": ("Escape", ()),
              "Here Marcy!": ("Engage", ("Self-defence",))},       # Roster job tags, both forms
    "Vyx": {"Overcast": ("Poke", ("Siege", "Area")), "Electrocution": ("Lock-down", ("Poke",)),
            "Tailwind": ("Mobility", ("Waveclear", "Escape")), "Perfect Storm": ("Burst", ("Siege",))},   # Roster job tags
    "Perra": {"Talon Strike": ("Self-buff", ("Waveclear",)), "Chi Guardian": ("Burst", ("Waveclear",)),
              "Wingbeat": ("Escape", ("Peel",)), "Sky Dive": ("Engage", ("Burst", "Area"))},       # Roster job tags
    "Szaro": {"Fang Bullets": ("Waveclear", ("Self-buff",)), "Pinpoint": ("Lock-down", ("Peel",)),
              "Shed Skin": ("Escape", ()), "Scout's Edge": ("Mobility", ("Self-buff",))},          # Roster job tags
}

# Item builds (Dan, Dec 15 design chat, handoff part A): every launch Hero's build from the Hero Roster's "Build and
# skill order" table for its first position - the early buys, then the core, then the finish, bought in that order.
# The starter and the Vital Tonic are bought separately at the start (brain.starter_of); Junglers keep Hunter's
# Knife and Supports keep Beggar's Purse all game, so their lists hold one Tier 2 fewer. Situational swaps in the
# Roster ("Wound Fester in place of Reaper's Scythe against healers" and the like) are not modelled.
# Second positions: draft.POSITION_BUILDS.
import os as _os
BUILDS_O2 = {
    "Szaro": ["Long Sight", "Hip Dagger", "Storm Gauntlet", "Giant's Blade", "Longbow of the Marches", "Bloodthirst",
        "Trollhunter's Edge"],          # ADC (Year 1 Summer; Roster)
    "Perra": ["Squire's Sword", "Hip Dagger", "Beastbane Harness", "Bloodthirst", "Trollhunter's Edge",
        "Duelist's Sash"],          # Jungle, AD build (Year 1 Summer; Roster); every game rolls AD or SD: draft.py
    "Vyx": ["Crystal Essence", "Focus Charm", "Echo Stone", "Archmage's Orb", "Spellshredder", "Last Stand",
        "Soul Drinker"],          # SDC (Year 1 Summer; Roster)
    "Flynn": ["Flowing Cape", "Warhorn of Marching", "Pit Fighter's Belt", "Guardian Banner", "Shepherd's Crook"],   # Support (Year 1 Spring; Roster)
    "Hildy": ["Witchbane Needle", "Beastbane Harness", "Spellshredder", "Archmage's Orb", "Last Stand"],   # Jungle (Year 1 Spring; Roster)
    "Crucible": ["Squire's Sword", "Chainmail", "Pit Fighter's Belt", "Titan Carapace", "Resilience", "Duelist's Sash",
        "Guardian Banner"],          # Tank (Year 1 Spring; Roster)
    "Allegro": ["Healer's Charm", "Saint's Reliquary", "Guardian Banner", "Shepherd's Crook", "Echo Stone"],          # Support
    "Bluffstone": ["Crystal Essence", "Focus Charm", "Echo Stone", "Archmage's Orb", "Spellshredder", "Focused Fury",
        "Soul Drinker"],          # SDC
    "Dorla": ["Focus Charm", "Field Rations", "Echo Stone", "Saint's Reliquary", "Shepherd's Crook", "Archmage's Orb"],          # Support
    "Elowen": ["Kobold Cleaver", "Crystal Essence", "Echo Stone", "Warhorn of Marching", "Shepherd's Crook",
        "Spellshredder"],          # Support
    "Ghasha": ["Beastbane Harness", "Bloodthirst", "Pit Fighter's Belt", "Warded Bulwark"],          # Jungle
    "Grimstag": ["Barbed Gauntlet", "Magic Talisman", "Titan Carapace", "Warded Bulwark", "Warhorn of Marching", "Resilience",
        "Duelist's Sash"],          # Tank
    "Hester": ["Healer's Charm", "Focus Charm", "Saint's Reliquary", "Echo Stone", "Shepherd's Crook", "Guardian Banner"],          # Support
    "Ivar": ["Beastbane Harness", "Backstabber's Blade", "Giant's Blade", "Reaper's Scythe"],          # Jungle (Dan, Dec 15: Jungle/ADC; ADC build in draft.py)
    "Jiao": ["Beastbane Harness", "Backstabber's Blade", "Reaper's Scythe", "Blink"],          # Jungle
    "Kairon": ["Focus Charm", "Crystal Essence", "Echo Stone", "Archmage's Orb", "Saint's Reliquary", "Spellshredder"],          # Support
    "Lilith": ["Stiletto", "Beastbane Harness", "Backstabber's Blade", "Reaper's Scythe", "Trollhunter's Edge"],          # Jungle
    "Maelyn": ["Hearty Charm", "Focus Charm", "Echo Stone", "Titan Carapace", "Scorching Staff", "Warded Bulwark",
        "Resilience"],          # Tank
    "Mara": ["Hip Dagger", "Hobbling Bolt", "Storm Gauntlet", "Longbow of the Marches", "Giant's Blade",
        "Trollhunter's Edge", "Bloodthirst"],          # ADC
    "Miyabi": ["Squire's Sword", "Pit Fighter's Belt", "Trollhunter's Edge", "Duelist's Sash", "Titan Carapace", "Bloodthirst"],   # Tank (Dan, Dec 15: Tank/Jungle; Jungle build in draft.py)
    "Nadaar": ["Chainmail", "Barbed Gauntlet", "Titan Carapace", "Resilience", "Pit Fighter's Belt", "Warded Bulwark",
        "Guardian Banner"],          # Tank
    "Nia": ["Beastbane Harness", "Shadow Cloak", "Spellshredder", "Archmage's Orb"],          # Jungle
    "Ormund": ["Hearty Charm", "Focus Charm", "Titan Carapace", "Blink", "Resilience", "Guardian Banner",
        "Warded Bulwark"],          # Tank
    "Puck": ["Hearty Charm", "Healer's Charm", "Shepherd's Crook", "Guardian Banner", "Blink",
        "Saint's Reliquary"],          # Support
    "Qadir": ["Crystal Essence", "Spell Siphon", "Archmage's Orb", "Echo Stone", "Spellshredder", "Soul Drinker",
        "Last Stand"],          # SDC
    "Rev": ["Crystal Essence", "Iron Will", "Soul Drinker", "Titan Carapace", "Blink", "Resilience",
        "Archmage's Orb"],          # Tank
    "Rhomir": ["Crystal Essence", "Focus Charm", "Echo Stone", "Archmage's Orb", "Spellshredder", "Last Stand",
        "Soul Drinker"],          # SDC
    "Seira": ["Crystal Essence", "Kobold Cleaver", "Archmage's Orb", "Storm Gauntlet", "Spellshredder", "Echo Stone",
        "Last Stand"],          # SDC
    "Syrelle": ["Witchbane Needle", "Beastbane Harness", "Shadow Cloak", "Archmage's Orb", "Focused Fury"],          # Jungle
    "Thalia": ["Long Sight", "Hip Dagger", "Giant's Blade", "Storm Gauntlet", "Trollhunter's Edge", "Bloodthirst",
        "Longbow of the Marches"],          # ADC
    "Torvar": ["Beastbane Harness", "Bloodthirst", "Resilience", "Reaper's Scythe"],   # Jungle; Dec 18: Resilience for Duelist's Sash
    "Uma": ["Hearty Charm", "Chainmail", "Titan Carapace", "Warhorn of Marching", "Resilience", "Guardian Banner",
        "Warded Bulwark"],          # Tank
    "Vaelos": ["Crystal Essence", "Witchbane Needle", "Archmage's Orb", "Echo Stone", "Spellshredder", "Last Stand",
        "Soul Drinker"],          # SDC
    "Wickward": ["Hip Dagger", "Squire's Sword", "Giant's Blade", "Storm Gauntlet", "Trollhunter's Edge",
        "Longbow of the Marches", "Bloodthirst"],          # ADC
    "Yago": ["Squire's Sword", "Hearty Charm", "Beastbane Harness", "Pit Fighter's Belt", "Duelist's Sash",
        "Titan Carapace", "Resilience"],          # Jungle (Dan, Dec 18; was his Tank build)
    "Zhari": ["Hip Dagger", "Squire's Sword", "Bloodthirst", "Storm Gauntlet", "Giant's Blade", "Trollhunter's Edge",
        "Warded Bulwark"],          # ADC
}

O2_LANES = [("Grimstag", "left"), ("Mara", "left"), ("Vaelos", "mid"), ("Rev", "right"), ("Allegro", "right")]
# Dan, Dec 11: Mara + Grimstag and Rev + Allegro; Mara and Rev are their lanes' farmers.
FARMERS = ("Mara", "Rev")
O2_JUNGLER = "Lilith"

# Power spikes (Dan, Dec 11: Rev and Vaelos late; Grimstag, Lilith and Mara early/mid; Allegro early). The marks are
# Claude's picks: early = level 6 (ultimate), early/mid = 2 items, late = 3 items. Before its spike a laner farms
# first (o2/brain.py farm_first).
SPIKES = {"Allegro": ("level", 6), "Grimstag": ("items", 2), "Lilith": ("items", 2), "Mara": ("items", 2),
          "Rev": ("items", 3), "Vaelos": ("items", 3)}

# Dan, Dec 13: until real power curves are measured, a new Hero borrows the mark of the closest existing Hero by its
# Roster spike label, so it behaves like something already tested. Early -> Allegro's level 6; Early/Mid and Mid ->
# Grimstag/Lilith/Mara's 2 items; Mid/Late and Late -> Rev/Vaelos's 3 items (a Late carry also gets their farm
# priority). Claude's pairing; temporary.
SPIKE_INTERIM = {"Early": ("level", 6), "Early/Mid": ("items", 2), "Mid": ("items", 2), "Mid/Late": ("items", 3),
                 "Late": ("items", 3)}


def _interim_spikes():
    import json
    path = _os.path.join(_os.path.dirname(_os.path.dirname(__file__)), "data", "dragnarok_heroes.json")
    try:
        heroes = json.load(open(path))["heroes"]
    except (OSError, ValueError, KeyError):
        return {}
    return {n: SPIKE_INTERIM[h["power_spike"]] for n, h in heroes.items()
            if n not in SPIKES and h.get("power_spike") in SPIKE_INTERIM}


SPIKES.update(_interim_spikes())
