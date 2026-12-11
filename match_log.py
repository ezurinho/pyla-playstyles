"""Read and validate a Pyla match log.

A real log is JSON Lines. It can be plain text or gzip. Each match frame has a
player box, the other boxes, the map position, the ball and the walls. One bad
line must name its line and field, not stop with a traceback.
"""
from __future__ import annotations

import gzip
import json
import math
import os


class MatchLogError(ValueError):
    """A match log cannot be read or does not have the engine shape."""


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(value)


def _box(value) -> bool:
    return isinstance(value, (list, tuple)) and len(value) >= 4 \
        and all(_number(part) for part in value[:4])


def _boxes(value) -> bool:
    return isinstance(value, (list, tuple)) and all(_box(box) for box in value)


def _point(value) -> bool:
    return isinstance(value, (list, tuple)) and len(value) >= 2 \
        and all(_number(part) for part in value[:2])


def _common_event(frame, line_no: int) -> str:
    where = "line %d: " % line_no if line_no else ""
    if not isinstance(frame, dict):
        raise MatchLogError(where + "frame is not a JSON object")
    state = frame.get("state")
    if not isinstance(state, str):
        raise MatchLogError(where + "state is not text")
    det = frame.get("det")
    if det is not None and not isinstance(det, dict):
        raise MatchLogError(where + "det is not an object")
    brawler = frame.get("_brawler")
    if brawler is not None and not isinstance(brawler, str):
        raise MatchLogError(where + "_brawler is not text")
    return where


def validate_event(frame, line_no: int = 0) -> bool:
    """Check one line of a match log. Return True for a match frame.

    Lobby, countdown, result and rewards lines are validated too. An unknown
    state is allowed and skipped: a newer engine may add one.
    """
    where = _common_event(frame, line_no)
    state = frame.get("state")
    if state == "match":
        return validate_frame(frame, line_no)
    if state == "lobby":
        return False
    if state == "countdown":
        value = frame.get("countdown")
        if value is not None and (not _number(value) or value < 0):
            raise MatchLogError(where + "countdown is not a positive number")
        return False
    if state == "result":
        result = frame.get("result")
        if not isinstance(result, dict):
            raise MatchLogError(where + "result is not an object")
        outcome = result.get("outcome")
        if outcome is not None and not isinstance(outcome, str):
            raise MatchLogError(where + "result.outcome is not text")
        score = result.get("score")
        if score is not None and (not isinstance(score, (list, tuple))
                                  or len(score) < 2
                                  or not all(_number(part) for part in score[:2])):
            raise MatchLogError(where + "result.score is not a pair of numbers")
        return False
    if state == "rewards":
        rewards = frame.get("rewards")
        if not isinstance(rewards, (list, tuple)) or not rewards:
            raise MatchLogError(where + "rewards is not a non-empty list")
        for index, reward in enumerate(rewards):
            if not isinstance(reward, dict):
                raise MatchLogError(where + "rewards[%d] is not an object" % index)
            if not isinstance(reward.get("name"), str):
                raise MatchLogError(where + "rewards[%d].name is not text" % index)
            amount = reward.get("amount")
            if not _number(amount) or amount < 0:
                raise MatchLogError(where + "rewards[%d].amount is not a positive number" % index)
        return False
    return False


def validate_frame(frame, line_no: int = 0) -> bool:
    """Check one decoded frame. Return True for a match frame."""
    where = "line %d: " % line_no if line_no else ""
    if not isinstance(frame, dict):
        raise MatchLogError(where + "frame is not a JSON object")
    state = frame.get("state")
    if not isinstance(state, str):
        raise MatchLogError(where + "state is not text")
    if state != "match":
        return False
    det = frame.get("det")
    if not isinstance(det, dict):
        raise MatchLogError(where + "det is not an object")
    player = det.get("player")
    if player is not None and (not isinstance(player, (list, tuple))
                               or not player or not _box(player[0])):
        raise MatchLogError(where + "det.player is not a box")
    for key in ("enemy", "teammate"):
        value = det.get(key)
        if value is not None and not _boxes(value):
            raise MatchLogError(where + "det.%s is not a list of boxes" % key)
    for key in ("walls", "bushes"):
        value = frame.get(key)
        if value is not None and not _boxes(value):
            raise MatchLogError(where + "%s is not a list of boxes" % key)
    raw_map = frame.get("map_position")
    if raw_map is not None:
        if isinstance(raw_map, dict):
            if not (_number(raw_map.get("col")) and _number(raw_map.get("row"))):
                raise MatchLogError(where + "map_position needs col and row")
        elif not (isinstance(raw_map, (list, tuple)) and len(raw_map) >= 2
                  and _number(raw_map[0]) and _number(raw_map[1])):
            raise MatchLogError(where + "map_position is not a pair or object")
    elements = frame.get("elements_view")
    if elements is not None:
        if not isinstance(elements, dict):
            raise MatchLogError(where + "elements_view is not an object")
        balls = elements.get("ball")
        if balls is not None:
            if not isinstance(balls, (list, tuple)):
                raise MatchLogError(where + "elements_view.ball is not a list")
            for index, ball in enumerate(balls):
                if not isinstance(ball, dict) or not _point(ball.get("point")):
                    raise MatchLogError(
                        where + "elements_view.ball[%d].point is not a point" % index
                    )
    brawler = frame.get("_brawler")
    if brawler is not None and not isinstance(brawler, str):
        raise MatchLogError(where + "_brawler is not text")
    return True


def _open_text(path: str):
    with open(path, "rb") as probe:
        magic = probe.read(2)
    if magic == b"\x1f\x8b":
        return gzip.open(path, "rt", encoding="utf-8", errors="strict")
    return open(path, "r", encoding="utf-8", errors="strict")


def parse_events(path: str) -> list[dict]:
    """Return every validated event in a JSONL or JSONL.GZ log."""
    if not os.path.isfile(path):
        raise MatchLogError("missing log: %s" % path)
    events = []
    line_no = 0
    try:
        with _open_text(path) as handle:
            for line_no, line in enumerate(handle, 1):
                text = line.strip()
                if not text:
                    raise MatchLogError("line %d: blank line" % line_no)
                try:
                    event = json.loads(text)
                except json.JSONDecodeError as error:
                    raise MatchLogError(
                        "line %d: invalid JSON: %s" % (line_no, error.msg)
                    ) from error
                validate_event(event, line_no)
                events.append(event)
    except UnicodeDecodeError as error:
        raise MatchLogError(
            "line %d: the log is not UTF-8: %s" % (line_no + 1, error.reason)
        ) from error
    except (OSError, EOFError, gzip.BadGzipFile) as error:
        raise MatchLogError("cannot read %s: %s" % (path, error)) from error
    if not events:
        raise MatchLogError("empty log: %s" % path)
    return events


def parse_log(path: str) -> list[dict]:
    """Return every match frame from a log. Other events are validated too."""
    frames = [event for event in parse_events(path) if event.get("state") == "match"]
    if not frames:
        raise MatchLogError("no match frames in %s" % path)
    return frames
