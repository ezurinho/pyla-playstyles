# PylaAI playstyles

A Brawl Ball playstyle for [PylaAI](https://github.com/PylaAI/PylaAI), plus a small harness for checking that the playstyle can move before it reaches a match.

Release [0.1.1](https://github.com/ezurinho/pyla-playstyles/releases/tag/v0.1.1) carries `pyla-harness.exe`, `pyla-harness-0.1.1-windows-x64.zip` and `SHA256SUMS.txt`. The playstyle itself is [ball_hawk.pyla](https://github.com/ezurinho/pyla-playstyles/blob/main/ball_hawk.pyla) in this repository; the release carries the harness only.

## Install the playstyle

1. Copy `ball_hawk.pyla` from the repository into `cfgs_and_internal/playstyles`.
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

`check_env.py` runs 29 named scenarios and requires every one to return a move. `fuzz_env.py` runs hostile states with a fixed seed. `replay_logs.py` measures local match logs; pass `--list logs/before.jsonl.gz,logs/after.jsonl.gz` to compare two files. Set `PYLA_MATCH_LOGS` when the logs are not in Pyla's default Windows folder.

The Windows executable runs the same three checks without Python:

```powershell
pyla-harness.exe check
pyla-harness.exe fuzz 200 --seed 7
pyla-harness.exe replay --list logs\before.jsonl.gz,logs\after.jsonl.gz
```

It is unsigned, so SmartScreen may warn. The `.pyla` file is still the playstyle you install in PylaAI; the executable only runs the checks and the replay.

## What it does not do

- It does not include PylaAI or a game client. PylaAI 1.1.x is required.
- It does not run without local match logs for replay. The fixed-seed check and fuzz do not need logs.
- It is not affiliated with Supercell or PylaAI.

Using automation in Brawl Stars can get the account banned. Use an account you are willing to lose.
