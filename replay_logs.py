"""Replay real match logs through the playstyle and grade its decisions.

The match log has everything the engine fed the playstyle: player, enemies,
teammates, walls, the ball and the map row. Rebuilding that context and running
the current ball_hawk.pyla over thousands of real frames shows how the bot would
have played those exact situations, without waiting for a new match.

The engine helpers are approximated (the real ones are compiled into Pyla):
straight-line move_towards, swept-circle path checks against the logged walls,
tiles at 36 px. Decisions are therefore indicative, not bit-exact.

    python replay_logs.py [log_count]
    python replay_logs.py --list log-a.jsonl.gz,log-b.jsonl.gz

Reports per match: frames, still frames, exceptions, and - the number that
matters - how often a free ball more than 3 tiles away is actually chased.
"""
import argparse
import glob
import gzip
import json
import math
import os
import sys

import check_env
import playstyle_chart
from match_log import MatchLogError, parse_log, validate_frame

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS_LOG_DIR = (
    "C:/Games/jsjsjsjs/brawl stars/pyla-stable-v1.1/cfgs_and_internal/"
    "match_logs/default"
)


def _default_log_dir():
    """The author's Windows path is not a default on Linux or macOS."""
    override = os.environ.get("PYLA_MATCH_LOGS")
    if override:
        return override
    if os.name == "nt":
        return WINDOWS_LOG_DIR
    return os.path.join(os.path.expanduser("~"), "pyla", "match_logs")


def _csv_cell(value):
    """Quote one CSV cell without changing a plain label."""
    text = str(value)
    if any(char in text for char in '",\n\r'):
        return '"' + text.replace('"', '""') + '"'
    return text


def session_trend(results):
    """Compare the older and newer half of the replayed sessions."""
    if len(results) < 2:
        return None
    middle = len(results) // 2
    halves = (results[:middle], results[middle:])
    free_totals = [sum(int(item.get("chased_total", 0)) for item in half) for half in halves]
    metric = "free ball" if all(total > 0 for total in free_totals) else "still frames"
    rates = []
    for index, half in enumerate(halves):
        if metric == "free ball":
            rates.append(100.0 * sum(int(item.get("chased", 0)) for item in half) / free_totals[index])
        else:
            frames = sum(int(item.get("frames", 0)) for item in half)
            if frames <= 0:
                return None
            rates.append(100.0 * sum(int(item.get("still", 0)) for item in half) / frames)
    return {"metric": metric, "older": rates[0], "newer": rates[1], "delta": rates[1] - rates[0]}


def session_trend_reason(results):
    """Say why the trend is absent instead of hiding the section."""
    if len(results) < 2:
        return "needs at least two sessions"
    free_totals = [int(item.get("chased_total", 0)) for item in results]
    frames = sum(int(item.get("frames", 0)) for item in results)
    if not all(total > 0 for total in free_totals) and frames <= 0:
        return "needs free-ball or frame totals"
    return "no comparable halves"


def playstyle_score(result):
    """Score one session from 0 to 100.

    The base is the free-ball chase rate. A session without a free ball uses
the moving-frame share. Exceptions and invalid moves subtract their share of
the frames, so a style cannot hide a crash behind a good average.
    """
    frames = int(result.get("frames", 0) or 0)
    if frames <= 0:
        return None
    chased_total = int(result.get("chased_total", 0) or 0)
    if chased_total > 0:
        base = 100.0 * int(result.get("chased", 0) or 0) / chased_total
    else:
        base = 100.0 - 100.0 * int(result.get("still", 0) or 0) / frames
    bad = int(result.get("exceptions", 0) or 0) + int(result.get("invalid", 0) or 0)
    penalty = 100.0 * bad / frames
    return round(max(0.0, min(100.0, base - penalty)), 1)


def minimum_score(results):
    """Return the worst session score, or None when no session can be scored."""
    scores = [playstyle_score(item) for item in results]
    scores = [score for score in scores if score is not None]
    return min(scores) if scores else None


def best_playstyle_indexes(scores):
    """Return every index with the highest score; ties share the mark.

    A style with no scored session stays out. The mark ranks styles on the
    same logs, so a good average cannot hide a bad session.
    """
    values = [(index, score) for index, score in enumerate(scores) if score is not None]
    if not values:
        return []
    top = max(score for _index, score in values)
    return [index for index, score in values if score == top]


def playstyle_csv(rows):
    """Build the compared playstyle table as portable CSV text."""
    lines = ["playstyle,frames,still_pct,exceptions,invalid,free_ball_pct,min_score,best"]
    for row in rows:
        lines.append(",".join(_csv_cell(cell) for cell in row))
    return "\n".join(lines) + "\n"


LOG_DIR = _default_log_dir()
TILE = 36.0


def centre(box):
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)


def segment_hits_wall(p1, p2, wall, steps=14):
    x1, y1, x2, y2 = wall[0], wall[1], wall[2], wall[3]
    for i in range(1, steps):
        t = i / float(steps)
        x = p1[0] + (p2[0] - p1[0]) * t
        y = p1[1] + (p2[1] - p1[1]) * t
        if x1 <= x <= x2 and y1 <= y <= y2:
            return True
    return False


class _Clock(object):
    """Virtual engine clock: one frame is 1/60 s.

    The playstyle measures every cooldown (kick, dribble, super, gadget) with
    time.time(). Replaying at wall-clock speed compressed a whole match into a
    couple of real seconds, so the first super started a 1.2 s cooldown that
    swallowed the rest of the log and the replay under-reported every gated
    action. A virtual clock makes those timers behave like the real game."""

    def __init__(self, start=1000.0):
        self.t = start

    def time(self):
        return self.t

    def monotonic(self):
        return self.t

    def perf_counter(self):
        return self.t


def _closest(boxes, origin):
    best = (None, None)
    for box in boxes or ():
        p = centre(box)
        d = math.hypot(p[0] - origin[0], p[1] - origin[1]) / TILE
        if best[1] is None or d < best[1]:
            best = (p, d)
    return best


# These helpers never change between frames. Building them once keeps the
# replay loop from allocating the same lambdas sixty times a second.
STATIC_CONTEXT = {
    "true": True,
    "false": False,
    "null": None,
    "get_entity_pos": centre,
    "get_distance": lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]),
    "get_actual_player_box": lambda b: list(b),
    "is_there_enemy": lambda e: bool(e),
    "use_hypercharge": lambda *a, **k: None,
    "get_random_movement": lambda: (0.0, -75.0),
    "find_closest_enemy": lambda enemies_, pp, w, skill: _closest(enemies_, pp),
    "find_closest_teammate": lambda mates_, pp, w: _closest(mates_, pp),
    "is_there_poison_gas": lambda *a, **k: {"up": 0, "down": 0, "left": 0, "right": 0},
    "is_enemy_hittable": lambda pp, ep, w, skill: not any(
        segment_hits_wall(pp, ep, wall) for wall in w),
    "rotate_movement": lambda mv, ang: mv,
    "normalize_move": lambda x, y, r=100: (x, y),
    "point_at_tiles": lambda p, dx, dy: (p[0] + dx * TILE, p[1] - dy * TILE),
    "map_center_point": lambda: (640.0, 360.0),
    "nearest_bush": lambda p: (None, None),
    "find_bushes": lambda *a, **k: [],
    "find_closest_box": lambda *a, **k: (None, None),
    "power_cube_to_collect": lambda *a, **k: None,
    "teammate_indicator_point": lambda: None,
    "find_teammate_indicators": lambda: [],
    "is_in_brawlball_goal": lambda *a, **k: False,
    "tiles_between": lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1]) / TILE,
    "world_point": lambda p: p,
    "screen_point": lambda p: p,
    "can_escape_auto_aim": lambda *a, **k: True,
    "compute_enemy_movement": lambda *a, **k: (0.0, 0.0),
    "constrain_enemy_prediction": lambda *a, **k: (0.0, 0.0),
    "is_there_enemy_spawnable": lambda *a, **k: False,
    "find_closest_enemy_spawnable": lambda *a, **k: (None, None),
    "is_enemy_spawnable": lambda *a, **k: False,
    "save_screenshot": lambda *a, **k: None,
    "find_power_cubes": lambda *a, **k: [],
    "find_boxes": lambda *a, **k: [],
    "escape_poison_gas": lambda *a, **k: None,
    "poison_gas_info": lambda *a, **k: {},
    "predict_attack_launch": lambda *a, **k: (0.0, 0.0),
    "get_hittable_aim_point": lambda *a, **k: (0.0, 0.0),
}


def build_ctx(frame, persistent, shots, abilities=(0, 0)):
    det = frame.get("det")
    if det is None:
        det = {}
    elif not isinstance(det, dict):
        raise ValueError("det is not an object")
    player = (det.get("player") or [None])[0]
    if not player:
        return None
    if not (isinstance(player, (list, tuple)) and len(player) >= 4
            and all(isinstance(value, (int, float)) for value in player[:4])):
        raise ValueError("det.player is not a box")
    enemies = det.get("enemy") or []
    mates = det.get("teammate") or []
    walls = frame.get("walls") or []
    bushes = frame.get("bushes") or []
    balls = (frame.get("elements_view") or {}).get("ball") or []
    ball = balls[0].get("point") if balls else None
    player_pos = centre(player)

    raw_map = frame.get("map_position")
    if isinstance(raw_map, list) and len(raw_map) >= 2:
        map_col, map_row = raw_map[0], raw_map[1]
    elif isinstance(raw_map, dict):
        map_col, map_row = raw_map.get("col"), raw_map.get("row")
    else:
        map_col, map_row = None, None

    info = frame.get("_brawler_info") or {}

    def to_joystick(origin, goal):
        dx = goal[0] - origin[0]
        dy = goal[1] - origin[1]
        n = math.hypot(dx, dy)
        if n < TILE * 0.5:  # the engine stands still once it is on the goal
            return (0.0, 0.0)
        return (dx / n * 75.0, dy / n * 75.0)

    def path_blocked(box, move, walls_list, distance=None):
        if not walls_list:
            return False
        n = math.hypot(move[0], move[1])
        if n < 1:
            return False
        step = distance or TILE
        start = centre(box)
        end = (start[0] + move[0] / n * step, start[1] + move[1] / n * step)
        for wall in walls_list:
            if segment_hits_wall(start, end, wall):
                return True
        return False

    def kick_point():
        if ball is None:
            return None
        mine = math.hypot(player_pos[0] - ball[0], player_pos[1] - ball[1]) / TILE
        if mine > 1.2:
            return None
        for other in list(enemies) + list(mates):
            p = centre(other)
            if math.hypot(p[0] - ball[0], p[1] - ball[1]) / TILE < mine:
                return None
        return (ball[0], ball[1] - 8.0 * TILE)

    ctx = dict(STATIC_CONTEXT)
    ctx.update({
        "player_data": player,
        "enemy_data": enemies,
        "teammate_data": mates,
        "walls": walls,
        "bushes": bushes,
        "brawler": frame.get("_brawler") or "bull",
        "current_brawler": frame.get("_brawler") or "bull",
        "brawlers_info": {frame.get("_brawler") or "bull": info},
        "persistent_data": persistent,
        "is_gadget_ready": abilities[0],
        "is_hypercharge_ready": False,
        "is_super_ready": abilities[1],
        "TILE_SIZE": TILE,
        "JOYSTICK_RADIUS": 100,
        "width_ratio": 2.0 / 3.0,
        "height_ratio": 2.0 / 3.0,
        "debug": False,
        "last_movement": "",
        "last_movement_change_time": 0.0,
        "seconds_to_hold_attack_after_reaching_max": 0.0,
        "width": 1920,
        "height": 1080,
        "options": {},
        "get_brawler_range": lambda name: [
            float(info.get("safe_range") or 200.0) / 60.0,
            float(info.get("attack_range") or 340.0) / 60.0,
            float(info.get("super_range") or 500.0) / 60.0,
        ],
        "attack": lambda *a, **k: shots.__setitem__(0, shots[0] + 1),
        "use_super": lambda *a, **k: shots.__setitem__(1, shots[1] + 1),
        "use_gadget": lambda *a, **k: shots.__setitem__(2, shots[2] + 1),
        "must_brawler_hold_attack": lambda *a, **k: (info.get("hold_attack") or 0) > 0,
        "is_path_blocked": path_blocked,
        "move_towards": lambda goal, start=None, **k: to_joystick(player_pos, goal),
        "find_path": lambda *a, **k: [player_pos, (player_pos[0], player_pos[1] - 50.0)],
        "screen_to_joystick": to_joystick,
        "map_position": lambda: {"col": map_col, "row": map_row, "map_size": None},
        "find_ball": lambda: ball,
        "ball_kick_point": kick_point,
        "is_in_bush": lambda p: any(w[0] <= p[0] <= w[2] and w[1] <= p[1] <= w[3] for w in bushes),
        "future_position": lambda *a, **k: player_pos,
        "calculate_intercept_point": lambda *a, **k: ball or player_pos,
    })
    return ctx, player_pos, ball, enemies, mates


def replay(path, code, info_by_brawler):
    brawler = "bull"
    persistent = {}
    frames = still = exceptions = invalid = 0
    malformed = 0
    first_bad = None
    chased = chased_total = 0
    reasons = {"carrying": 0, "near_ball": 0, "enemy_pressure": 0, "rival_closer": 0,
               "keeper": 0, "other": 0}
    samples = []
    shots = [0, 0, 0]  # attacks, supers, gadgets
    errs = []
    idx = 0
    clock = _Clock()
    # Realistic charge model: after a use the ability is gone for a while,
    # like a real recharge. "Ready 35% of frames" fired every 1.2 s and said
    # nothing about whether the bot uses the window when it opens.
    SUPER_RECHARGE = 22.0
    GADGET_RECHARGE = 40.0
    super_free_at = gadget_free_at = 0.0
    super_ready_since = gadget_ready_since = None
    super_wait = [0.0, 0]
    gadget_wait = [0.0, 0]
    with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as fh:
        for line_no, line in enumerate(fh, 1):
            try:
                o = json.loads(line)
            except Exception:
                malformed += 1
                if first_bad is None:
                    first_bad = "line %d: %s" % (line_no, (line.strip() or "<blank>")[:120])
                continue
            if not isinstance(o, dict):
                malformed += 1
                if first_bad is None:
                    first_bad = "line %d: %s" % (line_no, line.strip()[:120])
                continue
            if "det" not in o or o.get("state") != "match":
                continue
            try:
                validate_frame(o, line_no)
            except MatchLogError as exc:
                malformed += 1
                if first_bad is None:
                    first_bad = str(exc)
                continue
            raw_brawler = o.get("_brawler")
            if raw_brawler is not None and not isinstance(raw_brawler, str):
                malformed += 1
                if first_bad is None:
                    first_bad = "line %d: _brawler is not text" % line_no
                continue
            brawler = raw_brawler or brawler
            o["_brawler"] = brawler
            o["_brawler_info"] = info_by_brawler.get(brawler) or {}
            idx += 1
            abilities = (clock.t >= gadget_free_at, clock.t >= super_free_at)
            if abilities[1] and super_ready_since is None:
                super_ready_since = clock.t
            if abilities[0] and gadget_ready_since is None:
                gadget_ready_since = clock.t
            try:
                built = build_ctx(o, persistent, shots, abilities)
            except (TypeError, ValueError, IndexError, KeyError) as exc:
                malformed += 1
                if first_bad is None:
                    first_bad = "line %d: %s" % (line_no, exc)
                continue
            if built is None:
                continue
            clock.t += 1.0 / 60.0
            built[0]["time"] = clock
            ctx, player_pos, ball, enemies, mates = built
            frames += 1
            g = dict(check_env.SAFE_GLOBALS)
            g.update(ctx)
            g["__builtins__"] = {}
            before = list(shots)
            try:
                exec(code, g)
            except Exception as exc:
                exceptions += 1
                if len(errs) < 5:
                    errs.append("%s: %s" % (type(exc).__name__, exc))
                continue
            if shots[1] != before[1]:
                if super_ready_since is not None:
                    super_wait[0] += clock.t - super_ready_since
                    super_wait[1] += 1
                super_ready_since = None
                super_free_at = clock.t + SUPER_RECHARGE
            if shots[2] != before[2]:
                if gadget_ready_since is not None:
                    gadget_wait[0] += clock.t - gadget_ready_since
                    gadget_wait[1] += 1
                gadget_ready_since = None
                gadget_free_at = clock.t + GADGET_RECHARGE
            mv = g.get("movement")
            if not (isinstance(mv, (tuple, list)) and len(mv) == 2
                    and all(isinstance(value, (int, float)) for value in mv)):
                invalid += 1
                continue
            if abs(mv[0]) < 1.0 and abs(mv[1]) < 1.0:
                still += 1
                continue
            # Does it go for a free ball that is not within reach?
            if ball is None:
                continue
            gap = math.hypot(ball[0] - player_pos[0], ball[1] - player_pos[1]) / TILE
            if gap <= 1.2:
                reasons["carrying"] += 1
                continue
            others = list(enemies) + list(mates)
            near = False
            rival_closer = False
            for other in others:
                p = centre(other)
                d_other = math.hypot(p[0] - ball[0], p[1] - ball[1]) / TILE
                if d_other < 1.6:
                    near = True
                    break
                if other in enemies and d_other < gap:
                    rival_closer = True
            if near:
                # Someone else is on the ball: not our carry. Labelling this
                # "carrying" inflated the bucket and hid the frames that were
                # really undecided.
                reasons["near_ball"] += 1
                continue
            if gap <= 3.0:
                continue
            chased_total += 1
            deepest = (not mates) or all(centre(m)[1] <= player_pos[1] + 1.5 * TILE for m in mates)
            label = None
            if rival_closer:
                label = "rival_closer"
            elif enemies and min(math.hypot(centre(e)[0] - player_pos[0],
                                            centre(e)[1] - player_pos[1]) / TILE for e in enemies) <= 5.7:
                label = "enemy_pressure"
            elif deepest:
                label = "keeper"
            dx, dy = ball[0] - player_pos[0], ball[1] - player_pos[1]
            n1 = math.hypot(mv[0], mv[1])
            n2 = math.hypot(dx, dy)
            if n1 > 1 and n2 > 1:
                cos = (mv[0] * dx + mv[1] * dy) / (n1 * n2)
                if cos > 0.5:
                    chased += 1
                elif label is None:
                    reasons["other"] += 1
                    if len(samples) < 4:
                        samples.append({
                            "gap": round(gap),
                            "mv": (round(mv[0]), round(mv[1])),
                            "ball_dx": round(dx), "ball_dy": round(dy),
                            "enemies": len(enemies), "mates": len(mates),
                            "deepest": deepest, "still": abs(mv[0]) < 1 and abs(mv[1]) < 1,
                        })
                if label is not None:
                    reasons[label] += 1
    return {
        "brawler": brawler,
        "frames": frames,
        "still": still,
        "invalid": invalid,
        "exceptions": exceptions,
        "malformed": malformed,
        "first_bad": first_bad,
        "chased": chased,
        "chased_total": chased_total,
        "reasons": reasons,
        "samples": samples,
        "shots": shots[0],
        "supers": shots[1],
        "gadgets": shots[2],
        "super_wait": super_wait[0],
        "super_n": super_wait[1],
        "gadget_wait": gadget_wait[0],
        "gadget_n": gadget_wait[1],
        "errs": errs,
    }


def build_parser():
    parser = argparse.ArgumentParser(
        description="Replay Pyla match logs through ball_hawk.pyla and report its decisions.",
    )
    parser.add_argument(
        "count",
        nargs="?",
        type=int,
        default=6,
        help="Number of most recent logs to use (default: 6).",
    )
    parser.add_argument(
        "--list",
        dest="paths",
        metavar="PATH",
        help="Comma-separated log paths; keeps a before/after run on the same matches.",
    )
    parser.add_argument(
        "--validate",
        metavar="PATH",
        help="Check one match log and print its frame count.",
    )
    parser.add_argument(
        "--playstyles",
        metavar="PATH[,PATH]",
        help="Compare playstyle files on the same logs and print one summary row per style.",
    )
    parser.add_argument(
        "--playstyles-csv",
        metavar="PATH",
        help="Write the playstyle comparison to a CSV file. Use it with --playstyles.",
    )
    parser.add_argument(
        "--playstyles-chart",
        metavar="PATH",
        help="Write the worst-session chart to an HTML file. Use it with --playstyles.",
    )
    return parser


def main(argv):
    parser = build_parser()
    try:
        args = parser.parse_args(argv[1:])
    except SystemExit as exc:
        return int(exc.code or 0)
    if args.validate is not None:
        try:
            frames = parse_log(args.validate)
        except MatchLogError as error:
            print(str(error), file=sys.stderr)
            return 2
        print("log OK: %d match frames" % len(frames))
        return 0
    if args.playstyles_csv and not args.playstyles:
        print("error: --playstyles-csv needs --playstyles", file=sys.stderr)
        return 2
    if args.playstyles_chart and not args.playstyles:
        print("error: --playstyles-chart needs --playstyles", file=sys.stderr)
        return 2
    count = args.count
    # With --list the positional count selects nothing: the list is the whole
    # input. Rejecting 0 there blocked a valid run on an argument it ignores.
    if args.paths is None and count < 1:
        parser.error("count must be at least 1")
    here = HERE
    try:
        with open(os.path.join(here, "ball_hawk.pyla"), encoding="utf-8") as fh:
            fh.readline()
            body = fh.read()
        code = compile(body, "<ball_hawk>", "exec")
    except (OSError, UnicodeDecodeError, SyntaxError) as error:
        print("cannot read ball_hawk.pyla: %s" % error, file=sys.stderr)
        return 2

    info_by_brawler = {}
    for candidate in (
        os.path.join(here, "..", "..", "cfg", "brawlers_info.json"),
        "C:/Games/jsjsjsjs/brawl stars/pyla-stable-v1.1/cfgs_and_internal/cfg/brawlers_info.json",
    ):
        try:
            with open(candidate, encoding="utf-8") as fh:
                info_by_brawler = json.load(fh)
            break
        except Exception:
            continue

    if args.paths is not None:
        # Fixed list, so a before/after comparison runs on the same matches.
        files = []
        for p in (part.strip() for part in args.paths.split(",")):
            if p and p not in files:
                files.append(p)
        problems = False
        for p in files:
            if os.path.isdir(p):
                print(
                    "not a file: %s (pass the .jsonl.gz files inside the folder, not the folder)" % p,
                    file=sys.stderr,
                )
                problems = True
            elif not os.path.isfile(p):
                print("missing log: %s (check the path after --list)" % p, file=sys.stderr)
                problems = True
        if problems:
            return 2
        if not files:
            print("error: --list needs at least one comma-separated log path", file=sys.stderr)
            return 2
    else:
        files = sorted(glob.glob(os.path.join(LOG_DIR, "*.jsonl.gz")), key=os.path.getmtime)[-count:]
    if not files:
        print(
            "no match logs found in %s; set PYLA_MATCH_LOGS to the folder that contains *.jsonl.gz" % LOG_DIR,
            file=sys.stderr,
        )
        return 1

    if args.playstyles:
        style_paths = [part.strip() for part in args.playstyles.split(",") if part.strip()]
        if not style_paths:
            print("error: --playstyles needs at least one .pyla path", file=sys.stderr)
            return 2
        styles = []
        for style_path in style_paths:
            try:
                with open(style_path, encoding="utf-8") as fh:
                    fh.readline()
                    styles.append((os.path.basename(style_path), compile(fh.read(), style_path, "exec")))
            except (OSError, UnicodeDecodeError, SyntaxError) as error:
                print("cannot read %s: %s" % (style_path, error), file=sys.stderr)
                return 2
        failed = False
        rows = []
        trends = []
        scores_by_style = []
        for label, style_code in styles:
            sums = {"frames": 0, "still": 0, "exceptions": 0, "invalid": 0, "chased": 0, "chased_total": 0}
            sessions = []
            for path in files:
                try:
                    result = replay(path, style_code, info_by_brawler)
                except (OSError, EOFError, gzip.BadGzipFile) as error:
                    print("cannot read %s: %s" % (path, error), file=sys.stderr)
                    failed = True
                    continue
                for key in sums:
                    sums[key] += result[key]
                sessions.append(result)
                if result["frames"] == 0:
                    failed = True
            chase = ("%.0f%%" % (100.0 * sums["chased"] / sums["chased_total"])
                     if sums["chased_total"] else "-")
            still_pct = round(100.0 * sums["still"] / max(1, sums["frames"]))
            worst = minimum_score(sessions)
            rows.append((label[:28], sums["frames"], still_pct,
                         sums["exceptions"], sums["invalid"], chase,
                         "" if worst is None else worst))
            trend = session_trend(sessions)
            trends.append((label[:28], trend, session_trend_reason(sessions)))
            scores_by_style.append([playstyle_score(item) for item in sessions])
        best = set(best_playstyle_indexes([row[6] if row[6] != "" else None for row in rows]))
        rows = [row + ("yes" if index in best else "",)
                for index, row in enumerate(rows)]
        print("PLAYSTYLE MATCH SUMMARY")
        print("%-28s %7s %7s %6s %6s %9s %8s %4s" % (
            "playstyle", "frames", "still", "exc", "invalid", "free ball", "min", "best"))
        for index, row in enumerate(rows):
            print("%-28s %7d %6d%% %6d %6d %9s %8s %4s" % (
                row[0], row[1], row[2], row[3], row[4], row[5],
                "-" if row[6] == "" else "%.0f%%" % row[6],
                "yes" if index in best else ""))
        print("best: highest worst-session score on the same logs; ties share the mark")
        for label, trend, reason in trends:
            if trend is None:
                print("%-28s no trend: %s" % (label, reason))
        if any(trend is not None for _label, trend, _reason in trends):
            print("SESSION TREND (older half -> newer half)")
            for label, trend, _reason in trends:
                if trend is None:
                    continue
                print("%-28s %6.1f%% -> %6.1f%%  %+.1f  %s" % (
                    label, trend["older"], trend["newer"], trend["delta"], trend["metric"]))
        if args.playstyles_csv:
            try:
                with open(args.playstyles_csv, "w", encoding="utf-8", newline="") as handle:
                    handle.write(playstyle_csv(rows))
            except OSError as error:
                print("cannot write %s: %s" % (args.playstyles_csv, error), file=sys.stderr)
                return 2
            print("csv: %s" % args.playstyles_csv)
        if args.playstyles_chart:
            chart_rows = [(row[0], row[6] if row[6] != "" else None, row[7] == "yes",
                           scores_by_style[index])
                          for index, row in enumerate(rows)]
            try:
                playstyle_chart.write(args.playstyles_chart, chart_rows)
            except OSError as error:
                print("cannot write %s: %s" % (args.playstyles_chart, error), file=sys.stderr)
                return 2
            print("chart: %s" % args.playstyles_chart)
        print("RESULT: %s" % ("FAIL" if failed else "PASS"))
        return 1 if failed else 0

    print("BALL HAWK / log replay")
    print("logs        %d" % len(files))
    print("-" * 72)
    print("%-34s %7s %7s %6s %8s %10s" % ("log", "frames", "still", "exc", "invalid", "free ball"))
    total = {"frames": 0, "still": 0, "invalid": 0, "exceptions": 0, "chased": 0, "chased_total": 0,
             "shots": 0, "supers": 0, "gadgets": 0, "super_wait": 0.0, "super_n": 0,
             "gadget_wait": 0.0, "gadget_n": 0}
    total_reasons = {}
    all_errs = []
    last = None
    failed = False
    for path in files:
        try:
            r = replay(path, code, info_by_brawler)
        except (OSError, EOFError, gzip.BadGzipFile) as exc:
            print("cannot read %s: %s (not a valid gzip JSONL log)" % (path, exc), file=sys.stderr)
            failed = True
            continue
        last = r
        for k in total:
            total[k] += r[k]
        for k, v in r["reasons"].items():
            total_reasons[k] = total_reasons.get(k, 0) + v
        all_errs.extend(r["errs"])
        if r["frames"] == 0:
            detail = r["first_bad"] or "no match-state lines"
            print("no match frames in %s (%s); the log has no match-state lines" % (path, detail), file=sys.stderr)
            failed = True
        if r["malformed"]:
            print("warning: %d malformed line(s) in %s; first at %s" % (
                r["malformed"], path, r["first_bad"]), file=sys.stderr)
        if r["invalid"]:
            print("warning: %d frame(s) in %s returned no numeric movement pair" % (
                r["invalid"], path), file=sys.stderr)
            failed = True
        chase = "%.0f%%" % (100.0 * r["chased"] / r["chased_total"]) if r["chased_total"] else "-"
        print("%-34s %7d %6d%% %6d %8d %10s" % (
            os.path.basename(path)[:34], r["frames"],
            round(100.0 * r["still"] / max(1, r["frames"])), r["exceptions"],
            r["invalid"], chase))

    print("-" * 72)
    chased = ("%d%% (%d cases)" % (round(100.0 * total["chased"] / total["chased_total"]), total["chased_total"])
              if total["chased_total"] else "- (0 cases)")
    print("total       %d frames" % total["frames"])
    print("still       %d%%" % round(100.0 * total["still"] / max(1, total["frames"])))
    print("exceptions  %d" % total["exceptions"])
    print("invalid     %d" % total["invalid"])
    print("free ball   %s" % chased)
    super_wait = "%d s" % round(total["super_wait"] / total["super_n"]) if total["super_n"] else "-"
    gadget_wait = "%d s" % round(total["gadget_wait"] / total["gadget_n"]) if total["gadget_n"] else "-"
    print("attacks     %d | supers %d (mean wait %s) | gadgets %d (%s)" % (
        total["shots"], total["supers"], super_wait, total["gadgets"], gadget_wait))
    print("-" * 72)
    print("with a free ball farther than 3 tiles, what it was doing:")
    reasons = [(k, n) for k, n in total_reasons.items() if n]
    if reasons:
        peak = max(n for _, n in reasons)
        for k, n in sorted(reasons, key=lambda item: -item[1]):
            width = max(1, round(28.0 * n / peak))
            print("  %-16s %5d  %s" % (k, n, "#" * width))
    else:
        print("  no free-ball samples")
    for r in (last["samples"] if last else []):
        print("  other sample:", r)
    for e in all_errs[:5]:
        print("  error:", e)
    print("RESULT: %s" % ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
