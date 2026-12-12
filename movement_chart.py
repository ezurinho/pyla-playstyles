"""Flat bar chart of the per-scenario movement counts.

The chart reads the rows `check_env.py` already prints, so a bar cannot
disagree with its MOVEMENT line. It writes one HTML file: no script, no
images, no gradients. Each scenario gets one 600 px track split into moved,
allowed hold and refused hold.

A scenario with no MOVEMENT line gets a visible gap. It never gets a zero bar,
because a bar of length zero claims the scenario ran and held nothing.
"""
import re
from html import escape

TRACK_PX = 600
BAR_HEIGHT = 18
COLORS = {
    "moved": "#1f6f43",
    "allowed": "#93a397",
    "refused": "#b23a2b",
}


def geometry(frames, still, allowed, track=TRACK_PX):
    """Widths in pixels for one row, or None when there is no row.

    `still` counts frames with no movement. `allowed` counts the held frames
    the engine allowed (the scenarios that answer None). The rest of the held
    frames are refused, which is a stall. The three widths always add up to
    the track, so rounding never draws a bar past its end.

    No frame count means no measurement: the caller draws a gap. A zero-width
    bar plus "0 of 0 frames held" reads as a measured zero, which is a lie.
    """
    if frames is None:
        return None
    frames = int(frames)
    still = int(still or 0)
    allowed = int(allowed or 0)
    if frames <= 0:
        return None
    still = max(0, min(still, frames))
    allowed = max(0, min(allowed, still))
    moved = frames - still
    moved_px = int(track * moved / frames)
    allowed_px = int(track * allowed / frames)
    refused_px = track - moved_px - allowed_px
    return {
        "track": track,
        "moved": moved_px,
        "allowed": allowed_px,
        "refused": refused_px,
    }


def parse_movement_rows(lines, scenarios):
    """Chart rows from printed MOVEMENT lines, one slot per scenario.

    `lines` is the report text or a list of its lines. A scenario with no
    matching line becomes `(name, None, None, None)`, which `render` draws as
    a gap. A line for an unknown scenario is ignored: it cannot own a slot.
    """
    if isinstance(lines, str):
        lines = lines.splitlines()
    pattern = re.compile(
        r"^MOVEMENT (?P<name>.+?): (?P<still>\d+) held "
        r"\((?P<allowed>\d+) allowed, \d+ refused\) of (?P<frames>\d+) frames\.$"
    )
    found = {}
    for line in lines:
        match = pattern.match(line.strip())
        if not match:
            continue
        found[match.group("name")] = (
            int(match.group("frames")),
            int(match.group("still")),
            int(match.group("allowed")),
        )
    rows = []
    for name in scenarios:
        if name in found:
            frames, still, allowed = found[name]
            rows.append((name, frames, still, allowed))
        else:
            rows.append((name, None, None, None))
    return rows


def _row_html(name, frames, still=None, allowed=None):
    bar = geometry(frames, still, allowed)
    if bar is None:
        # A missing row is a full-width gap with a dashed edge. The row stays
        # in the list, so the reader sees that the measurement is absent.
        note = "no MOVEMENT row" if frames is None else "no frames"
        return (
            '<div class="row missing">'
            '<div class="name">%s</div>'
            '<div class="track gap"><span>%s</span></div>'
            '<div class="count">%s</div>'
            "</div>"
        ) % (escape(str(name)), note, note)
    segments = "".join(
        '<span class="seg %s" style="width:%dpx"></span>'
        % (kind, bar[kind])
        for kind in ("moved", "allowed", "refused")
        if bar[kind] > 0
    )
    if not segments:
        segments = '<span class="empty"></span>'
    still = int(still or 0)
    allowed = int(allowed or 0)
    label = "%d of %d frames held (%d allowed, %d refused)" % (
        still, frames, allowed, still - allowed)
    return (
        '<div class="row">'
        '<div class="name">%s</div>'
        '<div class="track">%s</div>'
        '<div class="count">%s</div>'
        "</div>"
    ) % (escape(str(name)), segments, escape(label))


def summary(rows):
    """Totals and the worst refused hold for the chart header.

    A missing row is not a zero: it counts as missing and stays out of the
    frame totals. The worst row is the one with the most refused frames, so a
    long stall is named even when another row is shorter.
    """
    totals = {"scenarios": 0, "frames": 0, "moved": 0, "allowed": 0,
              "refused": 0, "missing": 0, "worst": None}
    worst_name = None
    worst_refused = 0
    for name, frames, still, allowed in rows:
        totals["scenarios"] += 1
        if frames is None:
            totals["missing"] += 1
            continue
        frames = int(frames)
        still = max(0, min(int(still or 0), frames))
        allowed = max(0, min(int(allowed or 0), still))
        refused = still - allowed
        totals["frames"] += frames
        totals["moved"] += frames - still
        totals["allowed"] += allowed
        totals["refused"] += refused
        if refused > worst_refused:
            worst_name = str(name)
            worst_refused = refused
    totals["worst"] = (worst_name, worst_refused) if worst_name else None
    return totals


def _summary_html(rows):
    data = summary(rows)
    worst = "none" if data["worst"] is None else "%s (%d)" % data["worst"]
    return (
        '<div class="summary">'
        '<div class="stat"><span>scenarios</span><b>%d</b></div>'
        '<div class="stat"><span>frames</span><b>%d</b></div>'
        '<div class="stat"><span>moved</span><b>%d</b></div>'
        '<div class="stat"><span>held, allowed</span><b>%d</b></div>'
        '<div class="stat"><span>held, refused</span><b>%d</b></div>'
        '<div class="stat"><span>missing rows</span><b>%d</b></div>'
        '<div class="stat wide"><span>worst refused hold</span><b>%s</b></div>'
        '</div>'
    ) % (data["scenarios"], data["frames"], data["moved"], data["allowed"],
         data["refused"], data["missing"], escape(worst))


def render(rows, title="Movement by scenario"):
    """One HTML page from (name, frames, still, allowed) rows."""
    body = "\n".join(_row_html(*row) for row in rows)
    stats = _summary_html(rows)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>%s</title>
<style>
  body { background: #ffffff; color: #111111; margin: 28px;
         font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
  h1 { font-size: 18px; font-weight: 600; margin: 0 0 4px; }
  p { margin: 0 0 18px; color: #444444; }
  .legend { margin: 0 0 16px; }
  .summary { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 18px; }
  .stat { min-width: 116px; padding: 8px 10px; border: 1px solid #d8d8d8;
          background: #fafafa; }
  .stat span { display: block; color: #555555; font-size: 10px;
               letter-spacing: .06em; text-transform: uppercase; }
  .stat b { display: block; margin-top: 4px; font-size: 18px;
            font-variant-numeric: tabular-nums; }
  .stat.wide { min-width: 210px; }
  .key { display: inline-block; width: 12px; height: 12px; margin: 0 6px 0 16px;
         vertical-align: -1px; }
  .gapkey { background: #ffffff; border: 1px dashed #777777;
            box-sizing: border-box; }
  .key:first-child { margin-left: 0; }
  .row { display: grid; grid-template-columns: 190px %dpx 1fr;
         gap: 12px; align-items: center; min-height: %dpx; }
  .name { font-weight: 500; white-space: nowrap; overflow: hidden;
          text-overflow: ellipsis; }
  .track { width: %dpx; height: %dpx; background: #e8e8e8; display: flex; }
  .track.gap { background: #ffffff; border: 1px dashed #777777;
               box-sizing: border-box; align-items: center;
               justify-content: center; }
  .track.gap span { color: #555555; font-size: 12px; }
  .seg { height: %dpx; display: block; }
  .empty { width: 0; }
  .moved { background: %s; }
  .allowed { background: %s; }
  .refused { background: %s; }
  .count { color: #333333; white-space: nowrap; }
</style>
</head>
<body>
<h1>%s</h1>
<p>Every scenario, one flat bar. The bar is the frame count. Green moved,
grey held on purpose, red held when it should have moved. A dashed gap
means the MOVEMENT row is missing, not that the count is zero.</p>
        %s
<div class="legend">
  <span class="key" style="background:%s"></span>moved
  <span class="key" style="background:%s"></span>held, allowed
  <span class="key" style="background:%s"></span>held, refused
  <span class="key gapkey"></span>missing row
</div>
%s
</body>
</html>
""" % (
        escape(title), TRACK_PX, BAR_HEIGHT + 8,
        TRACK_PX, BAR_HEIGHT, BAR_HEIGHT,
        COLORS["moved"], COLORS["allowed"], COLORS["refused"],
        escape(title),
        stats,
        COLORS["moved"], COLORS["allowed"], COLORS["refused"], body)


def write(path, rows, title="Movement by scenario"):
    """Write the page and return the path."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render(rows, title))
    return path
