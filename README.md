# PylaAI playstyles

A Brawl Ball playstyle for [PylaAI](https://github.com/PylaAI/PylaAI), plus a small harness for checking that the playstyle can move before it reaches a match.

Release [0.1.33](https://github.com/ezurinho/pyla-playstyles/releases/tag/v0.1.33) (2026-12-12) carries `pyla-harness.exe`, `pyla-harness-0.1.33-windows-x64.zip`, `README.md`, `CHANGELOG.md`, `LICENSE` and `SHA256SUMS.txt`. The zip contains the harness, `ball_hawk.pyla`, this README, the changelog and the license, so a fresh folder has everything the harness checks.

## Install the playstyle

1. Copy `ball_hawk.pyla` from the extracted release zip (or the repository) into `cfgs_and_internal/playstyles`.
2. Restart PylaAI.
3. Pick BALL HAWK in Playstyles, or per brawler in the queue.

BALL HAWK is Brawl Ball only and works with any brawler. It pushes with the team, passes instead of dribbling into defenders, and keeps one player back to cover the goal. Its options are aimbot, forced pass, chase free ball and defence radius.

## Check it

The playstyle runs with Pyla's empty `__builtins__` and only the engine helpers. The harness reproduces that environment:

```bash
python check_env.py
python fuzz_env.py 200 --seed 7
python replay_logs.py
```

`check_env.py` runs 29 named scenarios and requires every one to return a move. Add `--chart movement-chart.html` to get one flat bar per scenario: green for a move, grey for a hold the engine allows, red for a hold that is a stall. The bars read the same rows as the MOVEMENT lines. A missing MOVEMENT row is drawn as a dashed gap, never as a zero bar. A summary above the bars counts every frame and names the scenario with the most refused holds. `artifacts/movement-chart.png` is a screenshot of that page. `fuzz_env.py` runs hostile states with a fixed seed. `replay_logs.py` measures local match logs; pass `--list logs/before.jsonl.gz,logs/after.jsonl.gz` to compare two files. Add `--playstyles a.pyla,b.pyla` to replay the same logs through each style and print one summary row per style. The comparison scores each session from 0 to 100. The score starts from the free-ball chase rate, falls back to the moving-frame share, and subtracts exceptions and invalid moves. The `min` column is the worst session for that style, so a good average cannot hide one bad run. The `best` column marks the style with the highest worst session on those logs; ties share the mark. Add `--playstyles-csv styles.csv` to write the same rows to a CSV file. Add `--playstyles-chart styles.html` to write a flat bar chart of the worst session score for each style; a style with no scored session gets a gap, not a zero bar. The same page adds a strong-session rate: the share of sessions at or above 70 in the older half against the newer half. A style with fewer than two scored sessions gets a gap. Set `PYLA_MATCH_LOGS` when the logs are not in Pyla's default Windows folder. Use `pyla-harness validate match.jsonl.gz` to check one log before replay; it names the line and field when a frame is malformed.

`pyla-harness.exe --version` prints the harness version. The extracted zip runs the same checks without Python:

```powershell
pyla-harness.exe check
pyla-harness.exe fuzz 200 --seed 7
pyla-harness.exe replay --list logs\before.jsonl.gz,logs\after.jsonl.gz
pyla-harness.exe replay --playstyles ball_hawk.pyla,other.pyla --playstyles-csv styles.csv --list logs\before.jsonl.gz
pyla-harness.exe validate logs\before.jsonl.gz
```

It is unsigned, so SmartScreen may warn. The `.pyla` file is still the playstyle you install in PylaAI; the executable only runs the checks and the replay.

## Real match log check

No captured match log is in this repo. The two files in `tests/fixtures` are synthetic, so they prove the parser shape but not a real game.

PylaAI writes match logs here on Windows:

```text
C:\Games\jsjsjsjs\brawl stars\pyla-stable-v1.1\cfgs_and_internal\match_logs\default
```

To capture one:

1. Start PylaAI with BALL HAWK selected.
2. Play one Brawl Ball match to the result screen.
3. Copy the newest `*.jsonl.gz` file from that folder to a local path outside the repo.
4. Run the parser on the copy.

```powershell
python replay_logs.py --validate "C:\path\to\match.jsonl.gz"
python replay_logs.py --list "C:\path\to\match.jsonl.gz"
pyla-harness.exe validate "C:\path\to\match.jsonl.gz"
```

If the log is in another folder, set `PYLA_MATCH_LOGS` to that folder and run `python replay_logs.py 1`. Do not commit a real log: it can contain player names and account data.

## What it does not do

- It does not include PylaAI or a game client. PylaAI 1.1.x is required.
- It does not run without local match logs for replay. The fixed-seed check and fuzz do not need logs.
- It is not affiliated with Supercell or PylaAI.

Using automation in Brawl Stars can get the account banned. Use an account you are willing to lose.
