# Project O2: project log

Read this first in every new session, with the Project O2: Rules doc. Newest entries at the bottom.

## Phase 1: the map in motion (signed off by Dan, Dec 8 2026)
- Commit 4d04fbc. Map, walls, nav (grid A* + straightening), 0.1 s clock, Heroes walking, trooper waves.
- Trooper speed 5.5 m/s (Dan).

## Phase 2: health, damage and the lane (built Dec 8 2026, awaiting Dan's sign-off)
Decisions (Dan, Dec 8): League of Legends style basic attacks; League range ratios at 1 League unit = 0.021 m
(map and speeds unchanged; melee 2.6 m, ranged 11.5 m, structures 15.75 m); attack speed from Roster fire rate
mapped onto 0.55-0.75, damage per hit keeps Roster DPS; souls from last hits only (close 120, ranged 160,
+3% every 2 min); levels from souls earned, cap 18, table in o2/world.py; troopers use League minion target
priority (wiki list), incl. call for help; Tier 1 2,400 / Tier 2 4,800, 5 items max, no capstones, sell for
half, no upgrades (Phase 7); starting souls 600, not counted toward levels.
Built: o2/world.py (simultaneous ticks: decide, damage, move), data/test_heroes.json attack stats,
tests/test_phase2.py (23 tests), tools/phase2_demo.py -> out/phase2_*.
Not built yet (said in the report): Hero decisions (Phase 5), attack wind-up and projectile travel, unit
collision, Hero kill bounty, enemy-base damage rule, two call-for-help details (champion blocking a minion's
path; ignored while minions hit a turret).
Placeholders: trooper attack rate 1/s, structure radius 3 m, close trooper reach 2.6 m, aggro memory 2 s,
attack-move leash 12 m.
