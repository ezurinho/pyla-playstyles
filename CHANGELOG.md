## 0.1.34 - 2026-12-12

- feat: add a flat score-spread chart for each playstyle

## 0.1.33 - 2026-12-12

- The playstyle chart adds a strong-session rate. It is the share of sessions at or above 70 in the older half against the newer half. A style with fewer than two scored sessions gets a gap. Tests cover the rate, the split, the gaps and the old three-column input.

## 0.1.32 - 2026-12-12

- The playstyle comparison writes a flat worst-session chart with `--playstyles-chart`. Each bar is the lowest session score for one style on the same logs; an unscored style gets a gap, not a zero bar. Tests cover the widths, the best mark, the empty state and the CLI file.

## 0.1.31 - 2026-12-12

- The playstyle comparison marks the best style on the same logs: the one with the highest worst-session score. Ties share the `best` mark. The CSV has the same field. Tests cover a clear winner, a tie, no score and an unscored style.

## 0.1.30 - 2026-12-12

- The playstyle comparison adds a 0-100 score per session and a `min` column with the worst session for each style. The score subtracts exceptions and invalid moves. The CSV has the same `min_score` field. Tests cover the full score, penalties, no frames and the worst-session pick.

## 0.1.29 - 2026-12-12

- The movement chart starts with a flat summary: scenarios, frames, moved, allowed holds, refused holds and missing rows. It also names the scenario with the most refused holds. Tests cover the totals and the missing-row case.

## 0.1.28 - 2026-12-11

- Export the compared playstyle summary to CSV with `--playstyles-csv`. A test covers the header, quoting and empty input.

# Changelog

## 0.1.24 - 2026-12-11

- The harness `replay` command accepts `--playstyles` and forwards it to the comparison.

## 0.1.24 - 2026-12-11

- Add `--playstyles` to replay the same match logs through several styles and print one summary row per style. A test covers the comparison.

## 0.1.24 - 2026-12-11

- The README names the 0.1.24 zip. A test now ties the tag and archive name to the harness version.

## 0.1.21 - 2026-12-11

- The README says where PylaAI writes a real match log and which commands validate and replay it. The repo still has no captured log.

## 0.1.20 - 2026-12-11

- The parser validates lobby, countdown, result and rewards lines, not only match frames.
- Add a deterministic complete match fixture and label the old file as a shape fixture. A captured real match log is still needed from Edward.

## 0.1.19 - 2026-12-11

- The README names the `validate` command, not a flag the harness does not take.

## 0.1.18 - 2026-12-11

- `--validate` reads a plain or gzip match log and names the line and field when a frame is malformed.
- The shape example is parsed by the test suite; it is not a captured match.

## 0.1.17 - 2026-12-11

- A log passed twice in `--list` is measured once. The table no longer counts
  the same match twice.

## 0.1.16 - 2026-12-11

- A chart path that cannot be written now names the path and exits 2. It used
  to fail with a traceback after the full check had run.

## 0.1.15 - 2026-12-11

- The Windows release checks read the `RESULT: PASS / 29 of 29` line the
  harness prints, so a clean run no longer fails the job.
- `--help` ends with `made by ezur`.

## 0.1.14 - 2026-12-11

- The movement chart draws a missing MOVEMENT row as a dashed gap, not as a
  zero bar.
- `check_env.py --chart` reads the same MOVEMENT lines it prints, so the chart
  and the console output cannot disagree.

## 0.1.13 - 2026-12-09

- Replay counts an invalid movement instead of skipping it, so a broken line
  cannot make a playstyle look better than it is.
- `--list` given a folder now says it needs the `.jsonl.gz` files, not that the
  path is missing.

## 0.1.12 - 2026-12-09

- Replay treats a non-text `_brawler` value as a malformed line instead of
  crashing with a `TypeError`.
- The release checksum covers every published asset, not only the executable
  and the zip.
