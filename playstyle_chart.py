"""Flat chart of the worst session score for each playstyle.

The chart reads the same rows as the comparison table. A style with no
scored session gets a gap, because a zero-length bar would claim a measured
zero. No script, no images, no gradients.
"""
from html import escape

TRACK_PX = 600
BAR_HEIGHT = 20
STRONG_MIN = 70


def geometry(score, track=TRACK_PX):
    """Bar width in pixels for one worst-session score, or None."""
    if score is None or score == "":
        return None
    value = max(0.0, min(100.0, float(score)))
    return {
        "track": track,
        "width": int(round(track * value / 100.0)),
        "score": value,
    }


def _tone(score):
    if score >= 70:
        return "good"
    if score >= 40:
        return "mid"
    return "bad"


def summary(rows):
    """Count the scored styles and find the lowest worst-session score."""
    scored = [(str(row[0]), float(row[1])) for row in rows
              if row[1] is not None and row[1] != ""]
    lowest = min(scored, key=lambda item: item[1]) if scored else None
    return {"styles": len(rows), "scored": len(scored), "lowest": lowest}


def strong_rate(scores, minimum=STRONG_MIN):
    """Share of scored sessions at or above the strong threshold, 0-100."""
    values = [float(score) for score in scores
              if score is not None and score != ""]
    if not values:
        return None
    strong = sum(1 for score in values if score >= minimum)
    return round(100.0 * strong / len(values), 1)


def retention(scores):
    """Compare the strong-session rate in the older and newer halves."""
    values = [float(score) for score in scores
              if score is not None and score != ""]
    if len(values) < 2:
        return None
    middle = len(values) // 2
    older = strong_rate(values[:middle])
    newer = strong_rate(values[middle:])
    return {
        "older": older,
        "newer": newer,
        "delta": newer - older,
        "sessions": len(values),
        "threshold": STRONG_MIN,
    }


def spread(scores):
    """Distance between the best and worst scored session, 0-100."""
    values = [float(score) for score in scores
              if score is not None and score != ""]
    if len(values) < 2:
        return None
    return round(max(values) - min(values), 1)


def _spread_html(rows):
    parts = []
    for row in rows:
        if len(row) < 4:
            continue
        value = spread(row[3])
        if value is None:
            continue
        parts.append(
            '<div class="ret-row" data-spread="%s">'
            '<div class="name">%s</div>'
            '<div class="ret-track"><span class="bar mid" style="width:%g%%"></span></div>'
            '<div class="count">%g</div>'
            "</div>" % (escape(str(row[0])), escape(str(row[0])), value, value)
        )
    if not parts:
        return ""
    return (
        '<h2>Score spread by playstyle</h2>'
        '<p>Best scored session minus worst scored session. '
        'A wide bar means the style swings more.</p>'
        '<div class="ret-list">%s</div>' % "\n".join(parts)
    )


def _row_html(name, score, best):
    bar = geometry(score)
    label = escape(str(name))
    if bar is None:
        return (
            '<div class="row missing" data-style="%s">'
            '<div class="name">%s</div>'
            '<div class="track gap"><span>no scored session</span></div>'
            '<div class="count">-</div>'
            "</div>"
        ) % (label, label)
    marker = '<span class="best">best</span>' if best else ""
    return (
        '<div class="row" data-style="%s">'
        '<div class="name">%s%s</div>'
        '<div class="track"><span class="bar %s" style="width:%g%%"></span></div>'
        '<div class="count">%d%%</div>'
        "</div>"
    ) % (label, label, marker, _tone(bar["score"]), bar["score"],
         int(round(bar["score"])))


def _retention_html(rows):
    if not any(len(row) > 3 and row[3] for row in rows):
        return ""
    lines = []
    for row in rows:
        name = row[0]
        scores = row[3] if len(row) > 3 else []
        data = retention(scores)
        label = escape(str(name))
        if data is None:
            lines.append(
                '<div class="ret-row" data-style="%s">'
                '<div class="name">%s</div>'
                '<div class="ret-gap">needs two scored sessions</div>'
                "</div>" % (label, label)
            )
            continue
        cells = []
        for key in ("older", "newer"):
            rate = data[key]
            tone = _tone(rate)
            cells.append(
                '<div class="ret-cell"><span class="ret-label">%s</span>'
                '<div class="ret-track"><span class="bar %s" style="width:%g%%"></span></div>'
                '<b>%d%%</b></div>'
                % (key, tone, rate, int(round(rate)))
            )
        lines.append(
            '<div class="ret-row" data-style="%s">'
            '<div class="name">%s</div>'
            '<div class="ret-pairs">%s</div>'
            "</div>" % (label, label, "".join(cells))
        )
    if not lines:
        return ""
    return (
        '<h2>Strong-session rate</h2>'
        '<p>Share of sessions at or above %d, older half against newer half. '
        "A flat bar means the style kept the same share of strong sessions.</p>"
        '<div class="ret-list">%s</div>' % (STRONG_MIN, "\n".join(lines))
    )


def _summary_html(rows):
    data = summary(rows)
    lowest = "none" if data["lowest"] is None else "%s (%d%%)" % (
        data["lowest"][0], int(round(data["lowest"][1])))
    return (
        '<div class="summary">'
        '<div class="stat"><span>styles</span><b>%d</b></div>'
        '<div class="stat"><span>scored</span><b>%d</b></div>'
        '<div class="stat wide"><span>lowest worst session</span><b>%s</b></div>'
        "</div>"
    ) % (data["styles"], data["scored"], escape(lowest))


def render(rows, title="Worst session by playstyle"):
    """One HTML page from (name, score, best) rows."""
    scored = any(row[1] is not None and row[1] != "" for row in rows)
    if scored:
        body = "\n".join(_row_html(row[0], row[1], row[2]) for row in rows)
    else:
        body = ('<p class="empty">No scored session in these logs. '
                "The chart needs at least one session with frames.</p>")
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
  .summary { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 18px; }
  .stat { min-width: 116px; padding: 8px 10px; border: 1px solid #d8d8d8;
          background: #fafafa; }
  .stat span { display: block; color: #555555; font-size: 10px;
               letter-spacing: .06em; text-transform: uppercase; }
  .stat b { display: block; margin-top: 4px; font-size: 18px;
            font-variant-numeric: tabular-nums; }
  .stat.wide { min-width: 210px; }
  .row { display: grid; grid-template-columns: 190px %dpx 1fr;
         gap: 12px; align-items: center; min-height: 32px; }
  .name { font-weight: 500; white-space: nowrap; overflow: hidden;
          text-overflow: ellipsis; }
  .best { margin-left: 6px; color: #1f6f43; font-size: 10px;
          letter-spacing: .06em; text-transform: uppercase; }
  .track { width: %dpx; max-width: 100%%; height: %dpx; background: #e8e8e8;
           display: flex; }
  @media (max-width: 700px) {
    body { margin: 18px; }
    .row { grid-template-columns: 104px 1fr 44px; gap: 8px; }
    .name { font-size: 12px; }
    .best { display: none; }
    .track { width: 100%%; }
    .track.gap span { font-size: 10px; }
  }
  .track.gap { background: #ffffff; border: 1px dashed #777777;
               box-sizing: border-box; align-items: center;
               justify-content: center; }
  .track.gap span { color: #555555; font-size: 12px; }
  .bar { height: %dpx; display: block; }
  .good { background: #1f6f43; }
  .mid { background: #a86b12; }
  .bad { background: #b23a2b; }
  .count { color: #333333; white-space: nowrap;
           font-variant-numeric: tabular-nums; }
  .empty { padding: 14px; border: 1px dashed #777777; }
  h2 { font-size: 15px; font-weight: 600; margin: 24px 0 4px; }
  .ret-list { border-top: 1px solid #d8d8d8; }
  .ret-row { display: grid; grid-template-columns: 190px 1fr; gap: 12px;
             align-items: center; padding: 7px 0; border-bottom: 1px solid #eeeeee; }
  .ret-pairs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .ret-cell { display: grid; grid-template-columns: 42px 1fr 42px; gap: 8px;
              align-items: center; min-height: 22px; }
  .ret-label { color: #555555; font-size: 10px; text-transform: uppercase;
               letter-spacing: .06em; }
  .ret-track { height: 14px; background: #e8e8e8; display: flex; }
  .ret-cell b { color: #333333; font-variant-numeric: tabular-nums; }
  .ret-gap { color: #555555; font-size: 12px; border: 1px dashed #777777;
             padding: 4px 8px; }
  @media (max-width: 700px) {
    .ret-row { grid-template-columns: 104px 1fr; gap: 8px; }
    .ret-pairs { grid-template-columns: 1fr; gap: 4px; }
    .ret-cell { grid-template-columns: 36px 1fr 36px; gap: 5px; }
  }
</style>
</head>
<body>
<h1>%s</h1>
<p>One flat bar per playstyle. The bar is the worst session score from 0 to
100 on the same logs. A dashed gap means no session could be scored.</p>
%s
%s
%s
<p>made by ezur</p>
</body>
</html>
""" % (escape(title), TRACK_PX, TRACK_PX, BAR_HEIGHT, BAR_HEIGHT,
       escape(title), _summary_html(rows), body,
       _retention_html(rows) + _spread_html(rows))


def write(path, rows, title="Worst session by playstyle"):
    """Write the chart and return the path."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(render(rows, title))
    return path
