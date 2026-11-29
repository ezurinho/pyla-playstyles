# PylaAI playstyles

Community playstyles for [PylaAI](https://github.com/PylaAI/PylaAI), the screen-only Brawl Stars bot.

## Brawl Ball · Lane Anchor

`brawl_ball_lane.pyla` — Brawl Ball only. Works with every brawler: the movement profile is picked from the brawler's attack range (tank / bruiser / ranged / sniper / lobber) instead of assuming one role.

**Priorities, per frame:**

1. Never kick from your own goal cage (`is_in_brawlball_goal`).
2. Fight only inside range and with a real line of fire (`is_enemy_hittable` + `get_hittable_aim_point` for corner shots).
3. Chase the ball only when the race is winnable, measured by walking distance (`find_path` + `tiles_between`), not the straight line.
4. Ball in your half: stand between the ball and your goal, further back the longer your range.
5. Last man back: hold the halfway line instead of joining the attack.
6. 2+ enemies inside 1.25x your range with no teammate close: give ground while shooting.
7. While carrying the ball the attack button kicks, so no attacks or supers are used on enemies; a pressured carrier kicks early (0.45 s) instead of losing the ball.

**Options** (Playstyles tab): Aimbot, chase free ball, defence radius.

**Install**

1. Copy `brawl_ball_lane.pyla` into `cfgs_and_internal/playstyles`, next to `skeleton.py`.
2. Restart PylaAI.
3. Pick it on the Playstyles tab, or per brawler in the queue.

Requires Pyla 1.1.x: it uses the tile-based API (`get_brawler_range` in tiles, `move_towards`, `find_path`, `tiles_between`, `find_ball`, `ball_kick_point`, `is_in_brawlball_goal`).

## Notes

- Not affiliated with Supercell. Brawl Stars is a trademark of Supercell Oy.
- Automation can get accounts banned. Use at your own risk, and not on an account you care about.
- Playstyles run sandboxed by Pyla without imports or builtins; this one only calls the documented context API.

## Sync

`sync-github.sh` uploads the files in this folder to this repository with the GitHub Contents API:

```bash
bash docs/pyla/sync-github.sh "mensaje"
```
