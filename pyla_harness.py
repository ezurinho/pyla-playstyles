"""Run the ball_hawk checks, fuzzer and log replay from one command."""

import argparse
import sys

import check_env
import fuzz_env
import replay_logs

VERSION = "0.1.34"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pyla-harness",
        description="Check, fuzz or replay ball_hawk.pyla without installing Python.",
        epilog="made by ezur",
    )
    parser.add_argument("--version", action="version", version="pyla-harness " + VERSION)
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="Run the 29 named engine scenarios.")
    check.add_argument(
        "playstyle",
        nargs="?",
        help="Playstyle file to check; defaults to the bundled ball_hawk.pyla.",
    )
    check.add_argument(
        "--chart",
        metavar="PATH",
        default=None,
        help="write the flat movement chart here",
    )

    fuzz = commands.add_parser("fuzz", help="Run random hostile match states.")
    fuzz.add_argument("iterations", nargs="?", type=int, default=400)
    fuzz.add_argument("--seed", type=int, default=1000)

    replay = commands.add_parser("replay", help="Replay local Pyla match logs.")
    replay.add_argument("count", nargs="?", type=int, default=6)
    replay.add_argument("--list", dest="paths", help="Comma-separated log paths.")
    replay.add_argument("--playstyles", dest="playstyles", help="Compare these playstyle files on the same logs.")
    replay.add_argument("--playstyles-csv", dest="playstyles_csv", help="Write the playstyle comparison to this CSV file.")
    replay.add_argument("--playstyles-chart", dest="playstyles_chart", help="Write the worst-session chart to this HTML file.")
    validate = commands.add_parser("validate", help="Check one match log.")
    validate.add_argument("path", help="Plain or gzip JSONL match log.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "check":
        argv = [] if args.playstyle is None else [args.playstyle]
        if args.chart is not None:
            argv += ["--chart", args.chart]
        return check_env.main(argv)
    if args.command == "fuzz":
        return fuzz_env.main([str(args.iterations), "--seed", str(args.seed)])
    if args.command == "validate":
        return replay_logs.main(["replay_logs.py", "--validate", args.path])
    replay_argv = ["replay_logs.py", str(args.count)]
    # An empty --list is still a list: pass it through so replay_logs.py
    # says what is wrong instead of falling back to the default folder.
    if args.paths is not None:
        replay_argv += ["--list", args.paths]
    if args.playstyles is not None:
        replay_argv += ["--playstyles", args.playstyles]
    if args.playstyles_csv is not None:
        replay_argv += ["--playstyles-csv", args.playstyles_csv]
    if args.playstyles_chart is not None:
        replay_argv += ["--playstyles-chart", args.playstyles_chart]
    return replay_logs.main(replay_argv)


if __name__ == "__main__":
    sys.exit(main())
