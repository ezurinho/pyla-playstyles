# PylaAI playstyles

Playstyles for [PylaAI](https://github.com/PylaAI/PylaAI), the screen-reading Brawl Stars bot.

## BALL HAWK

`ball_hawk.pyla` — Brawl Ball only. Works with any brawler.

Pushes with the team, fights at each brawler's safe range, passes to a teammate instead of dribbling into defenders, contests the ball only when it can win the race, covers your goal when the ball is in your half, and keeps one player back.

**Install**

1. Copy the `.pyla` into `cfgs_and_internal/playstyles`.
2. Restart PylaAI.
3. Pick it in Playstyles, or per brawler in the queue.

**Options:** Aimbot · Forced pass · Chase free ball · Defence radius.

Requires Pyla 1.1.x. Not affiliated with Supercell: use at your own risk.

## Check

The playstyle runs with Pyla's empty `__builtins__` and only the engine
helpers; a `NameError` makes the bot stand still. The harness reproduces that
environment:

    python check_env.py      # 29 named scenarios, each must move
    python fuzz_env.py 200 --seed 7   # 200 hostile states, fixed seed
    python replay_logs.py    # local match logs, when you have them
    python replay_logs.py --list logs/before.jsonl.gz,logs/after.jsonl.gz  # same matches, before/after

`replay_logs.py` exits `0` when every log produced a measurement, `1` when a
log is unreadable or has no match frames, and `2` for a bad `--list` argument
or a missing path. CI runs `check_env.py`, the fixed-seed fuzz and the CLI
exit-code tests on every push. A full replay still needs local Pyla
match logs, so it is not a CI gate.
Point `PYLA_MATCH_LOGS` at the log directory when it is not the default
Windows path; `replay_logs.py` then reads the same logs without an edit.

## Windows harness download

GitHub Releases carries `pyla-harness.exe` and
`pyla-harness-*-windows-x64.zip`, plus `SHA256SUMS.txt`. The executable is the
three harness commands in one file and needs no Python:

    pyla-harness.exe check
    pyla-harness.exe fuzz 200 --seed 7
    pyla-harness.exe replay --list logs\before.jsonl.gz,logs\after.jsonl.gz

`check` and `fuzz` use the bundled `ball_hawk.pyla`. `replay` reads match logs
from `PYLA_MATCH_LOGS` or Pyla's default log folder. The `.pyla` file is still
the playstyle you install in PylaAI; the executable only runs the checks and
the replay. It is unsigned, so Windows SmartScreen may warn; verify the
download against `SHA256SUMS.txt`.

### Upgrade and rollback

The harness keeps no settings or history. Replace `pyla-harness.exe` (or unzip
the newer archive into the same folder) and keep using it; the installed
`ball_hawk.pyla` is a separate file in PylaAI and is not touched. To roll back,
keep the previous executable or download the previous release. Reinstall the
older `.pyla` only if you also want the old playstyle behavior.

## License

MIT. See [LICENSE](LICENSE). PylaAI is a separate project with its
own terms; this playstyle is not affiliated with Supercell.
