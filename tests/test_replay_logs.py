"""Exit codes for a replay that cannot produce a measurement."""

import contextlib
import gzip
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import replay_logs  # noqa: E402


class ReplayExitTest(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = replay_logs.main(["replay_logs.py"] + argv)
        return code, out.getvalue(), err.getvalue()

    def test_help_exits_zero_and_shows_the_flags(self):
        code, out, _err = self.run_main(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)
        self.assertIn("--list", out)

    def test_an_unknown_flag_exits_two(self):
        code, _out, err = self.run_main(["--not-a-flag"])
        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", err)

    def test_a_missing_list_path_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "missing.jsonl.gz")
            code, _out, err = self.run_main(["--list", missing])
        self.assertEqual(code, 2)
        self.assertIn("missing log", err)

    def test_an_unreadable_log_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "corrupt.jsonl.gz")
            with open(path, "wb") as handle:
                handle.write(b"not a gzip stream")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("cannot read", err)

    def test_a_json_null_line_is_malformed_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "null.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write("null\n")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("no match frames", err)
        self.assertIn("malformed", err)
        self.assertNotIn("Traceback", err)

    def test_a_non_text_brawler_is_malformed_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad-brawler.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write(json.dumps({"det": {"players": []},
                                         "state": "match",
                                         "_brawler": ["bull"]}) + "\n")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("malformed", err)
        self.assertNotIn("Traceback", err)

    def test_a_malformed_player_box_is_malformed_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad-player.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write(json.dumps({"det": {"player": [1]},
                                         "state": "match"}) + "\n")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("malformed", err)
        self.assertIn("det.player", err)
        self.assertNotIn("Traceback", err)

    def test_a_missing_or_non_numeric_movement_is_invalid_not_skipped(self):
        for body in ("movement = None\n", "movement = ('fast', 2)\n"):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "valid.jsonl.gz")
                with gzip.open(path, "wt", encoding="utf-8") as handle:
                    handle.write(json.dumps({
                        "det": {"player": [[0, 0, 10, 10]]},
                        "state": "match", "walls": [],
                        "elements_view": {"ball": []},
                    }) + "\n")
                result = replay_logs.replay(path, compile(body, "<test>", "exec"), {})
            self.assertEqual(result["frames"], 1)
            self.assertEqual(result["invalid"], 1)
            self.assertEqual(result["exceptions"], 0)

    def test_a_log_with_no_match_frames_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "empty-state.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write("{}\n")
            code, _out, err = self.run_main(["--list", path])
        self.assertEqual(code, 1)
        self.assertIn("no match frames", err)


class PlaystyleSummaryTest(unittest.TestCase):
    def test_the_same_logs_get_one_summary_row_per_playstyle(self):
        sample = os.path.join(ROOT, "tests", "fixtures", "sample-match-complete.jsonl")
        with tempfile.TemporaryDirectory() as tmp:
            log = os.path.join(tmp, "one.jsonl.gz")
            with open(sample, encoding="utf-8") as src, gzip.open(log, "wt", encoding="utf-8") as dst:
                dst.write(src.read())
            move = os.path.join(tmp, "move.pyla")
            still = os.path.join(tmp, "still.pyla")
            with open(move, "w", encoding="utf-8") as fh:
                fh.write('{"name": "move"}\nmovement = (1, 0)\n')
            with open(still, "w", encoding="utf-8") as fh:
                fh.write('{"name": "still"}\nmovement = (0, 0)\n')
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = replay_logs.main([
                    "replay_logs.py", "--list", log,
                    "--playstyles", move + "," + still,
                ])
        text = out.getvalue()
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("PLAYSTYLE MATCH SUMMARY", text)
        self.assertIn("move.pyla", text)
        self.assertIn("still.pyla", text)
        self.assertRegex(text, r"move\.pyla.*100%.*yes")
        self.assertRegex(text, r"still\.pyla.*0%")
        self.assertIn("best: highest worst-session score", text)
        self.assertIn("RESULT: PASS", text)


class PlaystyleSessionTrendTest(unittest.TestCase):
    def test_one_session_has_no_trend(self):
        self.assertIsNone(replay_logs.session_trend([{"chased": 1, "chased_total": 2}]))

    def test_the_newer_half_is_compared_with_the_older_half(self):
        trend = replay_logs.session_trend([
            {"chased": 1, "chased_total": 4},
            {"chased": 1, "chased_total": 4},
            {"chased": 3, "chased_total": 4},
            {"chased": 4, "chased_total": 4},
        ])
        self.assertAlmostEqual(trend["older"], 25.0)
        self.assertAlmostEqual(trend["newer"], 87.5)
        self.assertAlmostEqual(trend["delta"], 62.5)
        self.assertEqual(trend["metric"], "free ball")

    def test_still_frames_are_the_fallback_without_a_free_ball(self):
        trend = replay_logs.session_trend([
            {"frames": 10, "still": 5},
            {"frames": 10, "still": 1},
        ])
        self.assertAlmostEqual(trend["older"], 50.0)
        self.assertAlmostEqual(trend["newer"], 10.0)
        self.assertEqual(trend["metric"], "still frames")

    def test_a_half_without_a_chase_has_no_trend(self):
        self.assertIsNone(replay_logs.session_trend([
            {"chased": 0, "chased_total": 0},
            {"chased": 1, "chased_total": 2},
        ]))


class PlaystyleTrendReasonTest(unittest.TestCase):
    def test_a_single_session_says_why_there_is_no_trend(self):
        self.assertEqual(
            replay_logs.session_trend_reason([{"frames": 1}]),
            "needs at least two sessions",
        )

    def test_a_missing_metric_says_what_is_needed(self):
        self.assertEqual(
            replay_logs.session_trend_reason([
                {"chased": 0, "chased_total": 0, "frames": 0},
                {"chased": 1, "chased_total": 2, "frames": 0},
            ]),
            "needs free-ball or frame totals",
        )


class PlaystyleScoreTest(unittest.TestCase):
    def test_a_full_chase_scores_one_hundred(self):
        score = replay_logs.playstyle_score({
            "frames": 10, "chased": 4, "chased_total": 4,
            "exceptions": 0, "invalid": 0,
        })
        self.assertEqual(score, 100.0)

    def test_errors_and_invalid_moves_reduce_the_score(self):
        score = replay_logs.playstyle_score({
            "frames": 10, "still": 2, "chased": 2, "chased_total": 4,
            "exceptions": 1, "invalid": 1,
        })
        self.assertEqual(score, 30.0)

    def test_a_session_without_frames_has_no_score(self):
        self.assertIsNone(replay_logs.playstyle_score({"frames": 0}))

    def test_the_minimum_is_the_worst_session(self):
        results = [
            {"frames": 4, "chased": 4, "chased_total": 4},
            {"frames": 4, "chased": 1, "chased_total": 4},
            {"frames": 4, "chased": 3, "chased_total": 4},
        ]
        self.assertEqual(replay_logs.minimum_score(results), 25.0)

    def test_no_measurable_session_has_no_minimum(self):
        self.assertIsNone(replay_logs.minimum_score([{"frames": 0}]))


class PlaystyleBestTest(unittest.TestCase):
    def test_the_highest_worst_session_gets_the_mark(self):
        self.assertEqual(replay_logs.best_playstyle_indexes([50.0, 75.0, 60.0]), [1])

    def test_a_tie_shares_the_mark(self):
        self.assertEqual(replay_logs.best_playstyle_indexes([75.0, 75.0, 20.0]), [0, 1])

    def test_a_style_without_a_score_has_no_mark(self):
        self.assertEqual(replay_logs.best_playstyle_indexes([None, None]), [])

    def test_an_unscored_style_does_not_hide_a_scored_one(self):
        self.assertEqual(replay_logs.best_playstyle_indexes([None, 40.0]), [1])


class PlaystyleCsvTest(unittest.TestCase):
    def test_the_csv_starts_with_the_header_and_has_no_rows_for_empty_input(self):
        text = replay_logs.playstyle_csv([])
        self.assertEqual(
            text,
            "playstyle,frames,still_pct,exceptions,invalid,free_ball_pct,min_score,best\n",
        )

    def test_a_name_with_a_comma_and_quotes_stays_one_cell(self):
        text = replay_logs.playstyle_csv([('a,"b".pyla', 10, 20, 0, 0, "50%", 50.0, "yes")])
        self.assertIn('"a,""b"".pyla",10,20,0,0,50%,50.0,yes', text)

    def test_the_cli_writes_the_compared_summary_to_a_csv_file(self):
        sample = os.path.join(ROOT, "tests", "fixtures", "sample-match-complete.jsonl")
        with tempfile.TemporaryDirectory() as tmp:
            log = os.path.join(tmp, "one.jsonl.gz")
            with open(sample, encoding="utf-8") as src, gzip.open(log, "wt", encoding="utf-8") as dst:
                dst.write(src.read())
            move = os.path.join(tmp, "move.pyla")
            with open(move, "w", encoding="utf-8") as fh:
                fh.write('{"name": "move"}\nmovement = (1, 0)\n')
            out_csv = os.path.join(tmp, "styles.csv")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = replay_logs.main([
                    "replay_logs.py", "--list", log,
                    "--playstyles", move, "--playstyles-csv", out_csv,
                ])
            with open(out_csv, encoding="utf-8") as fh:
                text = fh.read()
        self.assertEqual(code, 0, err.getvalue())
        self.assertTrue(text.startswith("playstyle,frames,still_pct,exceptions,invalid,free_ball_pct,min_score,best\n"))
        self.assertIn("move.pyla,", text)
        self.assertIn(",yes\n", text)
        self.assertIn("csv: " + out_csv, out.getvalue())


if __name__ == "__main__":
    unittest.main()


class DuplicateListPathTest(unittest.TestCase):
    def test_a_repeated_log_is_measured_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "one.jsonl.gz")
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write(json.dumps({"det": {"players": []},
                                         "state": "match"}) + "\n")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                replay_logs.main(["replay_logs.py", "--list", path + "," + path])
        self.assertIn("logs        1", out.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
