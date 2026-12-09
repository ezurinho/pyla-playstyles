# Changelog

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
