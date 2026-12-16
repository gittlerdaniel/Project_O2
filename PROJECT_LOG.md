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

Phase 2 signed off by Dan, Dec 8 ("ok cool phase 3").

## Phase 3: jungle and objectives (built Dec 8 2026, awaiting Dan's sign-off)
Decisions (Dan, Dec 8): camp timers start when a camp is cleared; Basilisks spawn once at 4:00; a den kill
stacks every killing-team Hero within 20 m (max 3, +4% damage dealt, -3% damage taken until resists exist,
lost on death, end at 22:00); Tithe = 3 s on it, no enemy Hero within 10 m, damage interrupts; monster
numbers (placeholders) Small 300/12, Medium 700/25, Large 1800/45, Basilisk 2500/40, Manticore 12000/100,
Tarrasque 20000/160 (HP / dps), all reset if pulled past a 12 m leash; Tarrasque burn 3%/s for 3 s; Hero kills
300 + 125 per victim level above 1, bounty 25% of the lead over the 12-Hero average (max 1,500), OVERDRIVE
assist table. Kept from OVERDRIVE's engine: Tithe 2,000 + 100/round x1.25 behind, Manticore 3,000 +
100/round, buff 6 min, back 6/8/10 min (its engine's 3/4/5 rounds). Stray souls to the last hit: Claude's
reading, to confirm with Dan. Tarrasque revive at 50% health where the Hero fell: Claude's placeholder.
Built: o2/world.py Phase 3 section, tests/test_phase3.py (13 tests; 52 total), tools/phase3_demo.py.
Known: monsters are tuned for Heroes with abilities and items; with basic attacks only, the Manticore costs a
team 3 deaths and the Tarrasque wipes a full team; a no-sustain jungler falls far behind laners.

Phase 3 signed off by Dan, Dec 9, with changes: Large camps first spawn at 8:00 (was 10:00); Basilisks spawn
at 6:00 (was 4:00, still end 22:00); Stray souls to the last hit (confirmed); Tarrasque revive at 75% health.
Monster numbers stay as they are until abilities and items exist. Tithe payout change pending Dan's answers.
Dec 9 (Dan): phase order is now 4 Abilities, 5 Items, 6 Decisions, 7 Full games, 8 O2 characters, 9 viewer.
Items will be new, a mix of Deadlock and League items. Tithe: 5 s channel; 700 to the taker, 500 to each
teammate (3,200, flat); x1.2 if behind. Test Heroes use their OVERDRIVE kits for Phase 4.
Dec 9 (Dan): level cap 16; soul table squeezed (level 6 still 4,000, level 16 = 23,800):
0, 500, 1,150, 1,950, 2,900, 4,000, 5,250, 6,700, 8,300, 10,050, 11,950, 14,000, 16,200, 18,600, 21,100, 23,800.
AD scaling reads the basic attack hit (League style). Stamina drain -> +10% slow (Manzo Aura Farm T1 20->30%,
Cyrus Solar Flare T1 30->40%). Phase 4 kit rules in the Build Plan.

## Phase 4: abilities (built Dec 9 2026, awaiting Dan's sign-off)
Built: o2/kits.py (all 24 test-Hero abilities, Roster numbers per tier, conversions and PLACEHOLDERS marked),
o2/abilities.py (damage types, % resists that multiply + shreds, stun/root/disarm/slow/knock-up/knockback/pull/
unstoppable, barriers, buffs, bleeds, lifesteal, cones, projectiles, delayed blasts, dashes/leaps, tethers,
traps, auras, channels, charges, League-style ability points), world.py tick: targets -> abilities -> basic
attacks -> all damage -> crowd control and heals -> movement. Chance rolls are fixed by events (mirror-safe).
Zero-length aims use the unit's facing. tests/test_phase4.py (32 tests; 84 total). tools/phase4_demo.py.
Placeholders: leap 0.6 s, pull 0.3 s, recoil 0.25 s, kick line 2 m wide, trap trigger 1 m, Pressure Relief cone
6 m wide and 4 m shove, projectile hit radius 1 m. Simplifications: dashes stop at walls; abilities never hit
structures; only enemy Heroes spring traps; casters can move (not attack) while channelling.

Phase 4 signed off by Dan, Dec 9 (made-up test numbers stand; real O2 characters will replace the test Heroes).

## Phase 5: items (built Dec 9 2026, awaiting Dan's sign-off)
Doc: "Project O2: Items (draft)" (artifact 19d5d46f-872b-4161-a323-acf3857ab93b), with Dan's renames.
Rules (Dan, Dec 9): 15 Tier 1 (2,400) + 15 Tier 2 (4,800); 5 items max; no duplicates; sell for half; cooldown
reduction adds, capped at 40%; no limit on actives. Built: o2/items.py (data), o2/itemsys.py (buy/sell, stats,
passives, actives: haste, cleanse, blink, stasis/untouchable, banner; healing cut; triggers), hooks in
abilities.py and world.py. tests/test_phase5.py (43 tests; 127 total). tools/phase5_demo.py.
Open: where Heroes may buy (buying works anywhere for now).
Phase 5 signed off by Dan, Dec 9. Shops answered: in base plus one neutral shop in each lane near the centre.

## Phase 6: decisions (plan approved Dec 9 2026; built in 4 steps, each signed off)
Dan, Dec 9: ratings 75 in rules tests, 80 vs 70 in the skill test, seeded random 70-80 per player in demo and
full games. Fog of war: Heroes and structures see 28 m, troopers 20 m, walls block sight; brains use only what
their team sees plus last-seen positions. Recall: 8 s standing still, cancelled by damage or crowd control,
lands at the Mainframe. Lanes: left Manzo + Cyrus, mid Krixx, right Zofia + Okafor, jungle Nyra.

### Step 6a: laning (built Dec 9 2026, awaiting Dan's sign-off)
Engine: o2/vision.py (fog of war every 0.5 s, last-seen memory; recall; shop locations: base within 15 m or a
lane shop within 8 m, anywhere=True only for test scripts). Hero rating (default 75).
Brain: o2/brain.py (decides every 0.5 s, last hits every tick): shop, step out of trooper aggro, back under 30%,
recall to shop when the next item is affordable and the wave is clear, kill attempts (3 s burst), trades, pokes
(never with enemy troopers within 11.5 m), last hits, stand behind own wave and never in enemy structure range.
PLACEHOLDER last-hit curve: rating 45 -> 50%, 98 -> 95% (75 -> 75.5%).
Engine fixes found by the mirror test: (1) deaths now wait until every hit of the tick has landed (a kill's
level-up health used to save the killer from that same tick's hits); (2) trooper queueing tolerance (spawn gap
1.5 m sat exactly on the 1.5 m rule); (3) Team B paths are found in Team A's frame and turned back (the path
finder broke ties one way); (4) a cancelled recall left the Hero stuck in recall mode.
Proof: tests/test_phase6_engine.py (9) and tests/test_phase6a.py (8); 144 total. The mirrored 10-minute game is
exact (every Hero and trooper, every tick). 80-rated team out-farmed 70 in all 4 seeds tried.
Known weak spots: farm is low next to League pros; mid Krixx is a poke war (skillshots can't be dodged); about a
third of dips under 30% end in a death before the recall.
Output: out/phase6a_game.txt, out/phase6a_skill_80_vs_70.txt (tools/phase6a.py).
Dan's 6a review (Dec 9): rest looks good; add dodging, raise last hitting, split ratings into skills, back safer.
Built Dec 9: five skills (Last hitting, Aim, Dodging, Fighting, Positioning; 45-98; default = overall rating;
seeded_skills() gives overall +/- 0-5 for demo and full games). Last-hit curve 45 -> 70%, 70 -> 87%, 80 -> 92%,
98 -> 99%. Dodging (o2/abilities.py dodge_chance): projectiles (Detain, Anchor Bolt, Broadside Blast, direct hit
and area) and abilities with a wind-up (Splinter Spin, Frost Foam, Freight Drop, Flashover, Harsh Discipline,
Dread Tide). Chance = room x skill; room = moved / (moved + need), moved = speed x time before it lands (0 when
rooted, stunned, tethered or moved by force); skill = 0.6 + (Dodging - Aim)/53 x 0.6 (PLACEHOLDER). A dodge is a
roll; the Hero doesn't actually move. World.dodging switch, off only in the Phase 4/5 rules tests.
Two 75s: Broadside Blast 36% dodged at 30 m, 17% at 8 m; Anchor Bolt 24% / 9%; Detain 46% / 28%.
Brain: Fighting skews its read of a fight (45 -> +/-30%, 98 -> +/-5%, PLACEHOLDER); Positioning sets when it backs
off (enemy burst that can reach it >= 130% of its health at 45, 96% at 75, 70% at 98, PLACEHOLDER); walks toward
its tower; recalls only with no enemy Hero able to reach it in sight; simple escapes (leap, launch, Krixx's jet,
Blink) when about to die with an enemy on top of it. Ranged Heroes move toward the trooper about to die.
149 tests pass; mirror exact; 80 beat 70 on last hits and souls in all 4 seeds.
Still weak: mid Krixx's test kit out-pokes regen (about 2,700 damage in 10 min vs 1,200 regen), so mid recalls
about 21 times; 59% of enemy troopers last-hit, the misses mostly from Heroes being away, fighting or dead.
Dan (Dec 9): mid's poke war is fine as a matchup (two artillery mages); 2-1-2 plus a jungler should let side lanes
roam to help mid later. Placeholders for Dodging/Fighting/Positioning stay for now. Benchmark farm on real games.
Smarter laning built: while an enemy Hero has a poke ready that reaches it, a laner waits out of reach (up to 20 m
back) and steps in only for a trooper about to be last-hittable. Mid still has no safe farming spot: the Krixx
farm 15-20 m apart and Broadside Blast reaches 37 m, so mid stays a poke war (kit left as is).
Farm benchmark (web, Dec 9): League max is about 107 CS per solo lane by 10:00; pro laners commonly 70-90 at 10
(e.g. 2015 LCS: 82, 88, 71, 46). No comparable Deadlock "share of wave taken" stat found (trackers give creeps/min
for public ranked only). O2 now: 60% of enemy troopers that died were last-hit by Team A in the mirror game.
Skill test is now 8 fixed seeds (one 10-minute game is noisy): 80 ahead on souls in 6 of 8, +2,177 souls and +8.4
last hits on average. Over 16 seeds: ahead in 12, +2,175 souls, +12.6 last hits.
Step 6a signed off by Dan, Dec 9. Farm target for now 70-80% of enemy troopers that die; retune after jungle and
roaming (6b-6d). Dan: use recent data for benchmarks (2015 data is a last resort); added to the Rules doc.

### Step 6b: jungle and objectives (in progress, Dec 9 2026)
Dan, Dec 9: dens per the original plan (pairs take their own-half den; mid and the jungler take the centre den;
Claude had first misread the map and said there was no centre den - there is, at (176, 220)). Between 75% and
90% strength a team waits and re-checks; mirror need not be exact, side choice must not matter significantly;
Tarrasque spawns at 22:00 but should be hard to take until about 28:00.
Built: o2/teamplan.py (team plan every 2 s, contest check with hysteresis, objective calls, monster kill check,
toughest Hero hits first; jungler: Hunter's Knife, nearest camps with abilities, recall under 35%, ganks,
invades; laners take the small camp by their lane). Every Hero now heals to 95% in base before leaving (a 6a
oversight: Heroes used to walk out of base at about 40%).
Findings: jungle is farmable with abilities (Nyra 4.6k-5.2k souls by 10:00). 30-minute games run in about 80 s.
Tarrasque falls 22:19-24:14 in every game (target: hard until about 28:00). Side: Team B ahead on souls in 12 of
16 games (6/8 seeded, 6/8 all-75; mean gap about 3.8k-13k souls); B takes nearly every Tithe, A most
Manticores (B's strongest pair lanes beside the Tithe, A's beside the Manticore).
Lane-swap test (Dan, Dec 9): with the same pairs in the same physical lanes (swap_b=True in tools/phase6a.py),
16 games of 30 minutes split 8-8 on souls (all-75: 4-4; seeded: 4-4); the mean gap is about 2.5k souls. The
earlier Team B lean came from lane assignment, not the map. Games are very one-sided: the leading team usually
takes nearly every objective (gaps often 30k-60k souls, kills as lopsided as 16-0).
Tarrasque (Dan, Dec 9): 54,000 health, 100 damage a second, resist by living attackers within 20 m (6 -> 0%,
5 -> 20%, 4 -> 40%, 3 or fewer -> 60%; shreds still subtract). A rule for enemies standing near it is left for
6c. Measured team damage: about 870-1,030/s at 22:00, 1,010-1,170/s at 28:00 (only ~15% growth 22 -> 28).
Bugs found and fixed while testing takes: (1) the nearest Hero pulled monsters instead of the toughest; now the
group gathers at a staging spot, the toughest Hero pulls, the rest join once it holds aggro; (2) Heroes left a
"go" objective to shop; (3) the personal "enemy burst could kill me" retreat fought the team task every 0.5 s
(Heroes walked back and forth); team tasks now come first, only health under 30% overrides them; (4) a 6a bug:
after a knockback or pull cleared a Hero's path, _goto thought it was still walking and never re-ordered it,
so it could stand still for minutes.
Status: in 8 games (32 min) no Tarrasque fell yet. Takes now start (e.g. 28:08 in one game, down to 25,653) but
the other team calls "go" at the same time and both pile on; real fights there are 6c's job.
Clean Tarrasque test (Team B removed at the mark, Team A sent with all six; seeds 41-43). One more bug fixed first:
the "toughest Hero" was judged on current health, so once the tank was hurt the others stopped hitting; now
everyone hits once the monster is on any of them. Results: at 25:00 takes of 62-81 s, 2-3 deaths; at 28:00
50-107 s, 1-3 deaths; at 30:00 about 48-52 s, 1-3 deaths (one 30:00 run had the take already under way).
Planned was about 49 s at 28:00 with no deaths, so 54,000 / 100 is somewhat over target.
Tarrasque 45,000 / 90 (Dan, Dec 9). Clean test at 25:00: 50-86 s takes, 2-3 deaths. Eight normal games: taken in
all 8, at 23:16, 23:16, 24:56, 25:15, 25:58, 26:24, 28:04, 28:55 (median about 25:30); the team that took it was
ahead on souls in all 8; 2-4 Heroes died to it per game.
Tarrasque 50,000 / 95 (Dan, Dec 9). Same 8 games: taken in all 8 at 23:52, 24:25, 25:16, 25:37, 27:02, 27:10,
27:24, 27:34 (median about 26:20); the taker was ahead on souls in 7 of 8; 0-3 Heroes died to it per game
(1.4 on average, down from 2-4).
6b proof (Dec 9): tests/test_phase6b.py (5 tests; 155 total). Contest at 90%+ and concede under 75%, wait in
between, stay committed until under 75%; the Tarrasque check needs all six. In two 30-minute games each Nyra took
at least 75% of her own jungle's value and her team at least 85% (seed 0 log: 90-93% Nyra, about 95% team, the
enemy Nyra about 1%); every objective had each answering team's call by the time it appeared. Stray kills now
log the killer's team. Log: out/phase6b_game.txt (tools/phase6b.py). 6c split into 6c-1, 6c-2, 6c-3 (Dan).
Step 6b signed off by Dan, Dec 9.
Ability points (Dan, Dec 9; replaces Phase 4's lowest-tier-first): fixed skill order per character (kits.py
SKILL_ORDER; default slot order until Dan approves the test Heroes' orders); levels 1-3 unlock the basics; basic
T2 needs level 4, T3 level 7; the ultimate unlocks at 6 and always takes T1/T2/T3 at 9/12/15; main ability +
ultimate maxed at 7, everything at 16. Power spikes: a set profile per character plus a measured one; spikes tied
to ability tiers. 155 tests pass.
Test Heroes' skill orders set (Dan, Dec 9): Manzo Aura Farm > Freight Drop > Discipline; Cyrus Pressure Relief > Radiation Throb > Revel; Krixx Broadside Blast > Anchor Bolt > Skarn Inkjet; Zofia Forward March > Detain > Diplomatic Immunity; Okafor Smoke Eater > Splinter Spin > Frost Foam; Nyra Reprimand > Staggering Blow > Rising Palm. Test Heroes only; the O2 characters get their own. 155 tests pass.
Structures heat up on Heroes (Dan, Dec 9; League's rule, checked on the community wiki): +40% of base per
consecutive shot on a Hero, up to +120%, reset 3 s after the last shot on a Hero; not reset by switching
targets. Base structure damage is preliminary, set with the O2 characters. Phase 2 timing tests updated (Manzo
now dies to the 5th Pillar shot at 4.1 s instead of the 7th at 6.1 s). 6c-1 rules agreed (Build Plan).

### Step 6c-1: small fights (built Dec 9 2026, awaiting Dan's review)
o2/fights.py: one call per group every 0.5 s (start at 1.1, leave under 0.8, defenders fight back), picks (target
no ally can reach within 5 s, 2+ attackers within 5 s whose burst beats it), fastest-kill focus with 30%
hysteresis, chase limits (25 m; picks 40 m; stop 4 m outside enemy structure range unless a dive is allowed),
dives (3+ with the kill, or 2 on a target under 30%), retreat toward the nearest own structure, Fighting skill
skews the group's read (mirror-safe roll). The old laning "kill attempt" is replaced by fights.
Fixes found on the way: Heroes retried recalls under enemy towers and stood still (recalls now wait until out
of tower range and 2 s after damage); any Hero outside a fight walks out of enemy structure range at once.
Fight lab (tools/fightlab.py, 10-20 seeds): stronger side wins (3v2 the smaller side won 0-1 of 10 either way);
unforced mirror even; focus beats spread (spreading side opening: focus side kills 45-39 vs 15-49 against a
focusing mirror); retreating saves Heroes (12 vs 20 deaths). Open: whoever opens a mirrored 3v3 wins 16/20;
picks succeed 25-48% in full games (mostly the target's help arriving).
6a tests adjusted: allowed dives counted apart; 0.5 s per game allowed for being pushed in; skill test 16 games
(80 ahead on souls in 11 of 16 before the last fixes). tests/test_phase6c1.py (5 tests); 161 pass.
6c-1 expanded (Dan, Dec 9, option b): the opening and the brawl. Reactions on the tick something happens (hit,
locked down, enemy engage starts); a menu of moments: peel (teammate locked down or low with a diver on it),
punish (enemy over-extended after a missed engage or with its engage spent), follow up (enemy locked down); an
attacker caught out gets out; abilities fire on whoever is in reach. Fighting skill sets the chance to read a
moment (60% at 45, 95% at 98; PLACEHOLDER). Fight lab after: mirrored 3v3 attacker wins 13 of 20 (was 17), kills
44-14 (was 49-10); defenders now use Freight Drop 8/20 (was 5), Solar Flare 8/20 (was 2), Tether 10/20 (was 4).
Fight-lab level bug fixed (kills re-levelled Heroes down). Readable fight logs: tools/fightlog.py ->
out/phase6c1_fights.txt. tests/test_phase6c1.py: 8 tests (two bars lowered and noted in the tests: 2v1 health gap
and focus vs spread, both narrowed by the faster defenders).
NOT PASSING at this commit (asked Dan): 6b team jungle share 84.5% vs the 85% bar; 6a skill test 80 ahead on souls
in 9 of 16 vs the 10 bar (totals still +71 last hits, +14,655 souls; ahead on last hits 11 of 16).
Dan, Dec 9: lowered bars approved (6b team jungle share 80%; 6a skill 9 of 16). All 164 tests pass.
Step 6c-1 signed off by Dan, Dec 9.

## Step 6c-2: teamfights and contested objectives (in progress, Dec 9)
Built: vision dodge factor (x1.25 seen 2 s, x0.75 from fog); roles in fights (Frontliner peels, Assassin dives the
back line with its engage up and a teammate near, Bruiser hits what is close, back line hits what is in range and
stands behind its front line at the edge of its range, at least 6 m back; Support heals/buffs first); groups of 3+
start only with an engage ready; contested objectives: fight first, take after; roaming (a laner with no wave to
farm and a safe lane walks up to 15 s, Support 20 s, to jump an exposed enemy next to a teammate when the two of
them are 1.1+ there; ends on a kill, 4 s out of sight, 25 s, or the enemy reaching its structures).
Fight lab: new formation option (back line 6 m behind, Assassin 3 m). 20 fights each, 40 s:
6v6 mirror no opener A 1 / B 5 / even 14, kills 73-77; 6v6 A opens A 5 / B 10 / even 5, kills 61-68;
6v5 bigger side wins 20/20, kills 79-4; 5v5 mirror 2/2/16. Deaths in 20 6v6 fights: Manzo 31, Okafor 34, Nyra 37,
Krixx 19, Cyrus 6, Zofia 2. Damage taken share: Nyra 20.3, Manzo 18.9, Okafor 16.7, Krixx 15.2, Zofia 14.9, Cyrus 14.0.
16 thirty-minute games (lane swap): Manticore A 20 / B 13, Tarrasque A 9 / B 4 (taken 23.3-29.9 min, all uncontested);
team ahead on souls at 30 min: A 11 / B 5; kills A 416 / B 314. Team behind at 15 min took a major objective after
15 min in 8 of 16. Souls gap at 15 min 4%-37%. Roams 385 (24 a game), 110 with a kill or assist (29%), about 3% of
Hero time. Sight factor on dodge rolls: seen 1317, normal 1133, fog 369.
NOT PASSING (asked Dan): 6b jungle test seed 61 - A Nyra 71% of her jungle (bar 75%), B team 75% (bar 80%), B Nyra
62%. OPEN: Team A lean in full games (11 of 16; was 8-8 in 6b) - not yet explained.
tests/test_phase6c2.py: 3 tests (bigger team wins, mirror even, back line dies less).
Dan, Dec 9: roams as they are (29% with a kill or assist) are fine for now; more should fail than succeed on kills.
Later: how often a team roams should depend on how aggressive its composition is, and a roam can pay off by
costing the enemy farm even with no kill (measure that, not only kills).
Side-lean check (Dan asked, Dec 9). 48 thirty-minute games: B lanes swapped 16 (A ahead at 30 min 11), A lanes
swapped 16 (A ahead 7), no swap / exact mirror 16 (A ahead 6). By side: A ahead in 24 of 48 - side is fair.
The lean in the B-swap set comes from the lineup: the team playing its usual lanes was ahead in 20 of 32 swap games.
Map fact behind it: the Manticore (99, 220) is beside Team A's left lane and Team B's right lane; the Tithe
(253, 220) the other way round. In the 16 mirror games Team A (Manzo/Cyrus beside the Manticore) took it 32 times,
Team B (Zofia/Okafor beside it) 3 times; Tarrasque A 6 / B 10; kills 524-517. tools/phase6a.py: swap_a option.
Jungle check: in 6b test game 61 each jungler spent about 7 minutes standing at a contested objective, not hitting
it and not fighting (A 414 s, B 406 s); before 6c-2 jungler objective time was 110-350 s a game. Fights take only
12-27 s of her game. Cause: fight first, take after - both teams wait for a fight that the fight rules never start
(under 1.1, or no engage ready). Asked Dan how stand-offs should end.
Objective split by side, 16 mirror games (Dan asked about the Tithe, Dec 9): Manticore A 32 / B 3; Tithe A 6 /
B 42 (souls from it A 21,120 / B 149,120, about +8,000 a game to B); Basilisks A 28 / B 28; Tarrasque A 6 / B 10.
Manticore (3,000+ souls and a 6-minute push buff, about 2 a game) and Tithe roughly cancel in souls; the Manticore's
edge is its buff. Souls ahead at 30 min: B 10 / A 6; kills 524-517.
Soulless Manticore trial (Dan's idea, Dec 9), 16 mirror games each, same seeds. Current rules: souls ahead at 30 min
B 10 / A 6, average gap B +3,815; Manticore A 32 / B 3; Tithe A 6 / B 42; Tarrasque A 6 / B 10; towers lost 16 / 16.
Manticore worth 0 souls (buff only): B 14 / A 2, average gap B +14,630; Manticore A 29 / B 5; Tithe A 8 / B 39;
Tarrasque A 2 / B 14; towers lost A 17 / B 16. Finding: the Manticore buff gains no towers yet - the brain has no
rule to group and push with it (6d). Not applied; asked Dan.
Dan, Dec 9: Manticore keeps its souls for now. 6d item: once pushing exists, test Dan's idea (Manticore = power buff,
fewer or no souls; Tithe = money) in steps: full, half, no souls; aim for a split close to even.
Dan, Dec 9: go ahead with fights outside lane by stakes and priority (1.1 stays for lane fights) and stand-offs:
poke while waiting; after about 20 s the even-or-stronger team starts the objective; the other side fights at a
lower bar the bigger the objective is, or leaves.
Stand-offs and contest fights built (Dec 9). Rules: at a contested objective a team waits and pokes when safe; after
20 s the team at 1.0+ strength there starts it and a team under 0.9 leaves for 30 s; when the enemy is hitting an
objective, a group fights to stop it at its stakes (Tarrasque 0.85, Manticore 0.95, dens and Tithe 1.0) with no engage
tool needed, and leaves if under that. 1.1 still rules fights elsewhere.
16 mirror games after: souls ahead at 30 min A 7 / B 9 (average gap 11%); Tarrasque A 8 / B 8 (was 6 / 10); Manticore
A 30 / B 4; Tithe A 3 / B 45; towers lost 16 / 16; jungler stands at contested objectives about 35 s a game (was
about 7 min); jungler share 78-91% of her jungle. Stand-offs: 27 started by priority, 28 left.
6b test games 61/62: jungler 87-89%, team 96-100%. tests/test_phase6c2.py: 4 tests (stand-offs end). All 169 pass.
Pre-sign-off checks (Dan, Dec 9: readable logs, look at the draws, save scripts and add tests). Readable logs:
tools/fightlog62.py -> out/phase6c2_logs.txt (a 6v6 teamfight, a den stand-off and a roam from a full game; calls now
show which group made them). Fixed from reading them: (1) a group judged only the enemies within 20 m of it, so a
lined-up back line 22 m away was missed (Team A read 3.47x in an even 6v6); now the whole linked enemy group counts;
(2) picks flickered FIGHT/RETREAT every tick when other enemies outweighed the attackers; a pick now needs the group
not to be outweighed; (3) roams could run past 25 s while the roamer was fighting (one lasted 54.5 s); roam endings
are now checked every team pass. Draws: the 6v6 mirror lab fights are exact mirrors trading evenly (e.g. 4-4), not
teams backing off. Fight lab after: 6v6 mirror A 2 / B 2 / even 16, kills 51-50; A opens A 14 / B 6, kills 68-27
(6c-1's 3v3 opener won 13 of 20); 6v5 20-0; 5v5 1 / 1 / 18. 16 mirror games: A 7 / B 9, gap 8%, Tarrasque 9 / 6,
jungler standing 32 s a game, jungler share 75-100% (median 87%), team 83%+. Scripts saved: tools/phase6c2_games.py,
phase6c2_fights.py, phase6c2_roles.py. tests/test_phase6c2.py: 6 tests (adds roams start, end in time and some pay
off; an enemy taking an objective draws a fight). NOT PASSING (asked Dan): 6b test game 61, Team B jungler 72% of
her jungle (bar 75%; team 84%, bar 80%); she spent about 5 minutes on objectives her team took. 170 of 171 pass.
Dan, Dec 10: jungler's own bar in the 6b test lowered to 70% (team stays 80%) - objective time costs camps.
Step 6c-2 SIGNED OFF by Dan, Dec 10 ("reads pretty good"). All 171 tests pass. Next: 6c-3 (abilities used for their
job: engage, peel, escape) - plan first.

## Step 6c-3: abilities used for their job (planning, Dec 10)
Baseline (tools/phase6c3_casts.py, 20 lined-up 6v6 fights, Team A opens): every ability is used as soon as it is
ready. Shields cast at 94-98% health in the first 2 s (Discipline, Diplomatic Immunity); Detain thrown in the first
2 s 95% of the time, Anchor Bolt 80%; Skarn Inkjet (escape) used as an opener about half the time; Flashover cast
with 0.2 enemies near on average; Dread Tide in the first 2 s 92%; about 400 failed casts while rooted or stunned.
Dan, Dec 10: each ability gets job tags set by hand (an ability may have more than one or two); one uniform keyword
system with one word per concept (OVERDRIVE had duplicates such as Blind and Disarm, Barrier and Shield), kept in a
glossary; ultimates and big area abilities wait for 2+ enemies or a kill (mostly team fights and objectives; a pick
can matter later in the game); the Fighting skill sets how well a Hero uses its abilities (a great player almost
never opens with an escape like Skarn Inkjet), placeholder 98 -> about 95% right, 45 -> about 55% (Dan doubts any
player will be as low as 45); proof: the job-rules team beats a use-everything team with the same Heroes in at least
14 of 20 fights.
Job tags agreed (Dan, Dec 10): one primary and any number of secondary tags per ability (kits.JOBS); glossary
sections "Effect keywords" and "Job tags" added to Project O2: Glossary. Built (6c3-wip branch, not merged):
o2/jobs.py (job rules, Fighting skill sets how often a Hero plays an ability right, escapes only with
Escape-tagged abilities), fightlab dump option, tools/phase6c3_fights.py and phase6c3_games.py.
RESULT, NOT PASSING: in lined-up 6v6 lab fights nobody opening, job rules lose to use-everything (5-6 wins to 13-15
of 20, either side); when one team opens, the opener wins whatever its rules (use-everything vs itself, B opening:
5-15). With every hold switched off the job rules tie (18-18 of 40), so holding is what costs it; each hold
(shields, finishers, 2-enemy ultimates) costs a little. Pick and dive set-ups came out identical for both.
16 full games (job rules one team, sides swapped half way): job-rules team ahead at 30 min 6 of 16, kills 450-519,
Manticore+Tarrasque 23-28. Reading: the sim doesn't yet reward holding an ability (nothing punishes a wasted cast).
Asked Dan how to go on.
Dan, Dec 10: do both - the light job rules now, and find what the engine is missing so holding pays (then rerun
the full rules). Light version (jobs.JOB_MODE = "light"): only Escape-tagged abilities are kept (for escaping);
ultimates wait for 2+ enemies or a kill; everything else fires when ready, at the focus or the nearest enemy in
reach. Light vs use-everything: lab 31 wins to 41 of 80 (8 even, close to noise); 16 full games: light ahead at
30 min in 9, kills 508-483, Manticore+Tarrasque 29-23. tests/test_phase6c3.py: 3 tests. Test changes: the 6a escape
test now uses Nyra's Rising Palm (Freight Drop isn't tagged Escape); 6c-1 focus-vs-spread and retreat tests run
40 fights instead of 20/10, same bars (at 40: focus 2.38x the mirror's kills; retreating 59 deaths vs staying 62;
the old casting 57 vs 63 - retreating saves little either way). Full suite: 174 pass.
6c-3 (a) measurements (Dan, Dec 10; tools/phase6c3_measure.py). Lab = 20 lined-up 6v6 fights, everyone uses
everything; games = 4 full 30-minute games with the light rules.
(1) burst: 95% (lab) / 79% (games) of Hero damage lands while the target is losing 20%+ of its health in 2 s - damage
comes in bursts, but right at the start of a fight. (2) wasted lock-down: 8% / about 0% of stun, root and knock-up
time lands on an already locked target. (3) combos: only 12% / 8% of skillshots are thrown at a locked target;
18-20% of skillshots are dodged. (4) dives: lab 13 s, games 91.5 s of a back-liner with a diver within 8 m; a
teammate within 15 m had a Peel ability ready 100% (lab) but only 10% (games) of that time. (5) chases (games): 193
of 236 deaths happen while running hurt, on average 1.6 s after starting to run; 36 Heroes ran hurt and lived.
(6) clumping (lab): 1.2 teammates and 0.2 enemies within 6 m of a fighting Hero - not packed.
6c-3 (a) build (Dan, Dec 10: "yes" to the plan): shields go up when 2+ enemies focus the Hero (or 1 while it is
locked down) as well as after losing 20%; skillshots wait up to 1.5 s for a teammate's ready lock-down that can reach
the same target (combos); peel held while a diver is near and uncommitted (already in the full rules); a trial
"leave earlier" rule (BAIL_EARLY: leave when the enemies' ready burst could kill, unless 1.5x ahead).
Results with full rules + these: lab 15 wins to 55 of 80 (switching off combos or leaving early alone doesn't fix
it); 16 full games: full rules ahead at 30 min 7 of 16, kills 493-510, Manticore+Tarrasque 22-29 (first full version
6 of 16; light version 9 of 16). Holding still doesn't pay. Working version set back to light; BAIL_EARLY off.
Asked Dan.
Time to kill (tools/phase6c3_ttk.py, 4 full games, 235 deaths): a Hero lives a median 2.7 s from its first Hero
damage to death (middle half 1.3-4.1 s); Okafor (Bruiser) 3.2 s, Zofia 2.4 s, Krixx 1.7 s.
Right-lane deaths: in no-swap games Okafor and Zofia take 187 of 235 deaths. Cause: the west lane is Team A's
Manzo + Cyrus against Team B's Okafor + Zofia (and the mirror in the east); 6a only tested pairs against their own
mirror. Seed 0: Manzo + Cyrus call a fight at 1:00 (level 1) at 1.14 strength, Okafor dies at 1:06 about 20 m from
his own structure; he dies 7 times in 9 minutes, each time 19-34 m from his structure, walking back to the same
spot after respawning. Asked Dan.
Research (Dec 10, recent data first): LCK 2025 Rounds 3-5, 145 games: average 32:42, 30 kills a game (gol.gg).
Deadlock ranked, Beta Season 2, 1.3 million matches: average 36:30, 6.4 kills per player (deadlock-api.com) -
about 77 a match for 12 players (my arithmetic). Older: an NA LCS 2021 week of teamfights averaged about 15 s
(fight = 5+ champions, 2+ a side, 1+ death, from first crowd control or dash until 3 s without damage). No recent
source found for time to kill. Our games: about 62 kills in 30 minutes (Dan's OVERDRIVE target about 60).
Lane adaptation built (Dan, Dec 10): brain._lane_losing - a laner whose nearby enemies (seen in the last 15 s) would
start a fight on it and its lane mates (1.1+, read through Positioning with the Fighting-skill spread; it stays
"losing" until back under 1.0) plays within 6 m ahead of its own outermost structure and doesn't trade or poke.
Seed 0, 10 minutes, both teams: Okafor + Zofia deaths 24 -> 10; all deaths 24 -> 18; Zofia's last hits 15 -> 26.
Mid farm is low with or without it (Krixx 7-8 last hits in 10 minutes) - to look at. 175 tests pass.
Fight length (tools/phase6c3_fights_len.py, 4 games, the 2021 LCS study's definition): 53 teamfights (about 13 a
game), median 5.8 s, middle half 3.9-7.5 s, longest 16.4 s. Focused (2+ enemies hitting it within 3 s) to dead:
Okafor 2.8 s (60), Zofia 1.6 s (50), Nyra 1.8 s (12). Mid (Team A Krixx), first 10 minutes on average: 156 s in base
or recalling, 234 s in lane, 126 s in lane playing safe (a mirror lane read as losing), 44 s at objectives, 30 s
fighting; last hits at 30 minutes 50-80.
Numbers or decisions? (Dan asked, Dec 10; tools/phase6c3_health_test.py; 2 games and 40 lab fights each)
Normal health: teamfights 23, median 6.0 s; 40 kills a game; 63% of deaths while running hurt; focused to dead
Okafor 2.4 s, Zofia 1.5 s, Nyra 1.1 s; lab: Team A opening wins 15-5, nobody opening 3-1 (16 even).
Double health (and health per level): teamfights 21, median 12.4 s; 28 kills a game; 82% of deaths while running;
focused to dead Okafor 3.1 s, Zofia 2.85 s, Nyra 2.9 s, Krixx 1.3 s; lab: opener wins 18-0 (2 even), nobody 3-2.
Reading: more health stretches fights but keeps or worsens the decision problems (opener wins more, more deaths
while running, the tank no longer outlasts the carries). Note: with lane adaptation on, kills fell to about 40 a
game (was about 62 without it).
Quick fixes (Dan, Dec 10: "go ahead"): (1) waves count in fights - troopers within 10 m of a side's Heroes add their
health x damage per second to that side's strength (fights.WAVE_NEAR, _wave_strength); a 6-trooper wave is about
40% of a level-1 Krixx. (2) Safe mode: a 1.25 bar stopped the losing lane from ever playing safe (Okafor + Zofia
deaths 16 = 16 with and without), so the bar stays 1.1 but a laner only plays safe after being beaten there in the
last 90 s (died, or its group called a retreat) - even lanes no longer flip on a misread. 4 games, 30 minutes:
kills 39-57 a game (was about 40); mid last hits 68-86 (was 50-80); Okafor still dies 16-24 times and Zofia 11-18
(both teams); each mid still recalls about 7 times in the first 10 minutes. Mid damage taken in the first 5
minutes: 1,812 from the enemy Krixx's pokes and basic attacks, 1,100 from troopers - the poke war Dan kept in 6a.
175 tests pass.
Dan, Dec 10: fight movement approved - spacing (front-liners to the enemy front line, back-liners at the edge of
their range behind the front, kiting back from a diver within half their range), leaving early before the burst
lands, peel held until a diver commits; then the full retest. Spacing should also make shots easier or harder to
land and keep Heroes out of easy ability range. Mid poke war is too much: aim for about 3-4 recalls per mid per
10 minutes (now about 7).
Built (Dec 10): back-liners kite (an enemy within half their range, min 4 m: step 3.5 m away between basic attacks,
leaning toward their retreat point); leaving early on (BAIL_EARLY); in the light rules Peel-primary abilities are
held until a diver reaches the back line; lane pokes only when the enemy's ready poke can't reach back; laners
fighting their own lane opponents before 14:00 misread the fight half as much (LANE_READ 0.5).
Mid recalls (4 games, both mids, first 10 minutes): 4-10, about 3 per mid (target 3-4, was about 7); mid last hits
at 30 minutes 77-148 (was 68-86); kills 42-55 a game.
Fight shape, movement alone (4 games): teamfights 44, median 6.8 s; 79% of deaths while running hurt; focused to
dead Okafor 2.3 s, Zofia 1.4 s, Nyra 1.0 s; lab opener 18-2. Movement + double health: teamfights median 10.2 s
(middle half 6.5-14.3); 30 deaths a game; 80% while running; focused to dead Okafor 3.8 s, Zofia 3.2 s, Manzo
5.0 s; lab opener 19-1. NOT PASSING: 6a mirrored laning game (Cyrus recalls 60 s after backing, test wants 20 s),
6c-1 focus beats spread (11 vs 12 needed), 6c-2 contest fight in game 61. Asked Dan.
Dan, Dec 10: (a) + (c). (a) Failing tests fixed: low health now sticks until healed to 50% or at base, and a Hero
still "low" recalls once safe (Cyrus had regenerated from 29% to 31% and walked back into lane; then stood behind
his tower for 80 s without recalling because the recall needed under 30%); 6c-1 focus-vs-spread runs 80 fights
(1.75x at 80; 1.38x at 40 - Team A gets few kills when B opens); 6c-2 contest test passes again (game 61: 3
contest fights; game 0: none). 175 tests pass.
(c) Lab engage opening (fightlab engage=True): the opener's Engage abilities go first on the nearest enemy
front-liner and the team follows up on it. 20 lined-up 6v6 fights: engage opening A 20 / B 0 (kills 69-10); the
old six-at-once charge A 19 / B 1 (56-17); nobody opening A 3 / B 7 / even 10. Whoever engages first wins almost
every even fight.
Recall timing (Dan, Dec 10: "all looks good"): (1) shove, then shop - a laner who can afford its next item first
clears the enemy wave (basic attacks and Waveclear-tagged abilities, never under the enemy tower) and recalls once
it is gone, waiting at most 20 s (then it walks behind its tower and recalls); (2) tempo recall - wave pushed and
health under 60%; (3) reset - Heroes under 85% health recall 60-75 s before a Manticore or Tarrasque spawn.
Shopping recalls with the wave pushed: 62-69% (was about 55%). 4 games: mid recalls in the first 10 minutes 5-7
for both mids (about 3 each, on target); side laners 4-6 each; kills 38-46 a game (lower than before).
Also fixed: a roam now ends 4 m before enemy structure range (Cyrus walked through a tower on a roam); kiting only
away from melee enemies, in the first half of the wait between attacks, 2 m steps.
Test changed (flag for Dan): 6c-1 focus-vs-spread now compares Team B's kill margin focusing vs spreading in 40
lined-up 6v6 fights with nobody forced to open (+31 vs +14); the old 3v3 B-opens version showed only the opener
effect (160 fights: 0.91x). 175 tests pass.
Dan, Dec 10: rewritten focus test approved. Clean engage target: the engaging side wins 65-80% of even fights (a wide
range on purpose - engages are unpredictable); with the other fight-shape targets (fights about 10-15 s, about 60
kills a game, a tank lasting at least twice as long as a carry when focused) to be met with the real characters'
numbers. Kills (now 38-46 a game) to be looked at later.
Step 6c-3 SIGNED OFF by Dan, Dec 10. Kept: light job rules (escapes kept for escaping, peel held for divers,
ultimates wait for 2+ enemies or a kill, the rest fires when ready), job tags in kits.JOBS, lane adaptation, waves
in fight strength, mid poke war fixes, kiting, leaving early, sticky low health, recall timing. The full job rules
stay in o2/jobs.py (JOB_MODE "full") to retest once the numbers allow holding to pay. 175 tests pass.

## Step 6d: the rest of the game (planning, Dec 10)
Before 6d, 4 games played to 45 minutes: no game ends; 2-3 structures fall per game (outer towers only, first at
17-24 min); the Manticore falls 4-6 times a game from about 14 min; the Tarrasque falls at 25:36-28:12; kills 60-75.
Dan, Dec 10: 6d in three steps, each signed off - 6d-1 pushing, sieging, defending and the game ending; 6d-2 the
mid/late map (side waves, split pushing); 6d-3 the objectives' end-game role (Tarrasque close-out, the Manticore
power-vs-Tithe money test). Split pushing as in OVERDRIVE Year 7: usually one split pusher per team, two at once the
rare limit, any Hero can take a free wave. A defender's edge near the base: yes (form to agree). Respawn timers that
grow later in the game: yes. Tarrasque: appears around 35:00 (the glossary's version; replaces 22:00 with a hard
take until about 28:00), and only about 15-20% of games should reach it.
6d-1 work in progress (Dec 10; branch 6d1-wip). Built o2/siege.py: siege (a team pushes an enemy structure it may
hit when its wave is there, a buff is up, or 2+ enemy Heroes are dead, and its free Heroes are 1.2x the enemy Heroes
near the structure plus the structure; it hits the structure while a trooper tanks it - front-liners tank it
themselves down to 50% health - and keeps a damaged siege between waves; 60 s limit) and defence (free Heroes within
20 s answer an attacked structure when they plus the structure reach its stakes: Pillar 1.0, Bastion 0.9, Battery
0.8, Mainframe 0.6). Structures count in fight strength. Tarrasque spawn moved to 35:00 (Dan).
RESULT, NOT PASSING: 4 mirrored games to 50 min - 4-7 structures fall, no game ends. 4 games with Team A rated 85 and
Team B 65 - 4-6 structures fall about evenly, no game ends, B took the Tarrasque in 2-3 of 4. Sieges end mostly when
defenders arrive (29 of 56 in one game), at the time limit (12) or hurt (11). Underneath: the 85-rated team is BEHIND
the 65-rated team on souls - 22,779 vs 27,186 at 10 min, 58,311 vs 74,888 at 20, 124,681 vs 126,896 at 30 (kills
7-8, 15-15, 26-23). Skill doesn't build a lead, so nothing snowballs into a push. Asked Dan.
Correction (Dec 10): skill does build a lead. 16 games, Team A rated 85 vs B 65 (tools/phase6d_skills.py), at 15
minutes: A ahead on souls in 14 of 16, average +6,459 (each team about 43,000), kills +6 on average, last hits +14 on
average. The game reported earlier (seed 0) was the worst of the 16 (-11,342). Setting single skills back to 65
(4 games each) moved the average gap but within the noise. So the leader has a real lead; it just isn't turning it
into structures or a win (the 85-vs-65 games to 50 minutes lost structures about evenly).
Siege record (tools/phase6d_sieges.py; 4 games, 85 vs 65, to 50 min). Before grouping: the leader started 58 sieges,
median 2 Heroes (only Heroes within 15 s joined); 34 ended outnumbered, 18 hurt, 5 took the structure; defences held
154 of 162 (trailer 177 of 184). Leader 10-25% ahead on souls at 50 min. Grouping added: after 14:00 a siege needs
4+ free Heroes, gathers 8 m outside the structure's range for up to 25 s, then goes in. After: median 4-5 Heroes;
leader's 119 siege exits: 98 "hurt" (a Hero under 40% leaves), 15 outnumbered, 1 structure down (exits counted per
Hero); 5-9 structures fall per game; still no game ends by 50 min; the souls lead shrank (2-14% at 50 min).
(c) built (Dec 10, Dan: "c then a"): a sieging Hero under 45% (or tanking under 50%) steps back to the staging point
and rejoins; it leaves only under 25%; the group hits while the structure shoots a trooper or a teammate still above
45%. 4 games 85 vs 65 to 50 min: 7-8 structures fall per game; no game ends; the 65 team finished ahead on souls in 2.
(a) provisional structure numbers, 4 games each: structure damage x0.6 -> 7-11 structures fall, no game ends;
damage x0.6 and health x0.75 -> 9-14 fall, no game ends (kills 101-126 in 50 min). Structures fall on both sides
about evenly - the leading team doesn't pull away. Not applied; asked Dan.
Does a souls lead win teamfights? (Dec 10, Dan: "Yes"; tools/phase6d_leads.py + _report.py, out/leads/.) 20 games
to 40 min (12 at 75 v 75, 8 at 85 v 65), 396 teamfights after 4:00 (LCS definition). No game ended.
Even games: leader won 31% / 44% / 47% / 53% of fights at leads 0-5 / 5-10 / 10-20 / 20-35% (lost 32-40%).
At equal headcount, a 10%+ lead won 5 of 20 fights and lost 9. Skill-gap games: about 50% won at every lead size.
Headcount decides: more Heroes in the fight won 62-67%; fewer won 35-41%. With a 10%+ lead the leader brought more
Heroes in 56 fights and fewer in 48 - the lead doesn't turn into numbers. Clear fight wins (2+ more kills): 181;
the loser lost a structure within 60 s in only 31 (17%).
Power per soul (tools/phase6d_power.py, seed 106): up to ~24 min power tracks souls (20% more souls = 17% more
power); after that it falls apart (32 min: 14% more souls = 9% LESS power). Cause: the test Heroes cap out - level
16 at 23,800 souls; 5 slots of 4,800 items = 24,000. At 36 min 5 of 12 Heroes have 5 tier-2 items, 7 are max level,
and the average Hero banks 9,129 unspent souls. Nothing to buy = a late lead buys nothing.
Decision fixes (Dec 10, Dan: "Fixes are good"; o2/siege.py, numbers provisional). (1) Press the win: with 2+ enemies
dead and 2+ more Heroes alive, healthy (40%+) free Heroes - fight calls over - go straight (no gathering wait) to the
structure 3+ of them reach before the first dead enemy respawns (minus 5 s). (2) Ahead (souls earned 10%+ over) after
14:00: sieges as a group of 4+ without its wave (AHEAD_NO_WAVE). (3) Behind 10%+ after 14:00: no sieges unless 2+
enemies dead; defenders come from 30 s away (was 20).
Same 20 games, 40 min (out/leads2 all three; out/leads3 without (2)). No game ended in either.
Structures lost by the final leader vs trailer (before: about even): all three 30 v 40 even games, 16 v 26 skill gap;
without (2) 26 v 37 and 11 v 23. Clear wins turned into a structure within 60 s: 17% before -> 30% / 24% even games.
Press sieges: 84 (took their structure 24), 94 without (2) (took 27). Fights with a 10%+ lead: leader won 48% / lost
39% before -> 34/53 with (2), 37/49 without (even games); skill gap 50/40 -> 39/48 with (2), 45/40 without, and
without (2) the skill-gap leader brought more Heroes in 40 fights, fewer in 26 (was 29 v 42). Reading: fights now
happen at the trailer's towers, where a ~10% power edge loses to defenders + tower. (2) cost fights: set off.
Full suite on 6d1-wip: 170 pass, 1 fail (test_enemy_taking_an_objective_draws_a_fight, seed 61: contest calls 6 -> 0;
seed 62 keeps 6; seed 63 had 0 before too). Test depends on one game; asked Dan before changing it.
Economy talk (Dec 10): Dan doesn't want soul sinks or a third item tier. Claude's corrected read: full-build caps
are normal (League is near full build late too); real games end because a won fight turns into lasting pressure
(long death timers, base pressure, big objectives). Engine check: losing a structure changes nothing for the waves.
Dan: do (1) retest structure numbers x0.6 dmg / x0.75 hp with the decision fixes, (3) run tests to 50 min.
Respawn (Dan asked): ours 8 + 1.5/min, cap 60 s (Map Spec): 38 s at 20 min, 53 at 30, 60 from 35. Deadlock now
(deadlock.wiki, Sep 16 2026 update): 8 s at 5 min, 38 at 20, 70 at 30, 85 at 40, cap 90; +10 s dying to a non-Hero;
+6 to +22 s for a Hero richer than the enemy average. League: by level (52.5 s at 18) + game-time factor from 15:00
up to +50% (78.75 s max at 55 min). Dan: not an exact copy, something very similar. Proposal under test (provisional,
not in the engine): unchanged to 20 min, then 66 s at 30, 82 at 40, 88 cap from 45 (straight lines between).
Runs: out/sn50_base, out/sn50_weak (x0.6/x0.75), out/sn50_resp (curve, current structures); 6 even + 4 skill-gap
games each, 50 min, decision fixes on.
Results (50 min, decision fixes on, 6 even + 4 skill-gap games each; no game ended in any):
- current structures (sn50_base): 6-9 structures down per game, only pillars (54) and bastions (17).
  Leader lost 18 v trailer 27 (even), 10 v 16 (skill gap).
- x0.6 damage / x0.75 health (sn50_weak): 8-12 per game; pillars 55, bastions 32, batteries 18, mainframe 0.
  Skill-gap leader won 54% / lost 26% of fights with a 10%+ lead; leader lost 14 v trailer 30.
- respawn curve (sn50_resp): 6-11 per game, pillars 57, bastions 15 - no change from current.
- Manticore and Tarrasque: the Tarrasque was taken in all 8 games logged (35.8-44.9 min); only 2 of those 8 kills
  were followed by an enemy structure within 3 min. Manticore kills after 20 min: about 1 in 3.
- Bastions don't sit low: when a bastion goes under 25% it falls in the same siege (one exception: 8 min).
  The real lag is time: pillars fall 15-45 min and bastions 31-49 min, so whole lanes open far too late.
Reading: the designed closers (Manticore buff, Tarrasque revive) are taken but not used to push. Asked Dan.
Closer push (Dec 10, Dan: "sure"; o2/siege.py _closer, numbers provisional): after 14:00, when 3+ of a team's alive
Heroes carry a Manticore buff or an unused Tarrasque revive, every free Hero above 50% (4+; fight calls and tasks
dropped) goes straight at the structure the 4th reaches first, committing at even strength (CLOSE_AT 1.0, the
buffs aren't in the strength formula); 120 s per structure; it leaves only under 0.675 while buffed; on a fall the
next pass chains to the next structure. Overrides the behind rule. Smoke test (seed 104, respawn curve, 45 min):
10 pushes, 4 took their structure (3 in a row at 41-43 min); no game end by 45. Batch: out/cl_base, cl_resp, cl_rw.
Closer push results (50 min, 10 games each; no game ended in any): pushes 98-109 per setting; pillars taken about
half the time (20-27 of 48), bastions rarely (6/53 current, 9/45 respawn curve, 21/50 respawn + weaker towers).
Structures per game unchanged (6-9 current; 7-14 weaker). Failed pushes ended hurt + outnumbered or time limit.
BUG FOUND (Dec 10): the role is "Frontline", but siege.py's tank rule and jobs.py's DIVERS checked "Frontliner".
So Manzo never tanked a structure (6d-1), and Peel-held abilities never counted Manzo as a diver (6c-3, merged).
Same typo in tools/fightlab.py's engage opening (fell back to any defender; affects the 6c-3 clean-engage numbers)
and tools/phase6c3_measure.py. All four fixed. Raw numbers at 30:00 (seed 104): team basic-attack DPS 608, so a
bastion (9000) dies in ~15 s of nonstop hitting; Manzo (2617 hp, takes 61% of physical) holds a bastion's shots
(160 -> 352/s heated) for ~12 s. Rerun: out/fx_resp, out/fx_rw.
Tank-fix rerun (19 of 20 games; stopped early when Dan's six baseline Heroes arrived): no game ended. Respawn curve:
5-7 structures per game; respawn + weaker towers: 8-12. Second-tower pushes still mostly fail. Test-Hero tuning of
game ends paused here; next: swap in Dan's six baseline Heroes (Dan, Dec 10).
Terms (Dan, Dec 10): SD = Spell Damage (was Spirit Damage); its resist is SD Resist (not Spell Resist). Updated the
Rules doc term row, every "Spell Resist" in the Hero Roster (11 places), the Glossary (2) and the kits.py note.
Rules doc cleanup: 19 suggestions laid (OVERDRIVE-only wording marked or replaced to match how the six O2 Heroes
are built); waiting on Dan's accept/reject and on title/wish, personality length, Monk scale, Drive backups.
Rules doc cleanup done (Dan, Dec 10: "We're going on new rules"): all 19 suggestions accepted; title dropped and
motive replaces the wish; personality has no set length and skin tone is in plain words (Claude's calls, Dan:
"I don't care enough"); backups = GitHub pushes (Drive was OVERDRIVE's). Dan is under the weather and asked Claude
to carry the build: lanes approved (Grimstag + Rev, Mara + Allegro, Vaelos mid, Lilith jungle); Claude picks item
builds, skill orders, job tags and the two open kit readings, and reports each.
O2 baseline Heroes in the engine (Dec 10): data/o2_heroes.json (Roster stats), o2/kits_o2.py (24 abilities as data,
plus Claude's picks: skill orders, job tags, item builds, Rough Estimate 5 s slow/speed and +2 souls bonus at every
tier, Hook Drag 0.25 s pull, Ascendant Form's longer CC is Rev's own), o2/abilities_o2.py (new mechanics: targeted and
ally casts, cast times, dash strikes, line hook, wide cones, ground zones with a walk-out roll, chains, marks and
on-hit bonuses, weaken, damage over time, invisibility, Rally's recast banner and trail, Veil aura, Ascendant Form's
transformation and permanent tier bonuses, Hailfire refund). Brain: o2_upkeep (Rally recast; Fanfare/Lullaby on
allies), new kinds in every cast list. tests/test_o2_heroes.py: 25 tests, all pass (found and fixed: Grimstag got his
own trail's speed; zones ticked once too often; the recast slam's damage was dropped between ticks).
Full suite: 198 pass, 2 fail - the seed-61 objective test (known, Dan's OK pending) and test_losing_lane_plays_safe,
which also fails on the commit before the Hero work (a 6d-1 change; not yet traced).
First games (20 min, seeds 7-8, both rosters): O2 roster 7-10 kills vs 26-32, souls ~80k vs ~130k, jungler level 5-8 vs
12-16, no structures. Cause measured: Dan's Heroes are on League's scale (level-1 basic DPS avg 36 vs 62 for the test
Heroes; health growth ~69/level vs ~45), while camps, items and the fight numbers were tuned around the test Heroes.
Asked Dan which side to scale.
Scale decision (Dan, Dec 11): option A - keep the O2 Heroes' numbers and retune the world around them. Items get
more power ("helps define power spikes more"); camps and structures get similar changes. The Heroes' per-level growth
is adjusted for the engine's 16 levels (Roster numbers assume 18); the numbers may be revisited later. Not started
yet (Dan: talk first).
Dec 11 (Dan: "go ahead and adjust numbers, then go on w camps and items"):
- Growth: Hero Roster and data/o2_heroes.json per-level growth x17/15 (health whole numbers, AD and attack speed to
  0.1): Grimstag 94/5.7/1.1%, Rev 71/2.8/1.7%, Vaelos 82/3.3/2.3%, Mara 80/3.4/3.4%, Allegro 67/3.6/3.4%,
  Lilith 76/3.5/3.1%. Tests updated; 25 pass.
- Items: the engine had the old 30-item draft. Synced to "Project O2: Items" (the current doc): Spell Siphon, Warded
  Bulwark renames; Hearty Charm 150 health, Titan Carapace 450. Items 16-25 of each tier (20 items, approved Dec 9)
  were never built - flagged to Dan. Item tests updated (43 pass).
- Jungler shop recall: junglers now go back to buy between camps when they can afford their next item and no enemy is
  near (the Dec 10 shop rule; a Lilith had 12,485 souls unspent). Phase 3 and 6b tests pass.
- Camps (test setting only, not applied): health x0.6, damage x0.8 -> clears ~5.5 / 11 / 12 s; jungler level with
  laners at 10 min, but +5 levels by 30 min and the richest Hero (27-34k souls).
- Item power (test settings only): x1, AD x2 / spell x2.5, AD x2.5 / spell x3 over 4 games each (35 min, camps
  x0.6/0.8): kills 33-35 per 30 min, teamfights ~8 s median, no game ended - no measurable change, because half the
  Heroes barely have items: Rev 5-11k souls at 30 min (shares the left lane with Grimstag; two melee on one wave),
  Grimstag 9-15k, Allegro 7-11k; Lilith, Mara, Vaelos near full builds. Asked Dan about Rev's lane and jungle payouts
  before item power.
Tools: tools/o2_measure.py, o2_report.py, o2_jungle.py.
Dec 11 (Dan): lanes are now Mara + Grimstag (left) and Rev + Allegro (right), Vaelos mid, Lilith jungle; Mara and Rev
are their lanes' farmers. Farm priority (o2/brain.py _leave_to_farmer): a lane partner leaves a last hit to its lane's
farmer when the farmer is alive and within its attack range + 2 m of the trooper; it still takes what the farmer
can't reach. Camp payouts: test -25% (Dan: "sure"). Items 16-25 of each tier: only in the Items doc; Phase 5's
commit built the first 30 and the log has no entry on the rest (Dan asked what happened).
New lanes + farm priority + camp payouts -25% (test), 4 games x 35 min each, items x1 / x2-x2.5: kills 29-30 per 30 min,
teamfights ~7.5 s, no game ended; end souls Lilith 25-27k, Vaelos 20-26k, Mara 18k, Rev 11k, Grimstag 10-12k, Allegro
10k. At 15 min farmers have 12-23 last hits, mid 37-53. Trooper deaths in 15 min (2 games): 670 each; Hero last hits
216-229; no Hero within 15 m for 298-306 (45%); a Hero near but no last hit 110-116. Laners use the 60% tempo recall
2-4 times per 15 min. Asked Dan about the tempo threshold.
Dec 11 (Dan: "do test A", then "yes"): health (tempo) recall 60% -> 40% (TEMPO_HP 0.40). Play-safe rule reworked
(Claude's proposal, Dan approved): a lane counts as losing only after a death or a lost trade (35% max health lost in
10 s with an enemy Hero near; retreat calls no longer count), with the enemy reading 25% stronger (was 10%), for at most
60 s; while losing, the laner stays near its tower only while an enemy Hero who could punish it is in range.
Gate test (test Heroes, 10 min): the old rule made lane deaths worse (seed 0: 14 with vs 9 without); new rule over
seeds 0-2: Okafor+Zofia deaths 31 with vs 37 without (-16%), all lane deaths 36 vs 44. The test still asks for a cut of
a third, written when the baseline was 24 deaths (now ~12): asked Dan.
Farm (O2, 4 games x 35 min, camps test): 40% recall cut tempo recalls 41 -> 12 per game; last hits at 15:00 Mara 20->26,
Rev 20->22. With the new play-safe rule: Mara 17, Rev 24, Vaelos 52, Grimstag 13, Allegro 20 - within noise; lane farm
stays ~1.5 last hits per minute. Unattended wave deaths in 15 min (diagnostic): ~half while the lane's Heroes were in
play-safe mode, ~40% while they were walking, the rest on tasks, at base or clearing the lane camp.
Full suite after these changes: 199 pass, 1 fail (the play-safe gate's one-third target); the seed-61 objective test passes again.
Dec 11 (Dan: "that changes is okay, measure lane suspects"): play-safe gate test now = fewer Okafor+Zofia deaths with the
rule than without over seeds 0-2 (passes). tools/o2_lanes.py, 2 games x 15 min, O2 roster: side laners are at their wave
(within reach) 8-19% of the time (mid 40%), in lane but >25 m away 23-29%, on team jobs 20-29% (fight calls ~9%, Manticore,
defend, dens, roams a few % each), at base/recalling 16-19%. Side-lane wave deaths: 47-58% with the laner out of reach;
8-18% in reach with its attack ready but a trooper got it. Walk fountain -> waves' meeting point 33-41 s (League-like).
Suspects: the poke backoff (up to 20 m while an enemy poke that reaches is ready; every O2 Hero has ranged poke - Mara's
median distance to her wave 28 m on 12 m range, Allegro 26-62 m), and the last-hit read (counts only trooper hits landing
that tick).
Dec 11 (Dan: "yes" to both lane tests): last-hit timing NOT changed - attacks land instantly, so judging the current tick
is right; most in-reach misses are the last-hit skill roll (89.5% success at rating 75, Dan's Dec 9 curve). Poke
backoff test (back off only under 70% health, POKE_BACK_HP; default left at 1.01 = old behaviour): no gain - at wave
5-37% vs 8-40% before, last hits at 15:00 Mara 18, Rev 21, Vaelos 53; souls at 35 min unchanged within noise.
Where the lane time goes (15 min): a base trip is ~55 s (recall 8 s, base heal to 95% at 5%/s ~11 s, walk 33-41 s);
3-5 trips = 18-30% of the time; team jobs 20-29%. The "in lane, far" time is mostly the walk back.
Farm capture: ~111 troopers reach each side lane per team in 15 min; the farmer gets ~20, its partner ~15 (~30%).
Farmers at 35 min: Mara 13-14k, Rev 12-13k, Vaelos 19k souls, vs the Items doc's full build (24k) around 30:00.
Dec 11 (Dan: "yes" to tuning trooper souls to the full-build-by-30:00 target). Tests at 30:00 (4 games each, camps at
the test setting): troopers x1.5 -> Vaelos 21.8k, Mara 18.4k, Rev 12.5k, Grimstag 13.5k, Allegro 9.6k, Lilith 19.1k;
x2 -> Vaelos 33.8k (over), Mara 22.2k, Rev 17.8k, Grimstag 16.6k, Allegro 13.4k, Lilith 18.5k. One number can't fit both:
mid is solo, side farmers share. Stronger farm priority (FARM_NEAR 25 m: the partner leaves last hits to the farmer
while it is within 25 m; was its range + 2) with x1.5: Vaelos 24.4k, Mara 18.5k, Rev 12.5k, Allegro 8.8k (his last hits
20 -> 13, but Rev doesn't pick them up: she's at her wave 8-9% of the time vs Mara 14-17%, Vaelos 37-40%).
Applied to the engine (approved): trooper souls 180 / 240 (x1.5); camps health 180/420/1080, damage 9.6/20/36, souls
66/116/330, growth 0.80/1.39/3.96 a minute (x0.6 / x0.8 / x0.75); FARM_NEAR 25 m. Map Spec updated to match (camp souls,
Stray health and damage, trooper wave value, the camp-souls decision).
Open: Rev's farming (melee farmer in a duo lane) - a behaviour issue, not numbers.
Dec 11 (Dan: "yes", measure why Rev leaves her wave). 30-min games, 3 seeds, souls by source per Hero (tools/o2_lanes.py,
O2_MIN=30; brain now labels which branch decided each tick in state "why", measurement only):
  Vaelos 20.5k (troopers 13.1k, kills 4.0k) | Lilith 18.3k (camps 15.0k) | Mara 16.4k (troopers 8.4k, kills 4.6k)
  Rev 14.0k (troopers 8.4k, kills 2.3k) | Allegro 10.8k (troopers 6.4k) | Grimstag 7.9k (troopers 2.8k)
CORRECTION: Claude's earlier claim (Rev's shortfall = melee lane presence) was wrong. Rev's trooper souls equal Mara's;
the gap to Mara is kill souls. Both side farmers trail mid by ~4.7k troopers because the partner shares the wave
(Allegro takes 6.4k, Grimstag 2.8k).
Test O2_FARM_AFTER=600 (after 10:00 the partner leaves the wave to a farmer who is in lane, not on a job or at base):
  Mara 19.0k (troopers 10.7k, +2.2k), Rev 12.1k (troopers 8.1k, no gain), Allegro 7.9k (troopers 3.9k, -2.6k).
  The farm Allegro left was lost, not picked up by Rev: Rev does have a pickup problem, but it shows only when farm is left to her.
Test + BEHIND melee 3.0 -> 0.5 m: Rev troopers 9.7k (+1.3k) but Mara and Vaelos also moved by 3-4k with no change aimed
at them: 3-game noise is as big as the effect. Needs more games per test.
Not changed in the engine: FARM_AFTER is a test switch (off by default); BEHIND unchanged.
Dec 11 (Dan: "yes"). Rev trace, seed 4, 10:00-20:00 (tools/o2_rev_trace.py): Rev last-hit 29 of 80 enemy troopers in her
lane (Mara 10 of 77); her misses were team jobs 24, walking back 12, base/recall 7, near the wave 7. Rev has no
farming problem: the "at the wave" share undercounts melee Heroes (reach + 3 m). The gap to Mara is kill souls.
8-game check (seeds 11-18, 30 min), baseline vs O2_FARM_AFTER=600, mean souls at 30:00 (total / troopers):
  Vaelos 25.5k/16.5k -> 25.4k/16.3k | Lilith 21.1k -> 20.2k | Mara 17.4k/10.0k -> 17.1k/10.0k
  Rev 14.3k/9.2k -> 15.1k/9.9k | Grimstag 12.4k/5.3k -> 10.4k/3.7k | Allegro 8.8k/4.5k -> 7.3k/3.3k (sd of totals 1-3k)
  The partners lose ~2.8k of trooper souls, the farmers gain ~0.7k: most farm left to the farmer dies unfarmed.
  The earlier 3-game Mara +2.2k was noise. Not adopted; switch stays off.
  Timing: 16 games, 4 at once on 2 cores, took 14 min.
Dec 11 (Dan: "try both and see if one is a clear improvement"). Test switches in o2/world.py, off by default:
O2_XP_SHARE (League-style: enemy trooper deaths within 34 m give XP to nearby Heroes split evenly, last hit or not;
souls stay last-hit only; levels from XP) and O2_SOUL_SHARE (Deadlock-style: last hit pays 40% to the hitter and
60% split among allied Heroes within 18 m). 8 games each, seeds 11-18, 30 min (first batch crashed: Claude's
measurement hook lacked the new argument; fixed and rerun). Souls / level at 30:00:
  Vaelos   base 25.5k L15.4 | xp 25.2k L16.0 | soul 23.1k L14.4
  Lilith        21.1k L14.1 |    20.6k L15.1 |      20.4k L14.2
  Mara          17.4k L12.9 |    19.6k L15.1 |      16.2k L12.4
  Rev           14.3k L11.5 |    14.9k L14.4 |      11.6k L10.4
  Grimstag      12.4k L10.6 |    16.9k L15.6 |      13.9k L11.0
  Allegro        8.8k L 8.8 |     9.6k L14.1 |      10.7k L 9.8   (sd of souls 1-3k, of levels 0.5-1.5)
Soul share: worse (moves souls from farmers to partners). XP share: clear change on levels (every Hero 14-16 by
30:00, a gap of 2 levels instead of 6.6), souls about the same (within noise except Grimstag). Not adopted yet.
Dec 11 (Dan: XP/soul sharing won't fix it, "back to the drawing board"). Last-hit miss breakdown (tools/o2_lh_why.py,
seeds 11-14, 30 min): troopers that died without a Hero's last hit while a laner was alive and within reach + 1 m,
per Hero per game: Grimstag 12, Mara 22, Vaelos 19, Allegro 24, Rev 12 (of ~220 enemy trooper deaths per lane).
Attempts land 89-96%. Reasons: attacking something else, recalling, a failed roll it never retries, partner rule,
defend/siege. Finding: last-hit execution is not the problem; ~90% of lane troopers die with no laner in reach.
The problem is time at the wave.
Dec 11 (Dan: farming ties to power spikes; Rev and Vaelos late, Grimstag/Lilith/Mara early-mid, Allegro early).
Spikes (Claude's picks): Allegro level 6; Grimstag, Lilith, Mara 2 items; Rev, Vaelos 3 items (kits_o2.SPIKES).
Farm-first (switch O2_FARM_FIRST, off by default): a laner before LANE_PHASE (engine 14:00) or before its spike skips
the Tithe, Basilisk dens, roams, sieges and defending outside its own lane; joins the Manticore only within 60 m;
always the Tarrasque. 8 games vs the same 8 seeds without it, souls at 30:00:
  Vaelos 25.5k -> 27.7k | Lilith 21.1k -> 20.9k | Mara 17.4k -> 19.9k | Rev 14.3k -> 14.2k | Grimstag 12.4k -> 14.9k
  Allegro 8.8k -> 9.6k | six together 99.5k -> 107.2k. Time on team jobs fell 5-8 points; time at the wave rose
  for Vaelos (21 -> 30%) but only 1-2 points for the side laners: the freed time became "in lane, >25 m from the wave".
Open: the engine's laning phase is 14:00 (Claude's, Dec 10) but the Map Spec says 10:00.
Dec 11 (Dan: "Yes! Progress!"). Farm-first turned on by default (Claude's pick). Meet positioning (MEET, on by default,
Claude's pick): a laner waits halfway between its wave's front and the enemy wave's front (at most 15 m ahead of
its own wave) instead of behind its wave as it walks up. 8 games, farm-first on in both, souls at 30:00:
  Vaelos 27.7k -> 34.6k (troopers 19.2k -> 25.6k) | Lilith 20.9k -> 20.9k | Mara 19.9k -> 19.3k | Rev 14.2k -> 15.4k
  Grimstag 14.9k -> 10.8k | Allegro 9.6k -> 9.4k | six together 107.2k -> 110.4k (base without either 99.5k).
Side laners' far-from-wave time (~16%) is walking back to a wave that meets ~200 m from their base, ~35-40 s a trip,
after base trips and jobs (2-game breakdown, tools/o2_lanes.py "lane far" labels). Vaelos now overshoots 24k: the
trooper x1.5 payout will need to come down once the side lanes are fixed.
Full suite with farm-first + meet on: 3 failed, 197 passed. (1) test_mirrored_laning_game_is_even: laners stood in
enemy structure range 6 ticks (limit 5) -> fixed: meet never goes inside enemy structure range, and not on a losing
lane; passes. (2) test_every_objective_answered_on_time: den-0 not taken at 6:00 because farm-first keeps side laners
off the dens in the laning phase - conflicts with Dan's Dec 9 den plan (side pairs take their half's dens); asked Dan.
(3) test_losing_lane_plays_safe: 3 seeds now 55 on vs 50 off. 8 seeds: 129 on vs 134 off (Okafor + Zofia deaths) -
with farm-first the safe-play rule barely changes deaths any more; test gate left as is, asked Dan.
Dec 11 (Dan: "side laners should rotate for basilisk if they have a good wave state"). good_wave (Claude's reading):
the enemy wave of its lane is dead or past the middle of the lane, and no enemy trooper within 25 m. A farm-first
laner joins its den (and, Claude's pick, the Tithe) only then; once gone it sees a "go" call through; it never
stands off on a "wait" call. Good wave is true ~14-24% of the time for side laners (seed 0, 5-14 min).
test_every_objective_answered_on_time rewritten: Manticore/Tarrasque on time as before; Tithe and dens must each be
called at least once per team per game (rotation waits for the wave). Passes.
8 games, souls at 30:00 (base / farm-first+meet / + den rotation / + no stand-offs):
  Vaelos 25.5k / 34.6k / 28.8k / 27.7k | Lilith 21.1k / 20.9k / 20.0k / 18.6k | Mara 17.4k / 19.3k / 17.8k / 18.0k
  Rev 14.3k / 15.4k / 14.7k / 15.4k | Grimstag 12.4k / 10.8k / 10.5k / 12.5k | Allegro 8.8k / 9.4k / 8.4k / 8.4k
  six together 99.5k / 110.4k / 100.2k / 100.7k. Den task time ~3-5% per laner (was 1-4%); Vaelos' wave time 33% -> 25%.
  Den rotations cost ~10k team souls by 30:00, in exchange for Basilisk stacks (not counted in souls).
Dec 11 (Dan: "yes" to Claude's three changes). good_wave v2: own wave's front trooper within an enemy structure's
range + 5 m (pushing into it) and no enemy trooper within 25 m of the laner; mid follows the same rule for the centre
den (jungler alone otherwise). Den control measured (tools/o2_lanes.py: stack-minutes held, dens taken by whom).
8 games, souls at 30:00 (base / no den rotation / loose good wave / strict good wave):
  Vaelos 25.5k / 33.5k / 27.7k / 35.6k | Lilith 21.1k / 19.9k / 18.6k / 20.4k | Mara 17.4k / 18.6k / 18.0k / 16.6k
  Rev 14.3k / 15.5k / 15.4k / 14.7k | Grimstag 12.4k / 11.1k / 12.5k / 12.0k | Allegro 8.8k / 9.1k / 8.4k / 9.3k
  six together 99.5k / 107.9k / 100.7k / 108.5k
  Basilisks: no rotation 2.9 dens taken a game (2.5 by laners after their spike), 18.1 stack-minutes held (both
  teams); strict 4.4 dens (4.0 by laners), 30.7 stack-minutes. Strict = same farm as no rotation, ~70% more den control.
  Objective tests pass. Kept (strict on by default; O2_DEN_ROTATE=0 turns rotation off).
Dec 11: Dan confirmed the laning phase ends at 14:00 (engine already 14:00); Map Spec updated (was 10:00).
Dec 11: Dan considered Turncoat (Nadaar: target Hero's attacks/abilities forced onto its own team for a few seconds); parked for later. Open design questions if built: do heals/shields also go to Nadaar's team; who gets kill credit if it dies while turned. Engine has 283 team checks; plan = temporary team switch + exceptions (kill credit, AI jobs/recall, team buffs, vision, clean end) with tests.
Dec 11 (Dan: side-lane speed bonus sized for 37 s -> 32 s, plus a 5th trooper in side lanes). Switches, off by default:
O2_SIDE_FIFTH (side-lane waves 4 close + 1 ranged) and O2_SIDE_HG=0.16 (side laners +16% move speed from leaving
base until near an enemy, hurt, or 45 s). 8 games each, souls at 30:00 (current / 5th trooper / 5th + boost):
  Vaelos 35.6k / 34.3k / 29.6k | Lilith 20.4k / 20.0k / 21.5k | Mara 16.6k / 21.1k / 21.4k | Rev 14.7k / 16.7k / 17.4k
  Grimstag 12.0k / 15.4k / 15.9k | Allegro 9.3k / 10.4k / 10.2k | six together 108.5k / 117.9k / 116.1k
  Trooper souls by lane: mid 24.3k / 24.4k / 21.1k; Mara+Grimstag 14.9k / 19.0k / 18.5k; Rev+Allegro 15.6k / 16.8k / 16.0k
  The boost cut side laners' far time ~1.5-3 points but added little farm; Vaelos fell 4.7k with it (unexplained,
  over 2x the usual spread). The 5th trooper helps Mara's lane much more than Rev's (+27% vs +8% trooper souls).
Dec 11 (Dan): 5th trooper in side lanes is standard (O2_SIDE_FIFTH default on); Map Spec updated (side wave 4 close +
1 ranged, worth 960 at the start). Lane-swap test (O2_SWAP_B: team B's side pairs swap, so each side lane is a mirror,
Rev+Allegro vs Rev+Allegro and Mara+Grimstag vs Mara+Grimstag), 8 games vs the same 8 unswapped, souls at 30:00:
  Vaelos 34.3k -> 28.9k | Lilith 20.0k -> 20.0k | Mara 21.1k -> 23.9k | Rev 16.7k -> 17.1k | Grimstag 15.4k -> 10.5k
  Allegro 10.4k -> 9.5k. Lane trooper souls: Mara+Grimstag 19.0k -> 18.3k, Rev+Allegro 16.8k -> 17.0k.
  The matchup is not Rev's problem: her duo collects ~2k less of its lane whoever it faces. Rev: at the wave 8-9%
  (Mara 13-15%), at base 16-17% (Mara 13-14%), kill souls 1.8-2.5k (Mara 5.7-7.3k).
  Vaelos dropped ~5k again with a change aimed elsewhere (also with the speed boost): his farm swings with side-lane
  changes for an unknown reason - open.
Full suite with the 5th trooper standard: 198 passed, 2 failed (wave-count tests expected 4 troopers per wave everywhere); both updated (mid 3+1, sides 4+1; ranged is the last) and pass. test_losing_lane_plays_safe passed this run (it now passes or fails on luck - still open with Dan).
Dec 11 (Dan: "yes"). Trips home by reason (tools/o2_trips.py, seeds 11-18, 30 min, per Hero per game; health is at
the moment the recall was ordered):
  Vaelos   6.6 recalls + 2.4 deaths: shop 3.7 (93% health), low 2.6, tempo 0.3
  Mara    11.2 recalls + 3.2 deaths: low 6.6 (21%), shop 3.7 (71%), tempo 0.9
  Grimstag 12.2 recalls + 2.1 deaths: low 8.9, shop 2.6, tempo 0.5
  Rev     12.9 recalls + 3.6 deaths: low 8.8, shop 2.7, tempo 1.4
  Allegro 10.6 recalls + 4.0 deaths: low 7.1, shop 2.3, tempo 1.2
  Low-health trips heal ~16 s at base (from ~20%); shop trips 3-7 s. Side laners make 14-17 trips back a game
  (Vaelos 9); the difference is almost all low-health recalls. Health is the driver, not shopping.
Dec 11 (Dan: measure when they go back; early deaths maybe shouldn't be punished so hard). Trips and deaths by game
time (8 games, per Hero per game, low-health recalls / shop recalls / deaths):
  0-14 min (laning): Mara 4.6 / 1.7 / 0.7 | Grimstag 5.6 / 1.4 / 0.3 | Rev 5.6 / 1.1 / 0.5 | Allegro 4.3 / 1.5 / 0.6
                     Vaelos 0.0 / 2.2 / 0.0
  14-30 min: side laners 2.1-3.8 low recalls and 2.2-3.3 deaths each; Vaelos 2.6 / 1.4 / 2.5
  Side-lane deaths: 0-5 min respawn 11 s, bounty 409; 5-10 min 19 s, 727; 10-14 min 26 s, 977; 14-20 min 35 s,
  1,213; 20-30 min 46 s, 1,540.
  In the laning phase side laners almost never die but go home hurt ~5 times each, ~1 minute a trip; an early death
  costs less time (11-26 s respawn + walk) than a low-health trip. The AI plays early lanes as if death were costly.
Dec 11 (Dan: "recall below 18% for laning and 30% after"). EARLY_LOW 0.18: before LANE_PHASE (14:00) a laner counts
as low (backs off, recalls) only under 18%; tempo (hurt) recalls off during laning (Claude's pick). 8 games vs the
current version, souls at 30:00: Vaelos 34.3k -> 33.5k | Lilith 20.0k -> 22.9k | Mara 21.1k -> 25.2k | Rev 16.7k ->
20.5k | Grimstag 15.4k -> 12.8k | Allegro 10.4k -> 9.3k | six together 117.9k -> 124.2k. Laning low-health trips:
Mara 4.6 -> 3.3, Grimstag 5.6 -> 4.8, Rev 5.6 -> 3.6, Allegro 4.2 -> 2.4; laning deaths about the same (0.2-1.2).
Made standard (Claude's pick after the check: Dan set the numbers).
Full suite with the 18% laning line: first 7 failed. Bug found and fixed: the 18% line also applied in fights, so a
Hero at 18-30% in a fight was neither fighting nor backing off (it wandered off to farm mid-fight); now the 18% line
applies only out of fights. Low-health test and the mirrored game's "dip under the low line" check updated to the
laning line. Then 3 still fail (+ the luck-based losing-lane test):
  - test_mirrored_laning_game_is_even: A and B split at 3:30 (seed 0) - both Cyruses decide identically, then in a
    fight A's Cyrus lands a last hit B's doesn't in the same tick. With EARLY_LOW=0 the game stays symmetric, so the
    18% line leads the game into a spot where an existing engine order tie (A resolves first) shows. Not fixed yet.
  - test_skill_80_beats_70_on_average: the 80-rated team is now behind on souls in 9 of 16 games (needs ahead in 9).
  - test_focus_beats_spread (fight lab at t=0, inside the laning phase): margins 16 vs 18 (needs a 5+ gap).
Dec 11 (Dan: "yes", fix the mirrored game). Finding: mirrored games are not bit-exact mirrors from the first tick
(Heroes 0.5 mm off the mirror position at 0.1 s, ~12 cm by 3:23; floating-point movement/pathing isn't computed as an
exact rotation for team B). Eventually a near-tie flips (seed 0 at 3:28: a trooper picks a different target) and
the game splits. Not caused by the 18% line; it only changed which game hits a flip. 16 mirrored 10-min games
(test Heroes): 11 exactly even, A ahead in 2, B ahead in 3 (mean A-B +691 souls, sd 4,085): no team bias, but a
single flip can swing a game a lot (seed 0: 47.3k vs 32.1k). Asked Dan: exact-mirror test vs no-bias-over-seeds test.
Dan asked about walls for a planned wall-grapple ability: 32 wall segments (Sector walls, entrances as gaps); line
of sight already tests line-vs-wall, and motion (dashes/pulls) exists.
Dec 11 (Dan: option 2). test_mirrored_laning_game_is_even replaced by test_mirrored_laning_games_have_no_team_bias
(8 mirrored seeds; neither team ahead on souls in more than 3 more games than the other) and
test_mirrored_laning_game_basics (seed 0: tower-range limit, 100+ last hits, a buy, a recall, and every dip under
the low line - 18% before 14:00, 30% after - ends in a recall or death within 20 s). Both pass.
Remaining: test_skill_80_beats_70_on_average, test_focus_beats_spread, and the luck-based losing-lane test.
Dec 11 (Dan: "yes", skill problem). 16 seeds, 80 vs 70 team (test Heroes, 10 min), with the 18% line off / on:
  off: 80 team +2,991 souls (ahead 10/16), last hits +8.0, kills +1.7, deaths -1.7; last-hit attempts 107 vs 107,
       landed 91% vs 86%; recalls 18.4 vs 17.6.
  on:  80 team +91 souls (ahead 7/16), last hits -0.2, kills +0.7, deaths -0.7; attempts 114 vs 118, landed 91% vs
       86%; recalls 15.9 vs 15.4; deaths up for both (A 8.6 -> 10.1).
  The per-attempt last-hit edge is unchanged (5 points). The skill lead came from winning fights (+1.7 kills) and the
  last-hit edge; with the 18% line both teams sit lower in lane, fights at low health are closer to coin flips, and
  the weaker team gets more attempts, so the lead disappears. Even before, a 10-point gap was worth only ~9% souls.
Dec 11 (Dan: under-tower farming should cost more; "yes" to Claude's two parts). Switch O2_TOWER_FARM (off by
default): tower shots on troopers take 45% (close) / 70% (ranged) of max health (min the shot's damage), and a
last-hit attempt on a trooper your own structure is shooting lands x0.65 (rating 45) to x0.95 (98) as often
(70: 69% vs 80: 78% under tower). 8 games, souls at 30:00 (current / tower farming; trooper souls in brackets):
  Vaelos 33.5k (22.5k) / 29.2k (21.0k) | Lilith 22.9k / 19.9k | Mara 25.2k (14.1k) / 22.5k (13.0k)
  Rev 20.5k (14.7k) / 16.8k (11.8k) | Grimstag 12.8k / 12.4k | Allegro 9.3k / 10.6k | six together 124.2k / 111.5k
Skill test (16 seeds, 80 minus 70): 18% off +2,991 souls (10/16) | 18% on +91 (7/16) | 18% on + tower farming
+467 (10/16), last hits +0.8, kills +0.4. Passes the 9/16 gate again, but the lead is thin, and it costs ~13k farm.
Not made standard; asked Dan.
Dec 11 (Dan: "gentler tower, and let's make the line 20%"). Tower shots take 30% (close) / 50% (ranged) of a
trooper's max health; last hits on a trooper your own structure shoots land x0.80 (45) to x0.97 (98) as often
(70: 77% vs 80: 84% under tower); laning low line 20%. 8 games, souls at 30:00 (18% no tower / 18% harsh tower /
20% gentle tower): Vaelos 33.5k / 29.2k / 33.2k | Lilith 22.9k / 19.9k / 20.5k | Mara 25.2k / 22.5k / 23.8k |
Rev 20.5k / 16.8k / 17.5k | Grimstag 12.8k / 12.4k / 14.4k | Allegro 9.3k / 10.6k / 12.0k | six 124.2k / 111.5k / 121.3k.
Skill (16 seeds, 80 minus 70): +2,105 souls, ahead 11/16, last hits +8.9, kills +0.2 (was +91, 7/16).
Made standard (O2_TOWER_FARM default on, EARLY_LOW 0.20).
Full suite with the gentle tower + 20% line: 200 passed, 1 failed (test_focus_beats_spread: 16 vs 16). Cause: the lab
fights at 0:00, inside the laning phase, where a Hero who drops out of a fight at 20-30% stays near instead of backing
off (with the 20% line off: focus 27, spread 15). The fight lab got a start time; the focus test now fights at 15:00
(6v6 teamfights happen after laning). Fight tests (6c-1, 6c-2) all pass. Suite green apart from the luck-based
losing-lane test (passed this run).
Note for Dan: in laning-phase skirmishes, Heroes at 20-30% who leave a fight stay in lane instead of backing off -
that follows his rule, but early skirmishes are deadlier for the losing side.
Dec 11: docs caught up (Dan: "lets do the docs quickly"). Build Plan: new section after 6c-3 covering 6d-1 status, the six-Hero swap, economy, farming rules now standard (14:00 laning, power spikes, farm-first, good-wave rotations, meet positioning, 20% laning line, under-tower farming), results, tests changed and open items. Map Spec: structures hit troopers hard (30% / 50% of max health). Earlier today: Map Spec trooper waves (5th side trooper), camp numbers, 14:00 laning.
Dec 11 (Dan: "go ahead"): Hero Roster power-spike rows for the six already matched Dan's calls (Grimstag, Mara, Lilith early-to-mid; Rev late; Vaelos late, hard-scaling; Allegro early); added the engine marks to each: 2 items / 3 items / level 6 (kits_o2.SPIKES).
Dec 11 (Dan: "next is how games end?"). 8 full games (seeds 11-18, cap 50 min, everything standard,
tools/o2_measure.py): no game ended. Tarrasque fell at 35.7-40.3 min in every game (Dec 9: 23-28 min; forced fight is
at 32:00), taken by the team behind on souls in 4 of 8; no Tarrasque taker won. Structures lost per team by 50:00:
1-6 of 9; only 3 Batteries fell in 8 games; no Mainframe was ever hittable. First Pillar fell at 17-30 min.
Kills 63-82 a game (target about 60). Manticore 5-6 times a game. Structure numbers were never retuned to the O2
Heroes' scale (Dan's "similar changes", Dec 10).
Dec 11 (Dan: "AI should play giga aggressive with Tarrasque and Tarrasque buffs should be so large, buff havers should
want to force fight at all costs"). TARRASQUE_V2 (Claude's numbers): holders +25% damage, +50% more vs structures, 20%
less damage taken, execute under 20% (was 15%), revive kept; holder AI: engage at 0.75 (normal 1.1), leave under 0.5
(0.8), the buff counts in fight strength, closer push with 4+ at 0.6 of defenders down to 30% health, no farm-first,
low line 15%. 8 full games (same seeds, cap 50): 4 ended (46.0, 48.8, 49.2, 49.6 min), every one won by the Tarrasque
holder; in 3 more the holder had destroyed both enemy Batteries (Mainframe open) by 45.7-47.8 but not finished; in
all 8 the holder pushed hard after the take. Was 0 of 8. Made standard.
Mismatch found: engine Tarrasque spawns at 35:00 (Dan, Dec 10) but the Map Spec still says contestable from 22:00 and
forced at 32:00; games end 46-50 min against the 25-35 min target (Dec 8).
Full suite with TARRASQUE_V2 standard: 201 passed. Dan heads-up (Dec 11): a planned character with a Rem-style Lil Helpers ability that empowers troopers; not built. Notes: trooper buffs are easy (statuses + _dealt_mult); interacts with good-wave rotations, meet positioning and tower % damage (decide whether tower % ignores the extra resist); the AI (where to send, enemy response) is the real work.
Dec 11 (Dan: rescale the structures first). Structures like the camps: health x0.6 (Pillar 3,600, Bastion 5,400,
Battery 7,200, Mainframe 10,800), damage x0.8 (96 / 128 / 160 / 208 a shot); O2_STRUCT_OLD=1 restores the old ones.
8 full games (same seeds, cap 50): all 8 ended, at 38.4-45.8 min (median about 42), every one won by the Tarrasque
holder (Tarrasque at 35.8-38.9 min; closing took 1.0-8.9 min). First structure falls at 16.9-21.8 min. Kills 51-71.
Before the rescale: 4 of 8 ended at 46-50 min.
Full suite with the structure rescale: 201 passed. Map Spec structure health and damage updated. Dan (Dec 11): target game length is now 30-40 minutes (was 25-35, Dec 8); Build Plan updated, plus a 'Games end' paragraph.
Dec 11 (Dan: "move Tarrasque to 30:00 and test on same games"). Tarrasque spawn 35:00 -> 30:00. 8 full games: all 8
ended at 34.2-44.6 min (median 39.3; 5 of 8 inside 30-40: 34.2, 35.6, 37.6, 38.6, 39.9; over: 41.5, 42.3, 44.6),
every one won by the Tarrasque holder (taken 30.9-33.9 min); closing took 3.4-11.8 min (longer than with a 35:00
Tarrasque, since teams are less built). Kills 49-71. Was: 38.4-45.8, median 41.8. Phase 3 and 6b tests pass (19).
Map Spec updated: Tarrasque spawns at 30:00; its buff text now has the Dec 11 holder buff.
Dec 11 (Dan: "tighten closing a tiny bit"; 6 of 8 inside 30-40 is enough). Tarrasque holders' bonus vs structures
+50% -> +65%. 8 games: all ended at 34.3-43.6 min (median 37.7), 7 of 8 inside 30-40 (only seed 12 at 43.6), every
one won by the Tarrasque holder; kills 40-69. Full suite: 201 passed. Map Spec and Build Plan updated.
Dec 11 (Dan: "im ready"). Rev check, 8 games each, souls at 30:00 (now / no tower penalty / 18% line):
  Vaelos 35.4k / 33.4k / 34.2k | Lilith 21.9k / 20.8k / 21.5k | Mara 20.9k / 20.1k / 20.5k | Rev 18.7k / 17.9k / 17.1k
  Grimstag 15.0k / 15.0k / 15.6k | Allegro 12.3k / 10.8k / 12.0k | six 124.3k / 117.9k / 120.9k (Rev sd 2.0-3.2k)
  Neither the tower penalty nor the 20% line costs Rev: switching either back doesn't raise her. Her earlier 20.5k
  (18% line, no tower penalty, before the structure rescale) was within the normal swing. Side farmers now sit at
  ~19-21k against mid's ~35k.
Dec 12 (Dan: mid is too safe and sterile; roams are core to O2 and the first 14 minutes should have lots of roaming
and kills; only the support / flex roam, the side carries stay; the jungler ganks as part of jungling). Found: with
farm-first, laners never roamed before 14:00 (0 roams a game); unblocked for everyone, 12.8 roams a game but almost
none to mid (a side lane to mid is ~24 s by the roam rule, the cap was 15-20 s) and 0.2 kills from them.
Switch O2_ROAM_LANING (off by default): in the laning phase only the side partners (Grimstag, Allegro) roam, the
enemy mid laner is always a worthwhile target, walking cap 30 s. 8 games, first 14 minutes (blocked / partners roam):
  roams 0 / 39.2 a game (to Vaelos 20 a game), kills from roams 0 / 1.8, all kills 5.5 / 6.6, jungler ganks 5.1
  souls at 14:00: Vaelos 17.7k / 8.4k | Mara 7.3k / 9.0k | Rev 6.4k / 6.8k | Grimstag 4.2k / 3.7k | Allegro 5.9k / 4.2k
  | Lilith 4.8k / 5.1k. Vaelos deaths 0.0 / 0.1: roams zone him off his wave but almost never kill him.
Dec 12 (Dan: 39 roams too many; wants carries 7-9k at 14:00, Vaelos usually richest but close, Rev a bit higher;
roams impactful rather than lethal). Switches O2_ROAM_CD (cooldown after a roam ends) and O2_ROAM_PUSHED (enemy mid
worth a roam only when pushed up: our half, far from his tower, or under 60%). 8 games, first 14 minutes, partner
roams + 60 s cooldown + pushed-up rule: roams 20.6 a game (13.8 to mid), roam kills 1.1, kills before 14:00 6.2,
Vaelos deaths 0.2; souls at 14:00 Vaelos 9.1k | Mara 8.7k | Rev 6.5k | Grimstag 3.7k | Allegro 5.0k | Lilith 5.1k;
team souls 38.1k (no roams 46.3k: zoned farm mostly dies untouched).
Dec 12 (Dan: build step 2). Switch O2_MID_PRIO: in the laning phase, with the enemy mid laner dead or seen 45 m+
away (pushed off, roaming or home), the mid laner shoves the wave into the enemy tower (keeps the last hits it gets).
8 games, first 14 minutes, partner roams + 60 s cooldown + pushed-up rule + mid priority: roams 23.0 (15.6 to mid),
roam kills 1.1, kills before 14:00 7.1, Vaelos deaths 0.4; souls at 14:00 Vaelos 9.2k | Mara 8.9k | Rev 7.0k |
Grimstag 4.7k | Allegro 4.5k | Lilith 5.3k; team 39.6k (38.1k without step 2); structure damage by 14:00 about
1,700 a team. Carries all within 7-9.2k with Vaelos just ahead (Dan's target). Dan's notes for later: Grimstag
about 5k and Allegro 3.5-4k; Rev 7-7.5k+; a wider jungle spread (gank-heavy and poorer vs fed).
Dec 12 (Dan: "yes"): roaming package standard (partner-only laning roams, 60 s cooldown, pushed-up rule, mid
priority). 8 full games (cap 50): all 8 ended at 32.8-42.6 min (median 39.8; 5 of 8 inside 30-40, was 7), every one
won by the Tarrasque holder, kills 36-72 (mean 54, unchanged). Souls at 30:00 (8 games; before -> now): Vaelos 35.4k ->
21.9k | Mara 20.9k -> 24.6k | Rev 18.7k -> 17.4k | Grimstag 15.0k -> 14.3k | Allegro 12.3k -> 10.3k | Lilith 21.9k ->
22.4k | six 124.3k -> 111.0k. Mara overtakes Vaelos after laning; team farm down 13k (zoned farm dies untouched).
Full suite with the roaming package: 199 passed, 2 failed. Fixed: the mid priority shove chased the wave into enemy
structure range (skill test's tower-range check); it now only goes after troopers outside enemy structure range;
the 14 lane tests (6a) pass. test_losing_lane_plays_safe: 3 seeds 39 on vs 18 off; 8 seeds 112 on vs 114 off - the
rule makes no difference (luck-based test); recommended to Dan to retire it.
Dec 12 (Dan: "yes", retire the losing-lane rule). Retired, then the full suite failed test_enemy_taking_an_objective_
draws_a_fight (seed 61: no contest fight without the rule). 8 games (seeds 61-68, 30 min): contest fights 18 without
the rule (2 games with none) vs 30 with it. The rule doesn't change lane deaths but does change objective contests,
so it was put back (LOSING_RULE switch, on) and its test restored until Dan decides. Mechanism not yet understood.
Dec 12 (Dan: dig into why). 24 games each way (seeds 61-84, 30 min): objective contest fights average 3.46 a game
with the losing-lane rule and 3.46 without (sd 2.3-2.7; games with none 3 vs 2). The earlier 30 vs 18 was noise;
with the rule off and meet positioning off too: 26 in 8 games. Rule retired (LOSING_RULE False) and its test removed.
test_enemy_taking_an_objective_draws_a_fight changed from "seed 61 has a contest" to "seeds 61-64 together have at
least 6" (about 14 expected; these have 11: 4, 0, 7, 0). Fight tests pass.
Dec 12 (Dan: "yes", post-laning farming). Switch O2_SOAKERS: listed Heroes stay farm-first all game (skip sieges,
roams, dens, Tithe and defending outside their lane; join the Manticore within 60 m, the Tarrasque always, closer
pushes and fights that reach them). 8 games, souls at 30:00 (roaming now / Mara+Rev soak / Mara+Rev+Vaelos soak):
  Vaelos 21.9k / 23.0k / 28.7k | Mara 24.6k / 31.7k / 30.4k | Rev 17.4k / 19.2k / 18.5k | Grimstag 14.3k / 11.8k /
  10.9k | Allegro 10.3k / 9.3k / 9.6k | Lilith 22.4k / 21.4k / 18.6k | six 111.0k / 116.4k / 116.7k
  Income 14-30 min (all six): now kills 34%, troopers 32%, camps 17%, objectives 11%, structures 6% | side soak
  troopers 52%, kills 19% | all three soak troopers 63%, kills 10%. Rev barely gains from soaking (+1.8k).
Dec 12 (Dan: middle ground; Rev and Lilith more farm; farm priority by power spike / composition). Switches
O2_SOAK_GROUP (soakers who still join sieges, defending and objective plays) and O2_SPIKE_PRIO (after laning,
teammates leave last hits near an unspiked 3-item carry to them). 8 games, souls at 30:00 (all three soak / middle
ground with Vaelos grouping / + spike priority): Vaelos 28.7k / 21.1k / 21.0k | Mara 30.4k / 32.4k / 31.8k | Rev
18.5k / 19.4k / 19.5k | Grimstag 10.9k / 11.9k / 11.5k | Allegro 9.6k / 8.8k / 8.7k | Lilith 18.6k / 19.4k / 19.4k.
After-14 income, middle ground: troopers 54%, kills 17%, camps 17%. Spike priority changes nothing: teammates rarely
take Rev's farm. Lilith's drop with soaking is kill income (3.8k -> 1.0k after 14:00); her camps stay ~11k.
Hypothesis: after laning Rev (melee) and Mara (ranged) soak the same physical lane against each other (both side
lanes are Mara+Grimstag vs Rev+Allegro), and Mara wins the wave, pushing Rev under her tower.
Dec 12 (Dan: "yes"). Lane swap with all three carries farming after laning (O2_SOAKERS=Mara,Rev,Vaelos, O2_SWAP_B=1),
8 games, souls at 30:00 (Rev vs Mara / Rev vs Rev): Vaelos 28.7k / 29.5k | Mara 30.4k / 29.2k | Rev 18.5k / 23.6k
(sd 1.8k) | Grimstag 10.9k / 9.2k | Allegro 9.6k / 9.2k | Lilith 18.6k / 18.8k. Rev's trooper souls after 14:00
10.0k -> 14.4k. Confirmed: Rev's low farm is the matchup (melee late carry farming against the ranged Mara).
Note: in a mirror, both teams swapping cancel out (same matchups); a lane-swap rule needs one side to choose.
Dec 12 (Dan: "yes", all three carries farm as standard + full-game check). 8 full games with Mara, Rev and Vaelos
soaking after laning: all 8 ended at 34.1-47.7 min (median 38.8; 4 of 8 inside 30-40), every one won by the Tarrasque
holder, but kills fell to 14-37 a game (mean 27; was 54, target about 60). Soaking left back off (switch) pending Dan.
Lane-swap rule built behind O2_LANE_SWAP (not yet tested).
Dec 12 (Dan: what are the outcomes of most fights?). tools/o2_fights_out.py groups deaths into fights (within 12 s of
the last death and 40 m of any death in it). 8 full games, current setup: 40 fights a game; 0-14 min: 5.1 a game,
all single deaths; 14-30 min: 18.9 a game, 1 death 72%, 2: 19%, 3: 7%, 4+: 2%, average 1.4, one team only 94%;
30+ min: 16.1 a game, 1 death 73%, 2: 17%, 3: 6%, 4: 4%, average 1.4, one team only 95%. With carries soaking: 24.5
fights a game, 14-30 min nearly all single deaths. Real teamfights (4+ deaths) are 1-5% of fights: fights are picks.

## Dec 12 - commitment curve test (O2_COMMIT, off)
- Built: group pull-out line by game time 0.80/0.65/0.50/0.35 (14/25/35 min); single Hero's fight line 30/27/24/20% (Dan's numbers).
- 8 full games (seeds 11-18) vs current: no real change. 4+ death fights late 2-5% both ways; 1-death fights 61-81% both ways; kills 50.6 vs 54.6; median end 38.2 vs 40.9; B won 7/8 (current 4/4, likely noise at 8 games).
- Why (probe, seeds 11-12, deaths after 25:00): victims had 0-1 allies within 40 m in 85-83% of deaths, against 2-4 enemies. Fight calls late are mostly vs 1 enemy (59-65%); retreat calls happen at ratios 0.01-0.4, far under any leave line. Fights are picks on lone Heroes, not groups pulling out. The leave line is not the cause; teams not grouping late is.

## Dec 12 - late-game grouping test (O2_GROUP, off) with the commitment curve
- Built: from 25:00 the five laners share one lane, the one where their wave is furthest up (moves only if another is 10% of the lane further); jungler keeps jungling.
- 8 full games (seeds 11-18), grouping + curve vs current: kills 57.6 vs 54.6; fights 25-35 min with 4+ deaths 13% (was 5%), 5+ 8% (0%); after 35 min 4+ 12% (3%), 5+ 7% (0%); traded fights 12-18% (5%); 1-death fights 55-62% (71-72%). Ends 35.9-46.5, median 42.2 (was 40.9), 3 of 8 in 30-40. Wins A 4 / B 4.
- Who still dies alone (4 games, after 25:00): 88 of 156 deaths had 0-1 allies within 40 m. Doing: in a fight 40 (chasing or diving ahead of the group), walking out low or recalling 36.

## Dec 12 - chase leash test (O2_LEASH, off), on top of grouping + curve
- Built: from 25:00 a Hero doesn't chase a target out of its reach with no teammate within 20 m (unless the target is under 25%); it falls back to the nearest teammate.
- 8 full games (seeds 11-18) vs grouping + curve: worse or equal. 4+ death fights 10%/8% (was 13%/12%), 5+ 6%/3% (8%/7%), kills 54.8 (57.6), median end 44.1 (42.2), seed 15 not ended at 50:00. Leash stays off.

## Dec 12 - item rework proposed (Items doc suggestions, not in the engine)
- Dan: engine stays as is for now; items next. Targets "worth about": Tier 1 ~60% of a finished League item, Tier 2 ~120-125% (5 slots, no boots). Rework into a main stat plus a few smaller ones it normally wouldn't have, not a flat multiply.
- Measured first: current items are 8-19% (Tier 1) and 10-59% (Tier 2) of a League item, priced with League's gold value per stat (AD 35, spell 20, health ~2.67, attack speed 25/1%) against ~3,000 gold. O2 spell ratios (0.5-0.95) and base damage are on League's scale.
- 55 suggestion cards laid in "Project O2: Items" for all 50 items plus intro text; flat barriers/heals proposed as % of max health; lifesteal kept at League level (15% on Tier 2). Waiting on Dan's accept/reject. No tests until all items are settled (Dan).
- Test (O2_ITEMS_V2, off; Tier 1-15 items only, 16-25 aren't built): 8 full games, seeds 11-18, current standard otherwise. Median end 31.4 min (was 40.9), range 26.2-35.3, 6 of 8 in 30-40, 2 end before the Tarrasque. Kills 43.5 per game (54.6), about the same per minute (1.39 vs 1.34). Fights 14-25 min bigger: 3+ deaths 15% (7%), 4+ 6% (1%); 25-35 min about the same (4+ 4% vs 5%). Wins A 5 / B 3. Cause of the shorter games not measured yet (guess: structures fall faster).

## Dec 12 - structures, Tarrasque, Manticore with the reworked items (Dan: structures a little tougher, Tarrasque back to ~35, Manticore buff a tiny bit stronger/longer)
- Switches (off): O2_STRUCT_HP_X (structure health multiplier), O2_TARRASQUE_AT (seconds), O2_MANTICORE_V2 (buff 420 s, +35% vs structures, +20% vs troopers; was 360 s, +25%, +15%; Claude's picks).
- New items speed sieges ~1.5x (4 games each, first to fall old -> new: Pillar 22.4 -> 16.7, Bastion 33.8 -> 22.4, Battery 38.3 -> 25.8 min). Manticore already taken every spawn, takers don't track winners.
- 8 games each (seeds 11-18, items v2, Tarrasque 35:00): structures x1.3: median 34.6, 5 of 8 in 30-40, 3 under 30. Structures x1.5 + Manticore v2: median 35.4 (26.8-41.2), 5 of 8 in 30-40, 2 under 30, kills 48.3.
- The two short games (x1.5 + Manticore v2) are stomps, not soft structures: seed 11 B won a fight at ~21:30 and took nine structures in 7 minutes (kills 24-15); seed 15 A lost its right lane by 16:42 and the kills were 26-10. Structure health won't fix those; defending/comebacks when behind would.
- Dec 12 (Dan: "yes"): standard now - reworked items (O2_ITEMS_V2 default on), structure health x1.5 (5,400 / 8,100 / 10,800 / 16,200), Tarrasque 35:00, Manticore buff 7 min / +35% structures / +20% troopers. Items doc: all 55 suggestion cards accepted. Map Spec: structure health, Manticore buff and Tarrasque time updated. Tests: phase 3 Manticore test and phase 5 item tests moved to the new numbers (item stat test now reads o2/items.py); full suite otherwise passed (166 + the updated phase 5 file, 50 pass).
- New standard + grouping + commitment curve (O2_GROUP, O2_COMMIT), 8 games seeds 11-18 vs new standard alone: median end 36.9 (35.4), 7 of 8 in 30-40 (5), shortest 29.4 (26.8); kills 51.1 (48.3); fights 25-35 min 3+ deaths 10% (6%), 4+ 4% (2%); after 35 min 3+ 12% (5%), 4+ 4% (0%). Much smaller fight gain than with the old items (13% / 12% 4+). Team A won 2 of 8 in both sets (same seeds) - watch for a side bias.
- Dec 12 (Dan: "yes. We really need to figure out fights but we're in a great spot"): late-game grouping (O2_GROUP) and the commitment curve (O2_COMMIT: group pull-out 0.80/0.65/0.50/0.35, single Hero 30/27/24/20% at 14/25/35 min) are standard. Phase 6 tests pass (47). Next: fights.

## Dec 12 - fight-start measurement (tools/o2_fight_starts.py, new standard, seeds 11-14)
- Hero-on-Hero hits grouped into fights (6 s / 40 m). After 25:00: 254 fights, 95 with a death.
- Deadly late fights: the smaller side had 1 Hero within 30 m of the first hit in 78 of 95 (picks). Median 3.7 Heroes ever fight; 1.7 alive Heroes within 60 m never join. 62% end within 2 s of the first Hero hit (median 0.4 s, p75 4 s); joiners arrive a median 8.5 s after the start. Only 4 fights had 3+ deaths, and those had ~10 Heroes fighting.
- Read: the late game is picks - a Hero caught alone dies in a burst before anyone can help; when both teams are all in, fights do get big. Caveat: the first Hero hit isn't the victim's first damage (troopers, towers, earlier pokes may have worn it down).

## Dec 12 - must-contest objectives and an all-game Tithe (Dan)
- Found: 0 of 12 Manticore/Tarrasque takes in 4 games had any enemy Hero within 40 m (team plan conceded on strength).
- Dan: Tithe spawns all game (now every 6 min from 12:00; O2_TITHE_ALL). Tarrasque is never given up. Manticore is contested unless down a decent amount or the fight would lose the game. Built (O2_MUST_CONTEST, default on): Manticore may be let go when down 15%+ souls, 2+ fewer Heroes alive, or both Batteries down (Claude's picks); the whole team goes (farm-first filter off after 14:00); no stand-off concede; fights at the objective at 0.5 (Tarrasque) / 0.7 (Manticore) of the enemy's strength (Claude's picks).
- 8 games, seeds 11-18, vs the standard before it: kills 67.5 (51.1); fights 25-35 min 3+ deaths 19% (10%), 4+ 6% (4%); after 35 min 3+ 24% (12%), 4+ 14% (4%); median end 40.8 (36.9), 4 of 8 in 30-40 (7), four games 41.7-42.4; A wins 5 / B 3.
- Presence (4 games): the Tarrasque is now taken after the defenders lose a fight there (1-3 of them left alive). Manticores: about half contested (e.g. 4v5, 4v2, 2v5, 1v6); the rest still had 0 defenders near, some with all six alive - not yet traced.

## Dec 12 - Manticore contest rate in the game report (Dan: aim 50-60%, 50% is fine)
- tools/o2_fights_out.py now reports each Manticore/Tarrasque take: Heroes of each team within 40 m, defenders who died within 50 m in the 60 s before, contested = either; plus the Manticore team calls.
- With that count the current standard already contests 20 of 25 Manticores (80%) and 6 of 6 Tarrasques over seeds 11-18. Claude's earlier 38% only counted defenders standing there when it fell; most "free" ones were fought for and lost (2-5 defender deaths just before). Trace of the rest: calls flip between wait and concede every 2 s as alive counts and soul lead cross the give-up lines.
- Test O2_MUST_LOCK (off): once a team commits to a Manticore contest it holds until it falls or the team is 3+ Heroes behind. 8 games: Manticore contested 20 of 24 (83%); kills 71.0 (67.5); fights 25-35 min 3+ 24% (19%), 4+ 11% (6%); after 35 min 3+ 41% (24%), 4+ 18% (14%), biggest 8 deaths; median end 37.6 (40.8), 6 of 8 in 30-40 (4); A wins 2 / B 6.
- Dan: 80% is a tiny bit too much (aim 55-60%). Tested with the lock on, 8 games each: give up the Manticore at 10% souls behind (O2_BEHIND_SOULS=0.90): contested 78%, fights smaller (35+ 4+ 9%), kills 63.4. Give up at 1 Hero down (O2_BEHIND_ALIVE=1): contested 81%, median end 40.5, 2 of 8 in 30-40. Must-contest off (O2_MUST_CONTEST=0): contested 17% (1 of 24 with a defender there at the fall), kills 52.6. The give-up lines barely matter; the rate is all-or-nothing on whether the rule is on. Defaults unchanged (0.85 / 2), both now env switches.
- Awareness test (O2_AWARE, off; Dan: contest "if you are aware of the Manticore"): both teams know the timer from 45 s before it spawns; once up a team must see an enemy within 30 m of it, see it hurt, or have a Hero within 60 m. With the lock, 8 games: contested 17 of 23 (74%), kills 66.3, fights smaller (25-35 4+ 4%, 35+ 4+ 5%), median 37.9, 7 of 8 in 30-40. Most Manticores are taken at spawn when both teams already know, so awareness barely bites, and it cost fight size.
- Higher Manticore fight line (O2_BEH_STAKE=0.85, with the lock): identical games to the lock alone (83%) - the stake never decides these fights.
- Read: the contest rate comes from grouping plus must-contest, not from any give-up or fight line. Defaults unchanged.
- Dec 12 (Dan: "for now"): the Manticore contest commit (O2_MUST_LOCK) is standard; the Manticore stays at ~80% contested until the Coach AI can decide when one isn't worth it. Tests: two phase 6b tests of the strength rule now run with must-contest off (the rule still applies to dens, the Tithe and a Manticore a team may give up); new test that a Manticore isn't given up. Full suite: 208 passed.

## Dec 12 - side-bias check (current standard)
- 16 new games (seeds 21-36): team A won 4, B 12. With seeds 11-18 on the same standard: A 6 of 24 (two-sided binomial p ~0.02). Same roster on both sides and a mirrored map, so this is an engine asymmetry, not chance. Not traced yet; it matters before any balance or ability numbers are read from games.

## Dec 12 - ability catalogue started (Hero Roster, Hero profiles tab, read in full)
- Kits written so far: the original six (in the engine) plus Uma, Nadaar, Maelyn, Ghasha. Ormund and Yago have stats but no kit; the other 16 named Heroes have no profile entry yet; slots 9 and 22 are empty.
- Side-bias trace, 16 games each on seeds 21-36 (baseline A 4 / B 12):
  - Team B's side lanes swapped (O2_SWAP_B, so the same duo faces the Manticore on both sides): A 5 / B 11. Not the lane matchup.
  - No Manticore (O2_NO_MANTICORE): A 7 / B 9.
  - Decision order alternating every tick (O2_ALT_ORDER, off): A 9 / B 7; Manticore takes 25 / 23. Every plan, fight and Hero decision ran team A first, then B; B reacted to A's same-tick choices.
  - Read: decision order is the likeliest cause. One 16-game set; worth a second set before calling it.
- Confirmation (16 new seeds 37-52, alternating order): A 8 / B 8; Manticore takes 24 / 22; median end 37.75, 10 of 16 in 30-40; kills 64.2; Manticore contested 72%. Across both sets: A 17 / B 15.
- Dec 12 (Dan: "Yes"): alternating decision order (O2_ALT_ORDER) is standard. Full suite: 208 passed.

## Dec 13 - Hero Roster recheck (Dan: everyone made has final stats/abilities)
- Correction: the Dec 12 read of the Hero profiles tab was cut off by the tool after the first page (it returned complete=false and Claude didn't check). The tab is 5 pages; read in full today.
- 28 Heroes have a full profile, base stats and kit (slots 9 and 22 are still open). Ormund has three moves written; his ultimate (the electric pull) is described in the kit summary but has no section or numbers yet.
- Base stats for Grimstag, Rev, Bluffstone, Vaelos and Wickward still carry a "preliminary" note.
- Engine vs roster: Grimstag (doc 730 +88 health, engine 706 +94), Rev (690 +90 vs 728 +71) and Allegro (640 +65 vs 605 +67) differ on health; Vaelos, Mara and Lilith match.
- Dec 13 (Dan: "the Roster is correct. Use the roster's numbers"): engine health set to the Hero Roster - Grimstag 730 (+88), Rev 690 (+90), Allegro 640 (+65). History: the engine matched the roster on Dec 10 and the Dec 11 growth x17/15 went into both; the roster's three entries changed after that and the engine wasn't synced. Roster stats are final, including the five blocks marked "preliminary". Tests: stat test moved to the roster numbers; the Assassinate test now reads the target's max health instead of assuming 706. Full suite: 207 passed + that test fixed (25/25 Hero tests pass).
- Dec 13: Ormund's ultimate (Magnet Pull) is now in the roster (doc rev 496). Ghasha's Heat from damage taken and fade rate were not written; Dan took Claude's starting values: 1 Heat per 15 damage taken from enemy Heroes, fade 10 per second after 5 s out of combat. Written into her Heat paragraph in the Hero Roster.
- Dec 13: "Project O2: Ability Build Plan" doc made (https://claude.ai/artifact/PqeURGHaafuvHpYi4nxfHd): all 22 unbuilt kits sorted move by move. 90 entries (88 moves + Heat + Rage): 43 small, 3 small-medium, 38 medium, 6 large (Stampede, Emberwall, Magical Friends, Boarding Swing, Dimension Door, Night Flight). Shared new rules listed; suggested 3-phase order (shared statuses, move mechanics, large jobs). Open: item builds and spike marks for the new Heroes, slots 9 and 22, items 16-25.

## Dec 13 - the project is named Dragnarok (Dan)
- Dan: Project O2 is now called Dragnarok ("Ragnarok with dragon", the battles of the dragons). All 12 docs renamed "Dragnarok: ..." with their top headings (Hero Roster, Items, Items (draft), Map Spec, Build Plan, Rules, Design Decisions, Glossary, Year 0 Free Agents, Naming Rules, Phase 6 Plan, Ability Build Plan). The Hero Reference Sheets design canvas keeps its old title (this tool can't rename that type). Code folders and file names stay as they are.
- Seen while renaming: Dan split the Hero profiles tab into one tab per role (Frontliners, Bruisers, Casters, Marksmen, Supports, Assassins); Ghasha's Heat values carried over.

## Dec 13 - items 16-25 in the engine (Dan: "Items 16-25")
- Built all 20 (Tier 1 and Tier 2 #16-25, Items doc placeholders) and their rules: healing and barrier power (heals and barriers granted by abilities and item actives; not lifesteal, regen or passive item heals - PICK), penetration (adds, cap 25%, applied to resist before shreds), slow on hit, thorns (Spell damage, next tick, triggers nothing else - PICK), crowd control reduction (stun/root/disarm/slow/knockup/tether), damage vs Heroes below 50%, troopers and monsters, far shots, max-health hits (not structures; cap 40 on troopers/monsters), first hit after 5 s without hitting or being hit by a Hero, kill/assist and monster-kill heals, Pit Fighter's Belt stacks (one a tick, 5 max), Beggar's Purse (souls only, no XP - PICK), Field Rations, and actives Saint's Reliquary, Shepherd's Crook, Warhorn of Marching, Shadow Cloak. Barriers now go through grant_barrier. 23 new tests (tests/test_items16.py).
- Found: the AI never pressed any item active but Blink (Guardian Banner, Duelist's Sash, Last Stand, Blessed Boots bought, never used). Added use rules (PICK, jobs.item_actives; switch O2_ITEM_ACTIVES, off): Sash under 0.5 s+ hard CC with an enemy Hero within 15 m; Last Stand under 25% and hit by a Hero in the last 1 s; Banner with 2+ allies within 10 m and one just hit; Reliquary when 2+ allies near are under 70% or one under 40%; Crook on an ally near under hard CC; Cloak, Warhorn, Boots on escapes.
- New builds using the items (PICK, kits_o2.BUILDS16; switch O2_BUILDS16, off): Grimstag Barbed Gauntlet start; Rev Iron Will; Vaelos Witchbane Needle; Mara Hobbling Bolt, Longbow, Trollhunter's Edge; Allegro the doc's support path (Beggar's Purse, Healer's Charm, Saint's Reliquary, Banner, Crook, Echo Stone, Warhorn); Lilith Stiletto, Beastbane, Backstabber's, Reaper's Scythe.
- With both switches off the game is unchanged: seed 37 matched the previous commit fight for fight.
- 16 games each, seeds 37-52. Current standard (fresh, after the Dec 13 health sync): median end 39.5, 9/16 in 30-40, kills 70.0, Manticore contested 88%, A 5 / B 10 / 1 unfinished (50:00 cap). New builds only: median 33.7, 7/16 in 30-40 (6 before 30:00), kills 59.8, contested 85%, A 6 / B 10. New builds + actives: median 38.45, 9/16 in 30-40, kills 67.0, contested 79%, 35+ fights 3+ 32% / 4+ 14% (standard 23% / 12%), A 6 / B 10. Actives per game: Reliquary 14.8, Banner 9.1, Last Stand 3.8, Blink 3.8, Crook 0.8, Sash 0.2. Cause of the shorter build-only games not measured. B won 10 of 16 in all three sets (same seeds, so not independent); the earlier 8-8 on these seeds was before the health sync.
- Dan: "yes and yes" - new builds + item actives are standard (O2_BUILDS16, O2_ITEM_ACTIVES default on), and check the side bias on new seeds.
- New standard, 16 fresh seeds 53-68: median end 38.35, 8/16 in 30-40, kills 66.7, Manticore contested 95% (41 of 43), takes A 19 / B 24, wins A 6 / B 10. With seeds 37-52 on the same build: A 12 / B 20 of 32 (two-sided p about 0.22): a lean to B, not proven. Actives per game: Reliquary 15.6, Banner 7.4, Last Stand 3.6, Blink 2.8, Crook 0.9.
- Full suite on the new defaults: 251 passed.
- Iron Will narrowed to the Items doc ruling (Dan relayed, Dec 13): shortens stuns, roots, disarms and silences only, not slows, knock-ups, tethers or shreds. Item tests 93 passed (no other test touches Iron Will).
- Dan sent the latest roster export (data/dragnarok_heroes.json, all 30 Heroes with builds, skill orders and spikes; reference copy for ability work). Checked against the engine: the six engine Heroes' builds match the new standard. Fixed per Dan: Lilith move speed 7.5 (was 7.55) and attack range 2.6 (was 2.5); crowd-control dispel (Duelist's Sash, Shepherd's Crook) now removes crowd control only (stun, root, disarm, knock-up, tether, silence) - slows, damage over time and shreds stay (Roster conventions). Skill orders differ for Grimstag, Rev, Allegro and Lilith; left as they are - Dan is revising skill orders and will say when done. Full suite: 251 passed.
- Dan revised skill orders (new roster export saved over data/dragnarok_heroes.json; only skill orders and their notes changed, plus second orders for other positions: Elowen SDC, Ivar Jungler, Miyabi Tank, Seira ADC). Engine set to match: Vaelos Chain Lightning, Cinder Burst, Cold Cone; Allegro Lullaby, Fanfare, Heckle (was Heckle first; differed from the Roster before this change too). Grimstag, Rev, Lilith, Mara already matched. Full suite: 251 passed.
- Future order agreed (Dan, Dec 13), written in the Build Plan doc: phase 1 abilities (after adding Miyabi and Puck to the Ability Build Plan and agreeing spike marks), then speed up the engine (profile first; maybe decide 2-4 times a second; no separate quick-sim engine), then a week-runner for Dan's own computer, then a basic replay viewer. Polished visuals much later.
- Ability Build Plan updated (Dan, Dec 13): Miyabi and Puck added (now 24 Heroes, 98 entries: 44 small, 6 small-medium, 42 medium, 6 large). Puck goes in phase 1 after weaken and a new full dispel; Miyabi in phase 2 (hold to charge). New rules listed: full dispel (also fits Qadir's Chalice), extra basic strikes, burn stacks, dash to an ally. Open questions updated: builds settled in the Roster, items 16-25 built, second positions noted; spike marks still open.
- Spike ladder (Dan, Dec 13: "simple works"): marks set from each Hero's Roster label - Early level 6, Early/Mid 2 items, Mid 3, Mid/Late 4, Late 5 (kits_o2.SPIKE_LADDER / SPIKE_LABEL; O2_SPIKE_OLD=1 restores Late = 3 items). Only Rev and Vaelos change (3 -> 5 items). Game logs now record every buy with its minute.
- Test, 16 games each on today's code, seeds 37-52. Old marks: median end 37.9, 8/16 in 30-40, kills 70.1, 35+ fights 3+ 38% / 4+ 25%, Manticore contested 79%, A 7 / B 9. Ladder: median 38.2, 10/16 in 30-40, kills 61.9, 35+ fights 3+ 24% / 4+ 9%, contested 85%, A 5 / B 11. Rev and Vaelos reach 5 items sooner (26.5 vs 29.9 min; 21.4 vs 23.5) because they keep farm priority until then.
- Measured item timings (median minute to hold N items, old marks): Vaelos 2/3/4/5 items at 6.6/12.6/19.5/23.5; Mara 8.8/15.7/21.2/23.3; Lilith 12.0/18.9/23.0/26.7; Rev 10.0/18.0/26.0/29.9; Grimstag 17.0/25.9/30.3/38.6; Allegro 14.9/24.6/30.6/36.7. The same item count comes 8-15 minutes later for the tank and support than for the carries, so an item ladder does not mean the same time for every role. Decision pending with Dan; ladder left uncommitted.
- Dan chose option B: spike marks by game time, same for every role (Early level 6, Early/Mid 12 min, Mid 16, Mid/Late 20, Late 24; Claude's minutes from the measured timings). 16 games, seeds 37-52, against the old marks: median end 34.85 (37.9), 7/16 in 30-40 (8), 4 before 30:00, kills 53.8 (70.1), 25-35 fights 3+ 11% (21%), 35+ fights 2.9 a game (5.8), 3+ 26% (38%), Manticore contested 58% (79%), A 8 / B 8. Late = 24 min keeps Rev and Vaelos farming (skipping team jobs) far longer than before (their 3-item mark came about 18 and 13 min): fewer kills and smaller fights; the lower contest rate comes from that too, not from better contest decisions. Not committed; next step pending Dan.
- Dan, after the two ladder tests: spikes should come from measured gameplay, not be assigned; a late spike means about 32-35 min in 30-40 min games; early Heroes should farm better than late ones (to revisit). Agreed: (1) code back to the saved standard - the ladders are removed, the current six keep their tested marks; (2) new Heroes borrow the closest existing Hero's mark by Roster label until power curves are measured (kits_o2.SPIKE_INTERIM: Early level 6, Early/Mid and Mid 2 items, Mid/Late and Late 3 items; Claude's pairing). Seed 37 matches the old-marks run fight for fight; targeted tests pass. Buy timings stay in tools/o2_fights_out.py. Power-curve measurement (equal-play batches) goes on the future list next to the replay viewer.

## Dec 13 - phase 1 abilities
- Shared statuses built (tests/test_statuses.py, 10 tests): silence (no casts; walks, attacks, items; interrupts casts and channels - PICK for casts), grounding (no movement abilities or Blink), nearsight (sight and enemy targeting cut to own attack range; ground-aimed casts still allowed - PICK), taunt (forced to attack the taunter, no casts or orders), attack speed slow (strongest only), can't die (health floors at 1, blocks the Tarrasque execute), full dispel (all non-ultimate enemy debuffs incl. damage over time and bleeds; debuffs from ultimates are tagged, projectiles from ultimates too), cooldown resets on takedowns (window after hitting the victim, or any takedown). Taunt, grounding and nearsight count as crowd control for item dispels. Weaken, true damage ("pure") and untargetable (Last Stand's state) already existed.
- Rev's Ascendant Form now uses the full dispel (Roster: "Full dispel on cast"): clears damage over time, leaves ultimate debuffs. This is the only change to the current six; seed 37 differs only through it (checked by restoring the old dispel: identical).
- Yago built (tests/test_yago.py, 7 tests): Liquid Courage (damage reduction + next 3 attacks within 5 s empowered), Cask Bomb (thrown, bursts on the first enemy, silence; speed 25 m/s PICK; bursts at max range if it hits nothing - PICK), Stumble Sway (fixed dash; weave is look only), Shared Round (stuns him and the nearest enemy Hero within 4 m, burn per Roster tick, T2 regen after). Base stats, skill order, job tags and build from the Roster; spike mark borrowed (Early/Mid: 2 items). Not yet in any game lineup.
- Hester built (tests/test_hester.py, 5 tests): Bright Tonic (heal over time on an ally or himself; healing power applies), Whetstone Dust (attack speed and AD on an ally or himself), Hardening Powder (ground burst: barrier on allies, SD damage on enemies; bursts as the cast ends - PICK), Quarry Haze (a 12 m zone nearsighting every Hero inside, his team too, and burning enemies). Ally-target moves can now include the caster (SELF_OK_KINDS). Stats, skill order, job tags and build from the Roster; borrowed spike Mid/Late (3 items).
- Maelyn built (tests/test_maelyn.py, 7 tests): Breach (SD burst + knockback in the direction she picks: away to peel or toward her to pull; a pull stops 1.5 m from her - PICK; AI: push away when the enemy is within 6 m of her or a back-line ally, else pull - PICK), Rushing Current (line damage, then a 4 s water line speeding her and allies, lingering 1 s), Deluge (zone: burn, 30% slow, +15% both resists for her only while inside), Maelstrom Shell (overhealth and speed on herself or an ally for 3.5 s, then a burst that stuns and heals; AI wraps the ally or herself with the most enemy Heroes within the burst, 2 at least - PICK). Also fixed: Liquid Courage and Shared Round weren't reachable by the fight AI (jobs._reach); now they are. Build: the Tank build from the Roster.
- Thalia built (tests/test_thalia.py, 5 tests): Rune Shot (fixed 0.75 s charge-up she walks through at -40% speed - new cast_move rule; then a piercing line hitting every enemy once), Trailblazer (passive: +2% attack speed per landed attack, 5 stacks, gone 3 s after her last attack; active: reveals a 6 m strip across the map for 4 s - all at once, PICK: no speed given; AI: fires it at the Manticore or Tarrasque when her team is heading there and no enemy is seen near it - PICK), Wild Gallop (speed + flat AD - new ad_flat status; resets on any kill or assist), Rootbreaker (3 lines in a 30 degree fan, each enemy hit and rooted once). Stats, skill order, tags and build from the Roster; borrowed spike Mid (2 items).
- Kairon built (tests/test_kairon.py, 7 tests): Broad Stroke (6 m wide band over its range, all at once - PICK: no speed; 2 charges at T3 via the existing charges rule), Inkblot (projectile bursting on the first enemy or at range: full damage direct, half in the splash, disarm on all; speed 25 m/s PICK), Wet Paint (a wall across his aim, PICK; lines-you-cross rule: an enemy that walks through it is hurt and SD-shredded once per cast; AI paints it 2 m behind the target - PICK), Portrait Paint (ally: heal and +25% speed per second; enemy: damage and 25% slow; breaks on stun, silence, knockback/pull or past 20 m; AI: save an ally under 40% with an enemy within 8 m, else paint a seen enemy under 50% - PICK). New: any-Hero targets (ANY_HERO_KINDS). Stats, skill order, tags and build from the Roster; borrowed spike Late (3 items).
- Bluffstone built (tests/test_bluffstone.py, 8 tests): Faultline (a line from his feet - PICK - that hits, then hits again 1 s later; new after() timer), Quicksand Pit (slow inside; root after 1.5 s without leaving, once per enemy per pit; leaving resets the clock), Inner Vessel (untargetable - Last Stand's state - then a burst where he went in; holds the full time, PICK; T2 speed after), Deep Wish (allies inside can't die; T1+ heal 5% max health per second; AI shelters an ally or himself under 35% with an enemy within 8 m - PICK). Stats, skill order, tags and build from the Roster; borrowed spike Mid/Late (3 items).
- Ivar built (tests/test_ivar.py, 6 tests): Gloaming (invisible after a 1 s fade-in for 8 s, +10% speed; enemies within 3 m still see him; attacking or casting ends it and gives +15% damage for 4 s; resets if a Hero he hit within 5 s dies), Barbed Bolt (projectile at the first enemy Hero: damage and slow; T3 +40% vs Heroes under 40%; speed 30 m/s PICK), Murk Flask (zone nearsighting enemy Heroes inside; +15% speed for him inside), Nailstorm (+25 per attack, +2 m range, attacks pierce a 1 m line - width PICK - later targets 70%; casting it keeps him hidden). Lilith's Vanish uses the same invisibility code; attacking now ends any hide, even while fading in. Stats, skill order (ADC), tags and build (ADC) from the Roster; borrowed spike Mid/Late (3 items).
- Puck built (tests/test_puck.py, 6 tests): Ripple Slam (damage and knock-up around him), Shelter Step (a short aimed dash, or a longer dash to an allied Hero or trooper - stopping 1 m beside them, PICK - shielding both; dash time 0.25 s PICK), Kinship (bond one ally, two at T3, 60 s: resists for them and Puck, flat part doubled within 6 m; a new bond ends the oldest), Respite (full dispel on allies around him, weaken on enemies growing with AD). AI (PICK): bond the Marksman, then a Caster, then the nearest ally; Shelter Step to an ally under 60% just hit by a Hero; Respite when 2+ allies near him are held or slowed, or 1 and 2+ enemy Heroes are in range. Stats, skill order, tags and build from the Roster; borrowed spike Early/Mid (2 items). Phase 1's eight Heroes are built.
- Full suite after phase 1: 312 passed. Ability Build Plan doc: Phase 1 progress section added (everything built, all of Claude's calls listed for Dan).
- Dan reviewed all 37 phase 1 calls: all approved except three. (22) Portrait Paint also paints the lowest-health enemy in a pick-off - built; Claude's reading of a pick-off: a seen enemy Hero with no other enemy Hero within 10 m and one of Kairon's allies within 12 m. (24) Inner Vessel: full time when dived on (under 40% with 2+ enemy Heroes within 6 m, or just hit with one that close), or used to dodge one ability aimed at him (an enemy cast at him or within 3 m of him going off in 0.25-0.6 s) and then recast to come out 0.5 s after it goes off (PICK); the recast ends it early and the burst goes off. (8) Shared Round: Yago can recast to end it early - not built yet, details asked.
- Dan (8): Shared Round recast ends it early - both stuns and the burn stop (recast works while Yago is stunned). AI recasts only if Yago is under 30% or no ally is within 12 m of the target (Dan: only those two). Tests pass (220 in the related files).
- Full suite after the phase 1 review changes: 318 passed.
- Random test lineups (Dan, Dec 13): each team rolls a random built Hero per position - 1 Jungle, 1 SDC, 1 ADC, 1 Tank, 1 Support and a flex Tank-or-Support slot; no duplicates within a team, overlap between teams allowed (o2/draft.py, tests/test_draft.py). Lanes (PICK, like the six-Hero lineup): SDC mid; ADC left (farmer) with the other Tank or Support; right lane a Tank (farmer) with a Support. Farmers are now set per Hero (Brain.is_farmer) instead of by name. Second positions: Grimstag and Ivar as Junglers and Maelyn as a Support use builds read from the Roster's notes (PICK), Ivar's Jungler skill order from the Roster. tools/o2_fights_out.py now uses random lineups by default (O2_LINEUP=o2 for the fixed six) and records them. Seed 37 random game ran clean (47.2 min, 82 kills); in a 25-min game every new Hero used all four moves.
- First random-lineup batch, 16 games, seeds 37-52 (tools/o2_fights_out.py now records per-Hero K/D/A, souls and Hero damage): median end 35.5 (fixed six: 38.45), 9/16 in 30-40, 3 before 30:00, kills 57.4 (67.0), 25-35 fights 3+ 15% (19%), 35+ fights 3.8 a game (5.0), Manticore contested 74%, A 4 / B 12 (lineups differ per side, so not a clean side test). Per-Hero win rates (9-20 games each, too few to judge balance): Thalia 62%, Hester 62%, Mara 57%, Grimstag 56%, Maelyn 55%, Allegro 54%, Ivar 53%, Vaelos 53%, Bluffstone 47%, Kairon 44%, Puck 44%, Yago 42%, Rev 31%, Lilith 27%. ADCs take most kills (Thalia 16.2, Mara 15.7 a game). Cause of the lower kill count not measured.
- Phase 2: Torvar built (tests/test_torvar.py, 8 tests). Rage passive (new PASSIVES_O2): percent of health lost plus Frenzy, up to 100; +0.3% attack speed and 0.12% healing from all damage dealt per Rage. Headlong (leap, landing burst, +20 Frenzy on a Hero hit, +10 on minions only), Whirling Axe (spin, +50% to troopers, heal per enemy hit growing with Rage), Longhaul (chain-axe projectile, minions block - speed 30 m/s PICK; chain 4 s, breaks past 12 m or 3 m past the landing point; recast launches him beside the target - 1.5 m short, PICK - for damage and +15 Frenzy; cooldown starts when the chain ends, half if it missed; AI launches at once onto a chained Hero - PICK), Warpath (Rage floor 50, +30% attack speed, Rage healing x1.5, cleave 40% AD within 3 m, ignores slows). Joins random lineups as a Jungler.
- Jiao built (tests/test_jiao.py, 6 tests): Still Point (next attack within 4 s reaches 4.5 m, adds bonus + missing-health damage and roots), Crane Vault (vault, slow around the landing; a Hero caught opens a 3 s recast that dashes onto an enemy Hero within 6 m - only toward a Hero; AI dashes at once - PICK), Deflection (blocks basic attacks from enemy Heroes, troopers and camp monsters - not towers or objectives - then attack speed; AI also uses it while clearing camps, per the Roster), Typhoon (spin: can move, can't attack or cast; knock-up on first touch, burn, damage reduction; T3 decaying speed). Joins random lineups as a Jungler.
- Syrelle built (tests/test_syrelle.py, 7 tests). New mechanics: recasts that take a fresh aim (recast with a point), a hold-to-charge ultimate. Binding Curse (projectile stopping on the first enemy: damage + silence; 30 m/s PICK), Soulrend (three lunges, each aimed, each stopping on the first enemy, +25% per earlier hit on that target; 2 s windows; cooldown after the third or when the window runs out; lunge time 0.15 s PICK; AI keeps lunging at the Hero she hit - PICK), Soul Sentinels (each strikes whatever her abilities hit; Hexfall once per cast), Hexfall (charge up to 3 s at -60% speed; range, width and damage grow; release on recast or at full charge - at the nearest enemy Hero in reach, PICK; executes Heroes left under 12%; a stun or silence while charging loses it - PICK; AI releases early when the hit would execute a Hero in reach - PICK). Joins random lineups as a Jungler.
- Rhomir built (tests/test_rhomir.py, 6 tests): Grand Salvo (4 missiles 0.15 s apart, each steered toward his aim and stopping on the first enemy; 35 m/s PICK), Forcecage (a 6 m ring rising after 0.5 s; enemies crossing its edge in or out are slowed 60%, allies pass), Shove Off (damage, 4 m knockback, 30% attack speed slow), Change of Scenery (swap places with an enemy Hero, both locked 1 s, small hit, heal 120 + 30% of damage taken in the last 4 s - Heroes now keep a 5 s damage-taken log). AI for the swap (PICK): engage - drop an enemy back-liner 8+ m away into his team when 2+ allies are within 8 m of him; escape - under 30% and just hit, trade places with an enemy 10+ m away. Joins random lineups as an SDC.
- Nadaar built (tests/test_nadaar.py, 5 tests): Iron Scales (barrier; thorns on every enemy Hero that basic-attacks him for the full duration, AD damage PICK), Warding Bond (takes a share of every hit on allied Heroes within the radius, through his own resists; burst at the end = 60 + 40% SD + share of everything he took, counted up to 500 - PICK reading of the Roster's '50% (up to 250)'), Quelling Roar (weaken + slow on enemy Heroes, no damage), Draconic Dominion (new 'leash' status: target held within 7 m, a dash that would break it stops at the edge; steals 15% AD and AS, 15 resist points (not below 0%), 15% move at T3, he gains the same amounts; a cleansed leash ends the steal - PICK). AI: Warding Bond only with an allied Hero inside it near an enemy (PICK); Dominion on the fight target in reach. Rhomir fix: Grand Salvo added to the lane poke list (was only cast in fights: 8 casts/20 min -> 23 on seed 45). Found: 7 other Poke-tagged phase 1/2 moves are not in the lane poke list either (Cask Bomb, Rune Shot, Broad Stroke, Inkblot, Wet Paint, Barbed Bolt, Binding Curse) - asked Dan.
- Dan (Dec 13): 'fix' - all 7 Poke-tagged moves added to the lane poke list (Cask Bomb, Rune Shot, Broad Stroke, Inkblot, Wet Paint, Barbed Bolt, Binding Curse). Seed 45, first 20 min: Rune Shot 20 -> 31 casts (1246 -> 4920 to Heroes), Inkblot 636 -> 1023, Barbed Bolt 1490 -> 1709; one game, it diverges after the change, so not a measurement.
- Ormund built (tests/test_ormund.py, 5 tests): Overcharge (move speed, % max-health regen via new pct_regen status, 10 + SD bonus Spell damage on each basic attack), Thunderclap (damage to all, taunt + T1 10% weaken on enemy Heroes only; the roster's first taunt in use), Ball Lightning (25 m/s PICK until it touches the first enemy, then 3 m/s for the rest of its 14 m; slow refreshed while inside, lingers 1 s; burn per second), Magnet Pull (drags 3 m/s toward him, stops ~1 m short; target can't walk but can attack and cast; its own dash or a knockback takes over; breaks if he is stunned/silenced or the target is beyond 14 m (21 at T3)). Ball Lightning on the lane poke list (Poke tag). Seed 37, 20 min: all four used (Ball 19, Overcharge 17, Thunderclap 8, Magnet 4).
- Qadir built (tests/test_qadir.py, 7 tests): Shooting Stars (arrow 30 m/s PICK, bursts on the first enemy or at range end into evenly spread stars, 20 m/s PICK, 5 m each, up to 2 wall bounces reflected off the wall's axis; PICK: a star can't hit the enemy the arrow burst on until it bounces), Starlit Chalice (passive % regen under 50% once learned PICK; active heal + full non-ult dispel), Starfire Breath (channel, he walks at -40%, turns toward the nearest seen enemy Hero PICK, cone dps, the burn lingers at the same rate PICK, recast ends it), Celestial Blessing (empowers the next Stars/Chalice/Breath: 3 arrows in a 20-degree fan PICK with +2 stars and a 12-hit cap; 1 s damage immunity via new 'immune' status; 5 s, 10 m breath; +10% SD at T2 via new sd_pct status; half the cooldown back if it lapses). AI PICKs: Chalice on hard CC, 2+ debuffs, or under 35% with an enemy Hero within 12 m; Blessing for the Chalice when under 30% and threatened, or for Stars when a Hero in range is under 40% or two enemy Heroes stand within 6 m in range. Seed 37, 20 min: Stars 27 casts, Chalice 9, Blessing 5, Breath only 4 (its Zone job waits for an enemy within 6 m).
- Dorla built (tests/test_dorla.py, 6 tests): Rot Bloom (SD poison via dots, now with SD scaling; healing cut; refreshes), Sporecoat (ally or self: barrier + flat regen that outlasts the barrier), Puffball (2 charges, recharge = its cooldown; new 'gap' rule: 1 s between placements; arms after 1 s, bursts when an enemy is within 1.5 m: poison, 30% slow, 4 s reveal via new 'revealed' status in vision), Infestation (passive Infested on every Hero her moves hit, herself included, timer from the ult's tier, 22 s base before learned PICK; active: Infested enemies within 25 m take damage then lose 10 resist for 4 s (after the damage, ult-tagged), Infested allies healed + 10% damage reduction; non-bursting Heroes within 3 m of a burst on the same side take 50%, largest once; Infested consumed). NOT modelled: Puffball's 3 health - armed puffballs are invisible and the sim has no detection, so nothing can target one. AI PICKs: Sporecoat on the ally (or herself) an enemy Hero is hitting within 12 m, or under 50% with an enemy within 8 m, lowest health first; Infestation with 2+ Infested enemies in reach, a kill, or 1 Infested enemy + 2 hurt Infested allies. Seed 37, 20 min: Sporecoat 17, Rot Bloom 4, Puffball 3, Infestation 0 - Rot Bloom's 10 m range is under her 11.5 m attack range and the lane poke rule only pokes from outside the enemy's poke reach, so few enemies get Infested.
- Wickward built (tests/test_wickward.py, 5 tests): Pepperbox (a turret unit, trap kind with a turret flag, 120 health, can be attacked; shoots enemy Heroes first at 2/s, else the nearest minion or monster at 1/s; shots land at once as AD from her AD, PICK), Proof Charge (always held to full charge by the AI, 1 s walking at -40%, then a first-hit round at 40 m/s PICK; partial releases not modelled), Kickback (cone blast + 4 m knockback, recoil 8 m backward over 0.3 s, +15% AD at T2; used as an escape aimed at the chaser), Eldritch Cannon (1 s set-up, a 5 m line across the whole map at 45 m/s hitting every enemy, dodge rolled per Hero). AI PICKs: Cannon only on a seen enemy Hero anywhere it would kill, leading its path; Pepperbox between her and an enemy Hero within 6 m. Fix: Dorla's Infestation had cast_move 1 (= a 100% slow while casting); now 0, so she walks freely per the Roster. Seed 37, 20 min: Proof Charge 24, Pepperbox 7 (2092 to Heroes), Kickback 7, Cannon 5.
- Miyabi built (tests/test_miyabi.py, 7 tests): Echo Strike (a second strike after each basic attack for 60% of his AD, itself a basic attack with on-hit effects, PICK reading), Stillness (self-root, no attacks or casts, damage reduction, % heal; full channel refunds half the cooldown; recast cancels and forfeits it), Flash Draw (charge at -60%, AI holds just long enough to reach its target + 1 m PICK; pierce dash hits everyone in a 1.5 m line (+1 m body) with damage and slow; a stun or silence while charging cancels it and resets the cooldown; as an escape a tap), Kitsunebi (overhealth 15% max health, move speed, stacking burn up to 5 on basic hits, ult-tagged). Draft: (Miyabi, Tank) build and skill order from the Roster. Wound Fester swap vs healers not modelled. AI PICKs: Stillness under 60% with no seen enemy Hero within 15 m, stand up if one comes within 8 m; Echo Strike also on a camp monster above half health (Roster's jungle note). Dan (Dec 13): 'Qadir should be using Breath for Waveclear more often' - Breath now clears waves in lane: 3+ enemy minions within 14 m and no enemy Hero within 15 m, he walks into the cone's reach while breathing and turns toward the nearest minion. Seed 37, 20 min: Breath 4 -> 18 casts (270 -> 3354 to minions); Miyabi Echo 7 -> 33 with the camp rule.
- Ghasha built (tests/test_ghasha.py, 6 tests), without Emberwall's barrier (phase 3): Heat meter 0-100 (+per-hit from her moves' tables; +1 per 15 damage taken from enemy Heroes; fades 10/s after 5 s without dealing or taking damage), Kindle (arrow 35 m/s PICK, bursts on the first enemy or at range end, everyone in the burst takes full AD damage), Emberwall (rise damage to enemies on the 6 m line and the 30-Heat spend only - no barrier yet, so the spend currently buys nothing), Flicker (5 m dash, blast on arrival, +20% move; 40 Heat spent for a 70 heal), Flamewake (no button: lethal damage while it is ready -> 200 health, 0.5 s immune, 5 m SD burst, 25% more damage taken for 2 s (gone at T3); cooldown from when it fires; hooked into floor_hp so every death path checks it). AI PICK: Kindle on camp monsters while clearing (Roster calls it her main damage and Heat builder). Seed 37, 20 min: Kindle 1 cast before the camp rule, 55 after (23,269 to monsters, 121 to Heroes); Flicker 1, Emberwall 0.
- Dan (Dec 13): the 'ultimates wait for 2+ enemies or a kill' rule was meant as what to look for, not a hard gate: 'try to use your ultimate in as efficient a way as you can'. Built jobs.ult_worth (tests/test_ult_worth.py, 3 tests), replacing the gate in the light rules, the Area job and the full rules (PICK rules): 2+ enemy Heroes or a kill; in a called fight the team's focus or an enemy Marksman/Caster, or a self-buff ultimate when committing with an enemy Hero within reach + 3 m; don't waste it when under 40% in a fight or when the retreat is called; never on minions or monsters alone. Dorla's Infestation also fires with 1 Infested enemy in a called fight or when she is under 40%. tools/o2_fights_out.py now lists ultimate casts. Before/after 16-game random batches running.
- Ultimate rules batch (Dec 13, seeds 37-52, random lineups, same seeds both): before (2+/kill gate) median end 32.75 min, kills 50.8, fights 32.9, ultimates cast 67.2 a game, wins B 10 / A 6; after (ult_worth) median 34.0, kills 50.4, fights 32.3, ultimates 86.1 a game (+28%), wins B 12 / A 4. Per Hero-game: Dorla 1.8 -> 5.8, Miyabi 5.0 -> 8.0, Allegro 5.2 -> 8.6, Rev 3.6 -> 6.6, Vaelos 8.1 -> 13.4; least used still Puck 1.7, Syrelle 2.0, Torvar 2.0 (their own upkeep or held rules). Ghasha's Flamewake revived her 0-3 times a game (5 games; o2_fights_out now lists 'flamewakes'). Correction: Kitsunebi's 'almost never' came from 20-min check games; full games had 5.0 a game before. Side bias: B won 22 of 32 across both batches.
- Dan (Dec 13): fix 2 for the side lean - both teams decide from the same snapshot (brain.tick, O2_SAME_SNAPSHOT on by default). Found: the Dec 12 alternation flips by tick parity; Hero decisions (every 5 ticks) alternated, but team plans (every 20 ticks from tick 0: objective calls, Manticore, grouping, defend/push) always ran A first, so B planned seeing A's choices. Now the team that decides second sees the first team's Heroes (unit attributes and brain state) as they were before the tick; their own decisions are restored after. tests/test_same_snapshot.py (2): no leak now; the old order leaked on every plan, always to B. Cost: about 10% slower (10-min game 36.1 -> 39.6 s). tools/phase6a.py: O2_SWAP_LINEUPS gives each side the other's rolled lineup (for a clean side test). Running: full suite + 32-game side test (seeds 37-52, each lineup on both sides).
- Side test after fix 2 (Dec 13, 32 games: seeds 37-52 random lineups, each played normally and with the two rolled lineups swapped between sides, O2_SWAP_LINEUPS): wins by side A 17 / B 15; by rolled lineup 15 / 17; Manticore takes A 42 / B 39; median end 33.85, kills 52.0. Same 16 normal games vs the identical lineups just before the fix (ultimate 'after' batch): A 4 / B 12 -> A 8 / B 8. The same lineup won on both sides in only 9 of 16 pairs, so single games swing a lot on their own. Full suite 392 passed, 1 failed: test_phase2::test_speed (wall clock, World only - no team AI - failed while sharing 2 cores with the batch; passed alone in 18.2 s of its 20 s limit).
- Phase 3 started (Dan: 'go ahead'). Emberwall's barrier built (tests/test_ghasha.py +2): a 1 m thick line that blocks walking for everyone (PICK; dashes, knockbacks, pulls and projectiles pass); a step that crosses it is undone after movement; paths (World._path) route past the nearer end 1.5 m beyond it, and a Hero stopped by it gets a path around; anyone on the line when it rises may walk out; 4 s (6 s at T3), +2 s when 30 Heat is spent. AI PICK: the wall 2 m behind the target, cutting off its retreat. Remaining phase 3 Heroes: Uma, Elowen, Zhari, Seira, Nia. Dan asked which 3 ultimates to loosen: only Puck's Respite has its own stricter rule; Syrelle's Hexfall and Torvar's Warpath already go through ult_worth, so their low counts (2.0 a game) have another, untraced cause.
- Dan (Dec 14): 'yes for all those'. Puck's Respite loosened (PICK, tests/test_puck.py +1): also in a called fight with one held ally or 2+ enemy Heroes in range, and when Puck is under 40% with an enemy Hero in range. Trace (seed 66, 40 min, /tmp/ulttrace.py): Respite 8 casts with the new rule. Hexfall: ready 18+ min but in a called fight only 8 s (and 112 s with an enemy Hero within 12 m and no call) - Syrelle is rarely in called fights, so the count is about fight joining, not the ultimate rule; 6 harmless 'nothing to recast' order fails from the early-release check. Warpath: in called fights ult_worth said no 43 times, yes 2 - the self-buff check wants an enemy Hero within his reach + 3 m (6 m for melee Torvar), so it rarely passes while he closes in; 6 casts. Also seen: Puck logged 23 'stunned or moving' order fails (harmless retries).
- Dan (Dec 14), three small things: (1) the den objective is now Basilisks everywhere (was Copperheads): names, events (basilisk_spawn/_down/_gone), map key basilisk_dens, the BASILISK constant, tests, tools and this log - 0 mentions of the old name left outside out/; (2) requirements.txt (numpy>=2.0, matplotlib>=3.8, pytest>=8.0): a fresh venv installs with 'pip install -r requirements.txt' and runs the tests; (3) tools/o2_batch.py, a batch runner: one process per game, --seeds 37-52, --jobs (default all cores), --tool (default o2_fights_out.py; o2_measure.py with --minutes), --env KEY=VALUE switches, --swap for side-swapped replays, start/end lines and a progress line each minute, results in out/batch/<tag>/ with summary.json (wins by side and rolled lineup, median end, kills, fights, ultimates); --summary TAG reprints. tests/test_batch.py (2). Tests: quick set 314 passed, test_phase6b 6 passed.
- Dan (Dec 14): keep the jungler's late-game grouping, switch roaming off. Jungler test batches (seeds 37-48, 12 each, same seeds): jungler souls/min no change 714 / roam only 594 / group only 643 / both 450; jungler K+A per 10 min 1.86 / 2.30 / 2.77 / 2.37; jungler deaths 2.6 / 4.1 / 3.3 / 4.2; laner souls/min 668 / 655 / 672 / 638. Standard now: O2_JUNGLER_GROUPS on, O2_JUNGLER_ROAMS off. Ganking (teamplan._gank_target) is unchanged. tools/o2_fights_out.py now lists 'ganks' (each gank start: time, jungler, target, result within 15 s: takedown / died, no credit / nothing; jungler died). Gank read (seeds 37-42 on the new standard, games identical to the group-only batch): 16.7 gank starts a game (8.3 per jungler, 10-23), all before 25:00 (the jungler then groups); 12% takedowns, 4% target died without the jungler's credit, 84% nothing; the jungler died within 15 s in 9%. Syrelle 0 takedowns from 30 starts. A gank start is counted each time the jungler picks a new gank target, so one gank attempt can count more than once.

## Dec 14 - Dan's PC (update from the design conversation)
- The engine runs on Dan's Windows PC (Python 3.15, numpy 2.5.5, matplotlib 3.11.2, pytest 9.2, .venv in C:\Users\cosmo\Documents\Project_O2; updates by git pull). Tests: 163 passed in ~110 s before he stopped the run by hand (a long full-game test was still playing, not hung); no Windows-specific failures. CPU: Intel hybrid, 20 cores / 28 threads (8 P + 12 E).
- Benchmarks (tools/o2_measure.py, 35-min cap, seeds 1-16): one game alone 97 s; o2_batch --jobs 8: 16 games in 4.7 min (~205 games/h); --jobs 16: 4.0 min (~240 games/h); little gain past 8-10 jobs. Identical results per seed in both runs (deterministic).
- Done: o2_batch default --jobs 12 (capped at the machine's core count, so 2 in this workspace); usage examples say `python` (Windows) with a note for `python3`.
- Requested next (after or alongside the coach/player AI): replay recording behind a switch, one file per game in out/replays/<tag>/<seed>.json (compressed fine): header (seed, map, teams, 12 Heroes with team/position, result); frames every 0.25-0.5 s (Heroes x, y, health, max health, alive, level/souls; troopers positions + team; structures' health; camps alive/dead); timestamped events (kills with killer/victim/assists, casts with Hero/ability/target or point, objectives, structures destroyed, recalls, item buys). Export one sample early for the browser viewer built in the design conversation.
- Pro play structure (Dragnarok: Pro Play doc): 32 teams, 8 per region (Korea, China, Europe, Americas), regions may grow to 10-12, teams can form or disband; one event a month (8 regional tournaments, Spring Masters Seoul Apr, Summer Masters Berlin Jul, Worlds Los Angeles Nov, December offseason review); roster moves during the year, rolled by the engine (rules to design); signings stay in-region; Brightline Rebellion (Sao Paulo) and Wildfire (Buenos Aires) lean Latin American; a year is ~1,350 games, ~6 h on Dan's PC.
- Dan (Dec 14): objective renames - Behemoth -> Manticore, Anomaly -> Tarrasque, Data Cache -> Tithe (names, events, constants and switches incl. O2_NO_MANTICORE and O2_TITHE_ALL, map files, tests, tools, this log); 0 old names left outside out/. Tests: 212 passed, 1 failed - test_phase6b::test_jungler_takes_its_jungle (Dan's rule: the jungler takes 70% of its own jungle's value; got 64%, 14,381 of 22,319). Not the rename: it passes with O2_JUNGLER_GROUPS=0 (6/6). The failure came in with the jungler-grouping commit 4d4cfbd, which was committed without running test_phase6b - my miss.
- Dan (Dec 14): option 1 - the jungler's 70% (and the team's 80%) of its own jungle is judged up to 25:00, when it joins the late-game group (tools/phase6b.jungle_share(until), used by test_phase6b when grouping is on). A 40 m 'grouped jungler takes nearby camps' rule was tried first and dropped: in the failing test game it changed nothing (about 30 jungler-seconds on camps after 25:00; most of the time dead or sieging >80 m from any live camp). Full suite: 398 passed (23 min).
- Recall trace (Dec 14; tools/o2_recall_trace.py SEED MINUTES OUT.json, report tools/o2_recall_report.py FOLDER; measures only). 8 games, seeds 37-44, 260 min: 1,280 recalls started (13.3 per Hero a game; 1,018 finished, 262 cancelled); reasons: low health 66%, shop 30%, tempo 3%, objective reset 1%. Low-health recalls: median health 19-21% (laners), 33% (junglers); 65% within 10 s of a fight call; 48% with no enemy Hero seen within 30 m; 445 of 848 in the first 10 minutes. A recall costs a median 46 s until the Hero deals damage again. Under 40% outside base (1,428 times): with an enemy Hero seen within 25 m, those under 30% died ~40% of the time, median 2 s after dropping; with no enemy within 25 m, 20-30% died 6% (0 of 45 under 20%, all went home); healing back up almost never (1-4%). Burst in the first 2 s of a fight call: median 0%, 90th percentile 20% of max health (jungle 34%); 10% of fight starts cost a Hero 20%+ in 2 s.
- Health-line test (Dec 14, Dan: 20%): after the laning phase, go home at 20% when no enemy Hero is seen within 30 m (else 30% laners / 35% junglers as before; laning phase already 20% since Dec 11). Recall trace, same 8 seeds: recalls per Hero 13.3 -> 13.6, jungler recall health 33% -> 18%, laners unchanged (most laner recalls are in the laning phase). 12 games (seeds 37-48) vs the same seeds before: jungler souls/min 643 -> 634, laner 672 -> 673, jungler deaths 3.3 -> 4.1, laner deaths 4.3 -> 5.1, kills 49.6 -> 58.3, median end 32.7 -> 38.0, wins A 5/B 7 -> A 9/B 3. No farm gain, about one more death per Hero: undone (Dan: "Let's undo"). Revisit the line once kit healing and jungle lifesteal let low Heroes recover while out (today 1-4% do).
- Gank trace (Dec 14; tools/o2_gank_trace.py SEED MINUTES OUT.json, report tools/o2_gank_report.py FOLDER; measures only). 12 games, seeds 37-48 to 26 min: 209 gank starts. Outcomes within 15 s: never hit the target 37%, forced recall 22%, target chunked 25%+ 17%, kill 12%, hit with no result 6%, jungler died 5%. The jungler never got within 6 m in 71%, and dropped the gank in every case, median 1.0 s after starting. Cause (probe, seeds 37-38): _gank_target is re-checked every decision, and as soon as its entry conditions stop holding (mostly the helper laner no longer within 15 m of the target) it returns nothing and the jungler walks back to its camps - there is no commitment to a gank. What predicts success: 2+ laners near the target 76% worked vs 1 laner 46%; a laner actually hitting the target 68% vs 25%; target under 30% health 73%, 30-50% 55%, 50%+ (on our half) 47%; start distance barely matters (55% under 20 m, 52% at 35-50 m). ("worked" = kill, forced recall or 25%+ chunk; much of it can be the laners' doing, since the jungler mostly isn't there.)
- Dan (Dec 14): gank commitment + laner follow-up are standard. teamplan: once a gank starts the jungler keeps at it up to GANK_COMMIT 8 s, ending if the target dies, is unseen 2 s, gets beyond 60 m, or is back under its structure (gank_end event with the reason); a fight call still comes first. A laner within GANK_FOLLOW 25 m of its jungler's gank target (not low, target not under its structure) attacks it and uses its abilities (brain step 1a0). PICK numbers. tests/test_gank_commit.py (3). Gank trace, same 12 seeds: starts 209 -> 110 (one start per real attempt now), kills 12% -> 24% of ganks (26 both), never hit 37% -> 19%, worked (kill / recall / 25%+ chunk) 51% -> 65%, jungler died 5% -> 9%. 12 games vs before: jungler K+A per 10 min 2.77 -> 3.25, jungler souls/min 643 -> 604, laner souls/min 672 -> 650, jungler deaths 3.3 -> 4.1, laner deaths 4.3 -> 4.8, kills 49.6 -> 56.1, median end 32.7 -> 33.5.
- Gank success definition (Dan, Dec 14), used by tools/o2_fights_out.py 'ganks' and the o2_batch summary: each gank from start to end plus a short window; great = target died (12 s assist window); success = 25%+ max-health chunk, forced recall, off its wave (>25 m from where it was 20 s after the gank; approximate), or an escape burned; failed = none; the jungler's death is noted. Assists stay damage-only within 12 s (Dan: 12 s is okay). Full suite: 402 passed (22.5 min).
- Dan (Dec 14): gank target choice A+B+C standard (teamplan._gank_target): (A) go when our laner hit the target in the last 3 s (GANK_FIGHTING), (B) a healthy target on our half only counts when it is slowed/held or our laner is fighting it, (C) up to 70 m (GANK_RANGE_LOW) for a target under 30% (50 m otherwise); under 50% health, a laner within 15 m and not under its tower as before. tests/test_gank_commit.py +1. Gank trace, same 12 seeds vs commit+follow: 110 -> 103 ganks, worked 65% -> 78%, kills 26 -> 24, forced recalls 29 -> 46, jungler died in a gank 10 -> 1. 12 games: jungler souls/min 604 -> 638 (643 before any gank work), jungler deaths 4.1 -> 3.8, jungler K+A per 10 min 3.25 -> 3.09 (2.77 originally), laner souls/min 650 -> 665, laner deaths 4.8 -> 4.9, kills 56.1 -> 55.9, median end 33.5 -> 36.0. Batch gank scoring: 8.6 ganks a game, great 32%, success 64%, failed 4%, jungler died 3%. Full suite: 403 passed (20.9 min).

- Dan (Dec 14): starter items, Regen Flask, Safeguard and Prowler (Items doc: "Starter items" and Tier 1 24-25). Every Hero starts with 600 souls and buys one 500-soul starter + the flask (100) at 0:00 (brain.shop, STARTERS_ON; O2_STARTERS=0 skips the buys). Starters (tier 0): Blade (+7 AD, 4% AD lifesteal, +40 hp), Ring (+12 SP, 4% SD lifesteal, +40 hp), Shield (+180 hp, 4% both resists, no regen), Hunter's Knife and Beggar's Purse (moved from Tier 1; start at 20% of their numbers and grow evenly to full at 20:00, items.grow_frac; grown max health is added to current health). Choice (brain.starter_of): Jungle -> Knife, Support -> Purse, Tank or a Mid/Late or Late laner -> Shield, other ADC -> Blade, other SDC -> Ring (hybrids by position). Junglers and supports keep theirs; laners sell the flask, then the starter, when full and wanting an item. Flask: 75 health over 5 s, keeps healing through damage, 2 charges refilled in base; AI drinks under 65% (DRINK_AT, PICK), not in base or recalling. Safeguard (T1, support): nearest ally within 12 m drops under 30% -> barrier 120 + 5% of holder's max health for 3 s, 30 s cd; +250 hp, 5% CDR. Prowler (T1, jungle): first basic attack on a Hero after 5 s quiet slows 25% for 1.5 s; +12 AD, +15 SP, +150 hp. Builds: Knife's slot -> Prowler, Purse's slot -> Safeguard (BUILD_SWAP); Safeguard also replaces the first Tier 1 item of Hester, Kairon and Maelyn (Support) (PICK). tests/test_starters.py (12); test_phase5 / test_items16 / test_phase6a adjusted.
- Batch (seeds 37-48, before Safeguard went into Hester/Kairon/Maelyn) vs gankabc: median end 36.0 -> 33.5, kills 55.9 -> 58.5, jungler souls/min 638 -> 648, jungler K+A/10 3.09 -> 3.14, jungler deaths 3.8 -> 3.5, laner souls/min 666 -> 652 (ADC 1,098 -> 1,217, SDC 749 -> 672, Tank 629 -> 563, Support 386 -> 372 counted; Purse income is not counted as earned), SDC deaths 5.3 -> 6.2, Tank 3.9 -> 4.5, flask 221 drinks a game, Safeguard bought 10 times (Allegro only), Prowler 24. Full suite not yet run: on branch starters-wip for Dan's PC (Dan, Dec 14: ask before running suites or batches; he runs them on his PC).

- Dan (Dec 14): OVERDRIVE removal. The six OVERDRIVE test Heroes are now test dummies with Dan's names: Okafor -> Firefighter, Krixx -> Captain, Cyrus -> Sunshine, Manzo -> Warden, Nyra -> Peace, Zofia -> Diplomat. Same kits, stats and ability names (Detain, Anchor Bolt, Broadside Blast and the rest stay), kept as a library of mechanics; data/test_heroes.json -> data/test_dummies.json; o2/draft.built_heroes excludes them, so they are never picked in a draft or real game. Renamed across o2/, tests/ and tools/ (55 files, test function names too). The laning game's default lineup (tools/phase6a.run_laning, roster=None) is now the Dragnarok six (O2_LANES + O2_JUNGLER Lilith); roster="dummies" plays the dummies. test_phase6b's jungle-share test reads O2_JUNGLER. Name changes shift seeded rolls keyed by Hero name, and the laning tests (test_phase6a, 6b, 6c2) now play the Dragnarok six, so their thresholds may need Dan's check: full suite to run on Dan's PC before merging.

- Dan (Dec 14): replay recording. tools/o2_replay.py (built on the design side and tested there with the browser viewer on seed 7: 38:46, 4,653 frames, 2,261 events, 8 MB) added as the official recorder; read-only (an on_tick hook sampling every 0.5 s), format "dragnarok-replay" version 1. Next for it: --replay on o2_batch.py, items in frames, smaller files (troopers every 1 s), ability shapes in cast events, player handles and team names once players exist. Design mismatches it showed: 11 camps per side in the engine (4 small, 4 medium, 3 large) vs the design's 9 (3/3/3 with animal identities and large-camp buffs); random lineups allow mirror picks.
- Dec 14: replay recorder as a reusable Recorder (tools/o2_replay.py); frames also carry "it" (every Hero's items) every 5 s and in the last frame (additive, still version 1). o2_fights_out.py records a replay when O2_REPLAY names a file; o2_batch.py --replay records every game to out/replays/<tag>/replay_<seed>[s].json. Troopers every 1 s waits for the viewer to keep the last trooper list.
- Dan (Dec 14): no mirror picks. o2/draft.roll_game(seed): Team A rolls as before; Team B rolls as before but re-picks any Hero Team A already has (so a roll with no mirror is unchanged). 1,712 of 2,000 seeds had at least one mirror before (86%); 9 of the baseline seeds 37-48 change (37, 40, 42-48), so batches from here on don't compare one-to-one with earlier ones. Seed 7 changes too. tests/test_draft.py: no overlap over 200 seeds. Checked before merging with the affected tests only (draft, same_snapshot, batch: all passed on Dan's PC), not the full suite (Dan's call).

- Dan (Dec 14): player system, step 1 (design handoff "player, coach and season systems"). o2/players.py: a player record {id, handle, ratings {mechanics, laning, teamfighting, game_sense, consistency}, comfort {hero: 50-100}, affinity {hero: -10..+10}}. Per game: every rating -0.15 per comfort point below 100 (default comfort 70 off-pool), +0.2 per affinity point (PICK), then one seeded form shift for the game, uniform within +/-1.6 at Consistency 95 to +/-6.8 at 55 (PICK, Dan agreed). Engine skills: Mechanics -> aim and dodge, Laning -> last_hit, Teamfighting -> fighting and positioning; Game sense drives nothing yet (NOT_LIVE, flagged). World.add_hero(player=...), run_laning(players={"A": [...], "B": [...]}) in slot order, o2_fights_out.py reads O2_PLAYERS (a JSON file). Without players nothing changes. Per-game stats on each Hero (u.stats) and in o2_fights_out's hero rows: player id and handle, position, lane, form, damage share, kill participation, healing given to allies and to self (what actually landed), shields granted to allies, crowd control on enemy Heroes (hard CC seconds; slow seconds), souls earned at 10:00 and 14:00 and the difference against the lane opponent (same position, nearest physical lane; junglers face junglers). tests/test_players.py (9). Checked on Dan's PC: full suite 425 passed, 1 xfailed (focus gap), test_speed 20.9 s in the full run (10.2 s alone, as before); after the snapshot fix test_players 9 passed.
- Dan (Dec 14): player handles and team names in replays. A players file may give a side as {"team": name, "players": [...]} (run_laning puts the names in w.team_names); replays add "teams": {"A", "B"} to the header and the player handle as a 7th field of each heroes row (null without players); o2_fights_out.py output adds "teams". o2_replay.py reads O2_PLAYERS too. data/sample_players.json: test-only handles (TestA1.., TestB1..) for Zenith Gaming vs VX5, to try it. Viewer updated the same day to show them (artifact version 1797297378-8c2a). Checked on Dan's PC: test_phase6a + test_players 23 passed.

- Dan (Dec 14): phase 3 Heroes started, Uma first (Ability Build Plan order). Dan's calls: Thick Hide counts basic attacks and ability hits, not damage-over-time ticks (built as: an ability adds at most one stack per 0.5 s from the same enemy, HIDE_TICK); Stampede turns at most 47.3 degrees a second and reaches full damage and knock-up at 42.7 m run. Uma built (tests/test_uma.py, 8 tests; stats 755 (+91), 62 AD, 0.625 AS, 2.6 m, 14.3% / 12.1% resists; Tank; skill order Hoofquake, Bull Rush, Thick Hide; Roster build): Thick Hide (passive: +1% / +2% at T1 AD and SD Resist per stack, 5 / 6 at T2 stacks, 4 s / 6 s at T3 after the last counted hit, one resist source), Hoofquake (0.4 s wind-up, then a 100 (150) + 10% (20%) AD shield for 3 s and a 6 m (8 m) slam: 60 (100 at T3) + 40% AD, 2 s grounding on Heroes), Bull Rush (8 m (12 m) charge in 0.5 s; the first enemy Hero in her path (every one at T3), within 1 m of it PICK and decided at the start, is carried and lands 2 m past her; no damage unless the drag hits a wall: 120 (155) + 40% AD and a 1 s (1.5 s) stun), Stampede (unstoppable run up to 7 s (9 s), +30% rising to +80% speed, steers toward its target; ends and slams on an enemy Hero within 2 m in front PICK, a wall, her recast, or time out (PICK: the slam goes off then too); slam area radius 4 m (6 m) centred half that ahead PICK; 100 -> 250 damage (150 -> 350 at T1), 50% -> 90% AD and 0.75 -> 1.5 s knock-up, scaled by run / 42.7 m). AI PICKs: Hoofquake with enemies in its radius, Bull Rush at a Hero within its distance, Stampede at a Hero within 30 m (the ult rules decide when). tools/o2_hero_check.py: a 20-minute check game with a Hero forced into Team A.
- Dan (Dec 14): affinity size approved: +/-10 affinity = +/-2 points on every rating (o2/players.AFFINITY_SKILL 0.2, no longer a PICK).
- Dan (Dec 14): test_speed measures the game's CPU time (time.process_time) instead of wall-clock time; same 20 s limit. In full runs it had been landing at 20.6-20.9 s wall clock from other tests' load (about 10 s alone).
- Uma: full suite on Dan's PC (uma branch): 434 passed, 1 xfailed. Merged to main; her 20-minute check game (tools/o2_hero_check.py Uma Tank) is still to run.

- Dan (Dec 15): Elowen built (tests/test_elowen.py, 7 tests; stats 630 (+75), 52 AD, 0.675 AS, 10.5 m ranged, 12.1% / 11.5% resists; Support or SDC with the Roster's two skill orders (Choir first / Stone first) and builds (Shepherd's Crook / Archmage's Orb, draft.py)). Dan's Magical Friends calls: nymph spirits are close troopers at 2x health and damage (1,000 / 50), Big Nymph Spirits 4x; a nymph spirit gives half a close trooper's souls and XP (soul_mult 0.5), a Big one a full trooper's; they walk straight to the nearest lane (nearest lane-path point to the summon spot) and push like a wave. Moves: Skipping Stone (12 m, 1 m line through every enemy, 50 (80 at T1) + 50% SD, +30% to minions, Heroes roll dodge over the 0.25 s cast; T3 disarms the first enemy Hero 1 s), Traveling Tune (4 s (6 s at T1), +20% in combat / +40% out of combat (+30% / +60% at T3); out of combat = no Hero damage dealt or taken for 3 s, switches during the song PICK), Backing Choir (charges 2/3/4/5, recharge 16 s (14 at T2), range 18 (24) m; a friendly minion: +30% damage dealt and +20% AD/SD resist; another allied Hero: +10% AD/SD resist and +10% move speed; 8 s (10 s at T3)), Magical Friends (1 s cast, point within 12 m; 5 (7 at T1) nymph spirits, +2 Big at T3; cooldown 125 (100 at T2) s). AI PICKs: Stone on the lane poke list; Choir on the highest-damage ally hitting a Hero, else (2+ charges, no ally fighting within 30 m) on the friendly trooper furthest up a wave in combat; Tune as an escape and when walking out of combat to a spot over 40 m away; Magical Friends with 4+ enemy minions within 16 m and no seen enemy Hero within 12 m, or an allied structure within 20 m with enemy minions at it, summoned where she stands.
- Elowen check games (Dan's PC, 20 min): Support seed 37 1/3/0, level 7, all moves used (Choir 70, Tune 30, Stone 17, Magical Friends 2). SDC seed 37 0/7/0, 5,919 souls (vs Bluffstone) - an outlier: SDC seeds 41-44 averaged 1.5/2.5/2.2, 11,855 souls, level 10.2 vs lane opponents 12,690, level 10.8 (-7%; -27% vs Qadir, -11% vs Rhomir, -2% and +14% vs Vaelos). No change; SDC is her second position. (The first check games put two Elowens on Team A when the seed already rolled her: tool fixed.)
- Dan (Dec 15): Elowen's SDC looked fine for now; she may need a tiny numbers tweak later if her SDC play is really bad in batches (Dan's call on the numbers).
- Dan (Dec 15): Zhari built (branch zhari, off elowen; tests/test_zhari.py, 10 tests; stats 683 (+77), 66 AD (+1.5), 0.656 AS (+3.4%), 11.5 m ranged, 10.0% / 12.4% resists; ADC; skill order Ricochet, Hogtie, Boarding Swing; Roster build). Dan's calls: Boarding Swing swings the way she casts (clockwise or counter-clockwise, whichever carries her toward the recast point: Akshan's Heroic Swing rule) at 14.7 m/s; the hook catches the first wall OR standing structure (any team) within 12 m (option B: no lane path point is within 12 m of a wall - nearest 13.5 m, typically 22 m - and only ~28% of open ground is; 29% of lane metres are within 12 m of a structure); each Ricochet bounce does 25% less than the hit before it (20% at T3). Moves: Boarding Swing (hook, then 2 s to start the swing; swing up to 1.5 s around the pivot, a shot every 0.25 s at the nearest seen enemy Hero within 11.5 m with a clear line, 15 (25 at T1) + 10% AD; stops on a wall, an enemy Hero within 1 m, the structure falling, or time (lands there, no last shot); dismount from 0.5 s in: up to 6 m jump in 0.2 s and one last shot; T3 landing shield 60 + 20% AD for 3 s; a stun, root or knock-up while swinging knocks her down (no shield); a stun, root, grounding or displacement during the 2 s ends it; cooldown 18 (14 at T2) s, starting when the move ends), Hogtie (bola past minions to the first enemy Hero, 12 (15 at T1) m, 0.25 s cast, 30 (50) + 50% (65% at T3) AD, root 1.5 (2 at T2) s, cd 15 (12 at T3)), Ricochet (first enemy in its path, 10 m, 0.25 s cast; 3 (5 at T2) bounces 0.15 s apart to the nearest enemy within 5 m other than the one just hit, back to the same one when alone; 45 (60 at T1) + 60% AD; T3 can bounce off Zhari for no damage; cd 9 (7 at T1)), Cannonade (lane start within 14 m, any angle, 20 m long, 6 (8 at T2) m wide; after 1 s the balls land from the start outward over 1 s; 190 (285 at T2) + 75% (90% at T3) AD, silence 1.5 (2.5 at T3) s on Heroes, once each; cd 115 (90 at T1)). PICKs: hook lands at once, a miss costs half the cooldown; she steps out to 3 m from a pivot that is closer; a structure catches when the hook line passes within its 3 m radius and she swings around its centre; Hogtie 25 m/s, Ricochet 40 m/s; a bounce picks its target when it lands; a bounce off Zhari counts as a bounce and a step of falloff; Cannonade has no cast time (the wind-up is a delay), lands in 10 bands of 2 m, Heroes may step out of their band. Note: around a long wall the swing usually hits the wall after ~90-105 degrees (the circle crosses the wall line), so wall swings are short; structure swings can go the full 1.5 s. AI PICKs: Ricochet on the poke list; Hogtie as lock-down; Cannonade's lane points at the Hero and starts 3 m short of it (up to 14 m out); Boarding Swing when a seen enemy Hero is within 16 m and she is above 40% health: of 32 hook directions, the swing (either way round) that keeps the Hero in shot range for the most shots (at least 3), not ending inside an enemy tower's reach; she starts it at once and dismounts once the swing carries her away from the Hero, jumping toward it but stopping 8 m from it.
- Elowen: full suite on Dan's PC (elowen branch): 441 passed, 1 xfailed (13:37). Merged to main and 6d1-wip (8e82eb8).
- Dan (Dec 15): Cannonade's wind-up 1 s -> 0.5 s (the impacts still sweep outward over 1 s, so the far end lands at 1.4 s). Roster export not yet updated here; the next export should say 0.5 s. A centred Hero's dodge chance at the near end drops from about 50% to about 37% (it walks ~3.5 m in 0.5 s and needs 3.5 m).
- Dan (Dec 15): Zhari's AI swings when the planned arc gives 2+ shots (was 3; jobs.SWING_MIN_SHOTS). Design unchanged. Check game seed 37 before (3 shots, 0.5 s Cannonade): 7 swings, all on walls (4 ended on the wall, 2 on time, none dismounted early), 524 Hero damage; of 237 swing checks with an enemy Hero within 16 m: no hook point 195 (82%), too few shots 35, planned 7, enemy-tower rule 0. Cannonade 777 Hero damage over 4 casts. K/D/A 2/0/2, 12,281 souls, level 11.
- Zhari: full suite on Dan's PC (zhari branch, with the swing counter, 0.5 s Cannonade and 2-shot AI): 451 passed, 1 xfailed (13:24). 4-seed check (41-44, 20 min, ADC): avg 2.5/1.2/2.5, 13,663 souls, level 11.5 vs lane opponents 14,818, level 11.5 (-8%; seed 41 vs Mara 23,496 is the outlier: -40%; -5%, -11% and +89% vs Ivar); Boarding Swing 4-11 casts a game, Hogtie 14-21, Ricochet 12-27, Cannonade 4-8. No number change. Merged to main and 6d1-wip.
- Dan (Dec 15): Seira built (branch seira; tests/test_seira.py, 8 tests; stats 625 (+87), 56 AD (+3.0), 0.665 AS (+3%), 11.5 m ranged, 9.7% / 12.4% resists; SDC (Mind's Eye, Pact's Power, Phase Shot; Crystal Essence ... Last Stand) or ADC (Pact's Power, Phase Shot, Mind's Eye; Hip Dagger ... Trollhunter's Edge, draft.py); builds may change with Dan's item-build update). Dan's calls: the AI uses Dimension Door to join fights and as an escape only from T2 (option C); she stands still during the 3 s wait (option A: no walking, attacking or casting). Moves: Mind's Eye (point within 25 m (35 at T3), 0.5 s cast, bursts 1 s later: 8 m, 45 (65 at T2) + 70% (100% at T3) SD; her team sees the area 4 s (8 at T1) from the burst PICK; Heroes may step out before it, like other delayed areas; cd 18 (14 at T2)), Phase Shot (0.25 s cast, blink up to 8 m (10 at T3), stopped by walls PICK; the nearest enemy within 11.5 m with a clear line, minions included, takes 40 (90 at T3) + 45% SD at once PICK; T2 barrier 90 + 30% SD for 2 s on cast; cd 20 (16 at T1)), Pact's Power (passive: each dart adds 8% (18% at T3) SD as Spell Damage once learned; active: 5 s (7 at T1), +15% (+25% at T3) attack speed and +15 (+25 at T1) + 10% SD per dart; one Spell Damage hit per dart PICK; cd 22 (14 at T2)), Dimension Door (any point; 3 s standing still; damage (until T2), stun, root, knock-back, pull or silence interrupts: 5 s before she can cast it again, cooldown not spent; the cooldown 145 (115 at T1) s starts when she arrives PICK; a point in a wall moves to the nearest open spot PICK; T3 +20% attack and move speed 5 s on arrival). AI PICKs: Mind's Eye on the poke list; Phase Shot as an escape; Pact's Power when a Hero is in dart range; Dimension Door to the biggest allied fight call over 60 m away (no seen enemy Hero within 25 m of her, above 50% health), 6 m behind the group's middle away from its target; from T2, home when under 30% with a seen enemy Hero within 15 m.
- Seira: full suite on Dan's PC (seira branch): 459 passed, 1 xfailed (13:33). Merged to main and 6d1-wip.
- Seira check games (Dan's PC, 20 min, seeds 41-44): SDC avg 1.5/1.2/2.5, 13,272 souls, level 10.8 vs lane opponents 14,202, level 11.5 (-7%); ADC 2.8/1.0/3.5, 14,973 souls, level 12.0 vs 10,869, level 10.0 (+38%; out-farms Zhari's 13,663 though the Roster calls Seira a Late spike - watch in batches, Dan's call on numbers). Mind's Eye 21-33 casts a game, Pact's Power 11-22, Phase Shot 2-7, Dimension Door 3-7. Seed 41 SDC: 7 Doors, 5 arrived, 2 interrupted by damage (pre-T2); Mind's Eye 3,178 Hero damage. Hero check tool: Zhari's swing tally only prints when checking Zhari (it showed in Seira's game because Zhari was on her team).
- Dan (Dec 15): Nia built (branch nia; tests/test_nia.py, 7 tests; stats 648 (+81), 57 AD (+3.4), 0.625 AS (+2.3%), 11.5 m ranged, 11.8% / 12.1% resists; Assassin, Jungle (Hunter's Knife, Beastbane Harness, Shadow Cloak, Spellshredder, Archmage's Orb, Last Stand) or SDC (draft.py); skill order Scatterquill, Feathercarve, Night Flight). Dan's call: the AI uses Night Flight for ganks and as an escape (option B), not for travel. Moves: Scatterquill (0.25 s cast, 3 (5 at T2) feathers in a 20-degree fan PICK to 10 m, each 1 m wide PICK, 25 (30 at T1) + 15% (20% at T3) SD to every enemy each passes through, one dodge roll a Hero per throw PICK; they lie where they land 6 s; at most 6 (10 at T2), oldest go first PICK; cd 7 (5 at T3)), Feathercarve (leap 4 m (6 at T2) in 0.3 s straight away from her aim PICK; every feather flies to where she lands, over walls, when she lands PICK; 30 (40 at T1) + 20% SD per feather, at most 5 per enemy, slow 15% and 0.5 s per feather; T3 barrier 75 + 30% SD 2.5 s; cd 12 (8 at T2)), Night Flight (0.5 s takeoff cast, 6 s, +40% (+50% at T1) move speed, over walls, no attacks or other moves; an enemy Hero's or tower's damage knocks her down (minions and monsters don't), as do stuns and roots PICK; recast lands; she flies straight at her point, or after a target Hero and lands 8 m from it PICK; a landing over a wall moves to open ground PICK; T2 +15% attack speed 3 s after landing (not when knocked down PICK); cd 25 (18 at T3)), Waning Crescent (3 (4 at T2) strikes within 10 s, at least 1 s apart, the cast fires the first and recasts the rest; 10 m (12 at T1) line 3 m (4 at T1) wide through every enemy; 65 + 35% (45% at T2) SD, 25 of the 65 true (the scaling adds to the Spell Damage part PICK); Heroes roll dodge over 0.25 s PICK; cooldown 115 (80 at T3) starts when the last strike goes or the window closes PICK). AI PICKs: Scatterquill on the poke list and in jungle camp clears; Feathercarve when the recall would hit a seen Hero with 2+ feathers, as an escape under 35% with a Hero within 10 m, or on a camp when 3+ monsters would be hit; Night Flight at a seen gank target over 20 m away (above 50% health), or toward base under 30% with a seen Hero within 12 m; Waning Crescent's later strikes at the lowest-health seen Hero in reach as soon as each is ready. Engine note: a recast's strike is queued to the next tick (World.later), since damage dealt between ticks is dropped at the next tick's start. Roster note for Dan: Scatterquill's feathers last 6 s but its cooldown is 7 s (5 at T3), so two throws can only be on the ground together from T3, though the Roster says she can throw twice before recalling.
- Dan (Dec 15): Scatterquill's feathers last 9 s (was 6), so two throws can be on the ground together at base (7 s cooldown). The Roster export here still says 6 s; the next export should say 9.
- Nia: full suite on Dan's PC (nia branch, 9 s feathers): 466 passed, 1 xfailed (13:45). Merged to main and 6d1-wip. Phase 3 Heroes all built (Uma, Elowen, Zhari, Seira, Nia).
- Dec 15: Nia Jungle seed 44 check (7,308 souls vs Ghasha 12,449; 2 flights: 1 knocked down, 1 ran out of time; 327 ability damage to Heroes all game) showed the gank code never cast the phase-3 moves: teamplan.GANK_CASTS (what a ganking jungler and a following laner cast at the target) was never extended past the phase-1/2 kinds. Added skip_stone, hogtie, ricochet, minds_eye, scatter, crescent. Hero check tool also counts gank and gank_follow events. Branch gank-casts; full suite needed before merging (it changes laners' gank follow-ups too).
- Nia Jungle seed 44 on gank-casts: identical to before (7,308 souls, 0/1/0, same casts and damage) - her one gank of the game never reached a cast, so the gank-list fix had nothing to change here; the real gap is gank count (1 this game). Hero check tool: per-seed lines for a Jungler add its gank count and the enemy jungler's.
- gank-casts: full suite on Dan's PC 465 passed, 1 xfailed, 1 failed (test_speed 22.0 s CPU in a run that took 26:24, twice the usual - the PC was running slow); test_speed alone passed in 10.48 s. Merged to main and 6d1-wip.
- Dec 15 (Dan: B): jungle trace in the hero check tool (5th argument jt; measures only): once a second, each jungler's best gank chance through _gank_target's rules in order (no enemy Hero seen within 70 m / only under their tower / too far / healthy, not fighting our laner, not held / no laner of ours within 15 m / gankable) and what it was doing, overall and when gankable. Tried on a 2-minute game here.
- Dan (Dec 15): Nia camp hops - as a jungler, out of combat (no gank target, no fight call, not mid-camp, no enemy Hero within 25 m, no Hero damage for 3 s), she flies with Night Flight to her next camp (brain._pick_camp) when it is over 40 m away (jobs.NIA_HOP, Dan: 'for now'). camp_hop event, counted by the hero check tool. tests/test_nia.py +1.
- nia-hops: full suite on Dan's PC 467 passed, 1 xfailed (13:57). Merged to main and 6d1-wip.
- Nia hops, 4-seed jungle trace (41-44, before this fix): Night Flight 24-30 casts a game (was 0-4) but souls 8,979 (was 11,294; enemy junglers 10,025), deaths 1.5 (was 0.2). Likely cause: hops to enemy-jungle (invade) camps and to camps still respawning. Dan (Dec 15): hops only to her own camps that are up. tests/test_nia.py +1. Jungle trace, both junglers, all 4 seeds: no enemy Hero seen within 70 m 75-80% of the time; when a gank is open (24-76 s a game) the jungler is nearly always already in a fight call or ganking (0-19 s on other things); the biggest block is the healthy/not-fighting/not-held rule (50-140 s) - working as Dan set it Dec 14. Low jungle fighting comes from few chances, not a gank bug. Waning Crescent 0-2 casts a game (general ult rules).
- Nia hops to own up camps only, 4 seeds: 9,258 souls (8,979 before this fix, 11,294 with no hops), 1.2 deaths, enemy junglers 10,182; seeds 41 and 44 came out identical, so those games had no hops to enemy or respawning camps - the guess was mostly wrong. Single seeds swing too much to say whether hops cost farm (per seed vs no hops: 41 -27%, 42 -1%, 43 -40%, 44 +9%). Switch O2_NIA_HOPS=0 added for a same-seeds comparison.
- Dan (Dec 15): Nia stats and Crescent - health 678 (+79), AD growth +3.7, base attack speed 0.64 (growth still 2.3%), Waning Crescent cooldown 110 s (80 at T3 unchanged); Hero Roster doc updated to match (stats table, Crescent cooldown cell, summary paragraph, health note). Flight rebuild: Night Flight's gank and camp-hop uses now run inside decide_jungle at its two walks (to a gank target over 20 m, to an own up camp over 40 m) via jungle_fly, so the low-health retreat and the shop recall come first; the separate pre-AI flight rule was the cause of the extra recalls. Solo 12-minute jungle test (each jungler alone, real jungle AI): Nia with the old hops 5,169 souls and 49 s recalling, without hops 5,927 / 21 s (old stats); with the rebuilt hops 6,078 / 22 s, without 6,782 / 16 s (new stats); the timelines match within ~90 souls until minute 10, so the gap is about one camp cycle at the end. 9 of 15 hops ran the full 6 s without reaching the camp (over ~56 m).
- Nia hops A/B, same 8 seeds (45-52, 20 min), rebuilt hops and Dan's new stats: hops on 10,253 souls, 3.75 ganks, 1.0 deaths, 18-27 flights; hops off 10,746 souls (+4.6%, higher in 5 of 8; spread about +/-300), 4.1 ganks, 0.75 deaths, 1-3 flights. Hops no longer add ganks. Dan's stats vs old on the same seeds: hops off 10,356 -> 10,746 (+3.8%), hops on 9,364 -> 10,253 (+9.5%, incl. the fix). Dan (Dec 15): camp hops OFF (jobs.NIA_HOPS default off; O2_NIA_HOPS=1 turns them on for tests). Night Flight stays for ganks (target over 20 m) and escapes. tests/test_nia.py +1 (no hop by default).
- nia-tune: full suite on Dan's PC 469 passed, 1 xfailed. Merged to main and 6d1-wip (Nia's stat and Crescent numbers, flights inside the jungle AI, camp hops off). Dan (Dec 15): next, handoff part A (fear, Grimstag Rough Estimate T3, build sync for all 30 from the Roster); then jungle downtime - a jungler never sits waiting for camps; downtime goes to resetting, ganking lanes, setting up for objectives (the trace: 160-280 s idle per 20 min for every jungler, no enemy Hero within 70 m 75-80% of the time). Dan's priorities when reading results: high kill numbers are fine unless extreme; side bias and Heroes being unplayable or blown out matter most.
- Dec 15, design chat handoff part A (branch handoff-a):
  1. Dispels: already as the Design Decisions doc says (kit full dispels skip ultimate debuffs; item dispels remove hard CC only, ultimate CC included). Added "fear" to itemsys.CC_KINDS (groundwork) and to abilities.CC / HARD_CC / DEBUFFS so unstoppable, full dispels and the CC stats treat it the same. Test: an item dispel removes fear.
  2. Healing cuts never stack: already so (itemsys.heal_mult takes only the biggest cut). No change.
  3. Grimstag, Rough Estimate: T3 +10% (was +20%), so full tier shreds/gains 20% AD Resist (was 30%); test updated.
  4. Builds: all 30 launch Heroes synced to the Hero Roster's "Build and skill order" tables (read Dec 15): kits_o2.BUILDS_O2 = each Hero's first position (early buys, core, finish, in order); draft.POSITION_BUILDS = second positions (Elowen SDC, Grimstag Jungle, Ivar Jungle, Maelyn Support, Miyabi Tank, Nia SDC, Seira ADC). Starters and the flask stay with brain.starter_of; every Roster starter matched that rule, and every Roster skill order matched the engine's. The Dec 14 BUILD_SWAP (a build's Hunter's Knife / Beggar's Purse -> Prowler / Safeguard) is removed, so Junglers no longer buy Prowler. The handoff's 16 dropped Tier 2s all check out. Situational swaps ("Wound Fester against healers" etc.) are not modelled. The old BUILDS16 / O2_BUILDS16 switch is gone.
  5. Wall-walking (scoping only, no build): walls only matter in World._path and the straight-line check in _move_hero; movement has no collision. A wall-walk status that skips both, plus moving him to open ground when it ends (as Nia's landings), is a small job; the AI deciding when a wall cut is worth it is the real work. Open rules for Dan: can enemies reach him while he stands in a wall line (melee can, at 2.6-3.5 m); do his dashes pass walls during the window.
  Addendum (Design Decisions > Player and coach ratings): Hero pool soft cap - no hard limit, but past a player's top 5 Heroes by comfort, each unplayed Hero's comfort decays 2.3 a month instead of 1 (never below 70 in position). Not built: comfort decay belongs to the season layer, which doesn't exist yet; this rule goes in when it is built.
- handoff-a: full suite on Dan's PC 469 passed, 1 xfailed, 1 failed (test_mirrored_laning_game_basics: Rev dipped under his low line at 599.8 s of a 600 s game, so no 20 s was left to judge it). Test fixed to skip dips in a game's last 20 s; it passes here (28 s).
- handoff-a: tests/test_phase6a.py on Dan's PC after the fix: 14 passed (4:51); with the rest of his full run (469 passed, 1 xfailed) the suite passes. Merged to main and 6d1-wip.
- Dec 15, Squire4Hire logging, mechanical part (branch squire-log; logging only, no play change). Per Hero (u.stats, written in o2_fights_out hero rows): damage to enemy Heroes split ad / sd / pure (sums to the old hero_dmg), damage to structures, damage taken (health lost) and mitigated (resisted + absorbed by barriers), healing received (any source), healing prevented by healing cuts (credited to whoever applied the biggest cut), crowd control on enemy Heroes by kind ([applications, seconds]; a status re-applied every tick counts each time), souls at 20:00, level at the end, win. Per game: patch / region / event (from env O2_PATCH / O2_REGION / O2_EVENT until the season layer fills them), seed, draft = the rolled lineups in slot order (bans None: no draft AI yet), first objective (Manticore or Tarrasque, kind and team), first structure taken, team soul lead every 30 s. Matchups come from the lineups + result in reports. O2_MINUTES env sets o2_fights_out's game length (default 50). tests/test_squire_log.py, 4 tests. Still to define with Dan: resist bands, engage ultimates and the window after them, split-push, comp style tags, comeback threshold, "objective decided it".
- Dec 15, Squire4Hire identity signals (Dan: "judge this yourself" for 1-4; logging only): (1) damage to enemy Heroes by the target's resist band, on the resist that applied to the hit (pure: the target's higher resist) - low < 20% <= mid < 35% <= high (world.RESIST_BANDS; base resists run 6.7-16.2%, one defensive item lifts past 20%, a built tank past 35%). (2) Engage ultimates = an ultimate whose Roster job tags include Engage (Grimstag Rally, Jiao Typhoon, Maelyn Maelstrom Shell, Miyabi Kitsunebi, Ormund Magnet Pull, Rhomir Change of Scenery, Seira Dimension Door, Uma Stampede); per caster: casts, enemy Heroes its team killed within 6 s of a cast, and the caster's own kills + assists among them. (3) Split-pushing from 14:00 (after laning): alone = no allied Hero within 40 m, on the enemy half, within 25 m of a lane path (seconds); structures taken while alone (the killer had no ally within 40 m). (4) Comp style per team from the Roster job tags (a move's main tag 2, others 1): poke = Poke + Zone; dive = Engage + Burst from Assassins and Bruisers; front_to_back = Peel + Team buff + 4 per Frontliner + 2 per Marksman; pick = Lock-down + Finisher; split = 6 per Hero with Escape, Self-defence and Waveclear; top score is the tag, "mixed" when the runner-up is within 10%; scores kept. (6) Dan: for each Manticore / Tarrasque taken, minutes from it to the game's end and whether its taker won. (5) comeback threshold: Dan answered "yes" - asked what X is. Late-game (30+) win rate comes from game length + winner in reports. Seed 41, 18 min run here: all fields fill.
- Dan (Dec 15) on comebacks: a fixed X in souls, picked later from completed games; until then each record keeps winner_max_deficit (the deepest team soul deficit the winner came back from, from the 30 s soul lead) and comeback stays None (COMEBACK_X = None in o2_fights_out).
- squire-log: full suite on Dan's PC 474 passed, 1 xfailed, 1 failed (test_speed 23.0 s CPU in a 26:58 run with other programs running); test_speed alone passed in 10.47 s on his PC (here: main 10.6-11.0 s, squire-log 10.8-12.2 s CPU - the logging costs about nothing). Merged to main and 6d1-wip.

## Dec 15 — close-fix: objective pull deadlock (seed 46s)
- Baseline batch base15 (seeds 37-52, swapped, patch 1.0): 31/32 games ended; 46s hit the 50-min cap with Team A
  ~27k souls ahead and B down to its Mainframe (87%) for 13 min.
- Cause (traced with the new O2_TRACE_FROM end-game trace in o2_fights_out.py): the gather check before an
  objective pull needs every Hero within STAGE_RADIUS (8 m) of the staging spot. The puller (Uma, toughest Hero)
  walked in to reach the Manticore, crossed 8.29 m, the check cancelled the pull and walked her back; repeated
  every second, ~800 times. The "go" call held all six Heroes, so nobody finished the Mainframe.
- Fix (Dan chose A + B): (A) once the group has gathered, the pull is locked in for that monster; (B) safety net:
  the puller pulls anyway after PULL_STUCK = 15 s waiting at the staging spot.
- Closing rule (C: skip the Manticore when the enemy base is open) not built: the Manticore's +35% structure buff
  helps close; revisit only if the rerun shows long games with a big lead and an open base.
- First version failed test_standoffs_end (seed 61 jungler stand-off 170.5 s vs 120 limit; main 51.5/64.5): the lock
  never reset, so a puller could start the Manticore alone mid stand-off. Now the lock resets whenever the call
  isn't "go" or the objective is contested. Seed 61: 62.0/61.0 s, Manticore down 16:19 (main 15:58).
- 46s after the fix: A wins at 38.8 min; first Manticore 16:11 to B as before (early game unchanged).
- Batch findings to follow up: Dorla Support 1-15, Zhari ADC 1-13, Kairon Support 1-7; ADCs take 13.2 kills/game
  (others 1.3-3.3); Basilisk dens aren't counted in first_objective; comeback X still open (Claude suggested 10,000).

## Dec 15 — adc-kills: kill share and damage lab
- Jungle camp variants (cpA/cpB/cpAB) all lost jungler farm vs fix15 (souls at 20: 11,334 base; A 10,213, B 10,903,
  AB 10,747) and cut ganks 12.2 -> ~10.2: dropped with downtime (jungle-downtime branch not merged).
- ADC kill share (51%) follows damage share (44%); no kill-feeding by the AI. Ability audit (seeds 37/46, 25 min):
  every position holds ready abilities for a while; SDCs would gain ~20-35% casts at most.
- tools/o2_dps_lab.py: each Hero/position vs a stunned Yago dummy (same level, no items), 30 s, build bought from
  the souls of its level, basic attacks + non-ult abilities on cooldown. Median dps L13/L16: ADC 514/707, Jungle
  242/282, Tank 143/186, SDC 137/227, Support 112/133. Outliers: Miyabi Tank 565/655 (ADC-level); Zhari ADC 416/655
  and Seira ADC 438/619 sit mid-pack in the lab though they deal half the other ADCs' damage in games.

## Dec 15 — item-rebalance (Dan's numbers; O2_ITEMS_DEC15=0 restores the old ones)
- Lab finding: 1 SD was worth ~0.02-0.29 dps for an SDC vs ~0.7 per AD (median ~1/7); League gold pricing (35/AD,
  20/SD) assumed ~1/1.75. ADC builds multiplied damage x4.1, SDC builds x1.6 (level 13). Dan's target: both ~x3.
- New item numbers (all 37 items with AD / attack speed / SD): AD and attack speed ~x0.75, SD x3, whole AD, attack
  speed in halves (e.g. Giant's Blade 40 AD 15%, Storm Gauntlet 30 AD 32.5%, Trollhunter's Edge 25 AD 22.5%,
  Archmage's Orb 330 SD). Items doc and the item value sheet ("Proposed stats" tab) updated; "spell power"/"Spirit"
  renamed SD in the Items doc and Hero Roster.
- Lab after (level 13 / 16, build multiplier median): ADC x3.12 / x3.79, SDC x2.67 / x4.48. SDC spread is wide
  (L13: Vaelos x4.7, Seira x3.8, Bluffstone x3.6, Nia x2.7, Elowen x1.9, Rhomir x1.9, Qadir x1.3): per-Hero
  ratio work next. Side effects: Rev Tank x2.2-3.5 and Kairon Support x3.5 (SD items).
