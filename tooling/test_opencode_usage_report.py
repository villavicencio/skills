#!/usr/bin/env python3
"""Tests for tooling/opencode_usage_report.py on a synthetic fixture (VIL-1366).

Stdlib only, no network. Each test builds a temporary SQLite database from
tooling/opencode_usage_fixture.sql, whose rows are made up.

    python3 tooling/test_opencode_usage_report.py
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import opencode_usage_report as report  # noqa: E402

FIXTURE = HERE / "opencode_usage_fixture.sql"
SCRIPT = HERE / "opencode_usage_report.py"

FIVE_HOURS = ["--tz", "America/Los_Angeles", "--start", "2030-01-15T09:00", "--length", "5h"]
SIX_HOURS = ["--tz", "America/Los_Angeles", "--start", "2030-01-15T09:00", "--end", "2030-01-15T15:00"]
START_MS, FIVE_END_MS, SIX_END_MS = 1894726800000, 1894744800000, 1894748400000

SENTINELS = (
    "SENTINEL",  # the prefix of each planted title, path, prompt, response, tool output and credential
    "ses-",
    "msg-",
    "cred-",
    "acct-",
    "synthetic/",
    "example.invalid",
    "please do the synthetic thing",
    "synthetic provider error",
    "999999",
    "77777",
    "model-z",
    "synthetic-other",
)


def metrics(turns, no_record, fresh, cache, output):
    return {
        "turns": turns,
        "turns_without_counters": no_record,
        "fresh_input": fresh,
        "cache_read": cache,
        "output": output,
    }


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "copy" / "opencode.db"
        self.db.parent.mkdir()
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(FIXTURE.read_text())
        con.commit()
        con.close()

    def mutate(self, sql: str) -> None:
        con = sqlite3.connect(self.db)
        con.executescript(sql)
        con.commit()
        con.close()

    def run_cli(self, *args: str):
        return self.run_cli_with_db(self.db, *args)

    def run_cli_with_db(self, db: Path, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = report.main(["--db", str(db), *args])
        return code, out.getvalue(), err.getvalue()

    def report_json(self, *args: str) -> dict:
        code, out, err = self.run_cli(*args, "--format", "json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def assert_fails(self, args, *needles: str) -> None:
        code, out, err = self.run_cli(*args)
        self.assertEqual(code, 2, f"expected a visible failure, got exit {code}: {out}{err}")
        self.assertEqual(out, "", "a failed run must print no report")
        for needle in needles:
            self.assertIn(needle, err)


class WindowTests(FixtureCase):
    def test_five_hour_window_with_both_boundaries(self):
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["window"]["start"], "2030-01-15T09:00:00-08:00")
        self.assertEqual(r["window"]["end"], "2030-01-15T14:00:00-08:00")
        self.assertEqual(r["window"]["start_utc"], "2030-01-15T17:00:00+00:00")
        self.assertEqual(r["window"]["timezone"], "America/Los_Angeles")
        self.assertEqual(r["window"]["length_seconds"], 18000)
        # T1 (at the start) and T8 (1 ms before the end) are in; T9 (at the end),
        # T12 (1 ms before the start), T11, T13 and the user row are out.
        self.assertEqual(r["total"], metrics(8, 0, 1260, 19600, 126))
        self.assertEqual(len(r["chats"]), 7)
        self.assertEqual(r["chats"][1], {"label": "chat-02", "cohort": "ordinary", **metrics(2, 0, 300, 6000, 30)})

    def test_six_hour_window_with_both_boundaries(self):
        r = self.report_json(*SIX_HOURS)
        self.assertEqual(r["window"]["end_utc"], "2030-01-15T23:00:00+00:00")
        self.assertEqual(r["window"]["length_seconds"], 21600)
        # Adds T9 (at the five-hour end) and the errored T10; T11 (at the end) stays out.
        self.assertEqual(r["total"], metrics(10, 1, 1350, 28600, 135))
        self.assertEqual(r["chats"][0], {"label": "chat-01", "cohort": "ordinary", **metrics(3, 0, 390, 15000, 39)})

    def test_window_is_the_same_instant_in_any_timezone(self):
        local = self.report_json(*FIVE_HOURS)
        utc = self.report_json("--tz", "UTC", "--start", "2030-01-15T17:00", "--end", "2030-01-15T22:00")
        offset = self.report_json("--tz", "Asia/Tokyo", "--start", "2030-01-15T09:00-08:00", "--length", "300m")
        for other in (utc, offset):
            self.assertEqual(other["total"], local["total"])
            self.assertEqual(other["chats"], local["chats"])
            self.assertEqual(other["window"]["start_utc"], local["window"]["start_utc"])
            self.assertEqual(other["window"]["end_utc"], local["window"]["end_utc"])
        self.assertEqual(offset["window"]["start"], "2030-01-16T02:00:00+09:00")

    def test_length_is_elapsed_time_across_a_clock_change(self):
        # 2030-03-10 is a spring-forward day in Los Angeles: 5h after 00:00 PST is 06:00 PDT.
        r = self.report_json("--tz", "America/Los_Angeles", "--start", "2030-03-10T00:00", "--length", "5h")
        self.assertEqual(r["window"]["end"], "2030-03-10T06:00:00-07:00")
        self.assertEqual(r["window"]["length_seconds"], 18000)
        r = self.report_json("--tz", "America/Los_Angeles", "--start", "2030-03-10T00:00", "--end", "2030-03-10T06:00")
        self.assertEqual(r["window"]["length_seconds"], 18000)

    def test_window_across_a_fall_back_hour(self):
        # 2030-11-03: 01:30 PDT is followed an hour later by 01:30 PST.
        r = self.report_json("--tz", "America/Los_Angeles", "--start", "2030-11-03T01:30-07:00", "--length", "1h")
        self.assertEqual(r["window"]["end"], "2030-11-03T01:30:00-08:00")
        self.assertEqual(r["window"]["length_seconds"], 3600)
        r = self.report_json("--tz", "America/Los_Angeles", "--start", "2030-11-03T00:30", "--end", "2030-11-03T01:30-08:00")
        self.assertEqual(r["window"]["length_seconds"], 7200)

    def test_zero_padded_long_length_is_a_report_error(self):
        # 5,000 zeros then 5: a traceback here would mean int() ran on the raw digits.
        with self.assertRaises(report.ReportError):
            report.parse_length("0" * 5000 + "5h")
        self.assertEqual(report.parse_length("0000005h"), report.parse_length("5h"))

    def test_length_allows_unicode_whitespace(self):
        r = self.report_json("--tz", "UTC", "--start", "2030-01-15T17:00", "--length", "5h" + chr(0x00A0))
        self.assertEqual(r["window"]["length_seconds"], 18000)
        self.assertEqual(r["total"], metrics(8, 0, 1260, 19600, 126))

    def test_window_input_errors_fail_visibly(self):
        cases = [
            (["--tz", "America/Los_Angeles", "--start", "2030-03-10T02:30", "--length", "5h"], "ambiguous or does not exist"),
            (["--tz", "America/Los_Angeles", "--start", "2030-11-03T01:30", "--length", "5h"], "ambiguous or does not exist"),
            (["--tz", "America/Los_Angeles", "--start", "2030-01-15T09:00", "--end", "2030-01-15T08:00"], "after its start"),
            (["--tz", "America/Los_Angeles", "--start", "2030-01-15T09:00", "--length", "5 hours"], "is not like"),
            (["--tz", "America/Los_Angeles", "--start", "2030-01-15T09:00", "--length", "0h"], "must be positive"),
            (["--tz", "Mars/Olympus_Mons", "--start", "2030-01-15T09:00", "--length", "5h"], "unknown timezone"),
            (["--tz", "UTC", "--start", "yesterday", "--length", "5h"], "not an ISO 8601 time"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", "99999999999999999999h"], "over 7 digits"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", "1" + "0" * 5000 + "m"], "over 7 digits"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", "0" * 5000 + "5h"], "over 7 digits"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", "9000h"], "longer than 366 days"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", chr(0xFF15) + "h"], "is not like"),
            (["--tz", "UTC", "--start", "2030-01-15T09:00", "--length", chr(0x0665) + "h"], "is not like"),
            (["--tz", "UTC", "--start", "2030-01-15T17:00:00.000500", "--length", "5h"], "to the whole second"),
            (["--tz", "UTC", "--start", "2030-01-15T17:00", "--end", "2030-01-15T22:00:00.500"], "to the whole second"),
            (["--tz", "America/Los_Angeles", "--start", "9999-12-31T23:00", "--length", "1h"], "outside the dates"),
            (["--tz", "Asia/Tokyo", "--start", "0001-01-01T00:00", "--length", "1h"], "outside the dates"),
        ]
        for args, needle in cases:
            with self.subTest(args=args):
                self.assert_fails(args, needle)

    def test_empty_window_says_so(self):
        r = self.report_json("--tz", "UTC", "--start", "2031-01-01T00:00", "--length", "5h")
        self.assertEqual(r["total"], metrics(0, 0, 0, 0, 0))
        self.assertEqual(r["chats"], [])
        self.assertIsNone(r["top_share"]["bakeoff_included"]["share"])
        self.assertTrue(any("No assistant turn" in w for w in r["warnings"]))
        code, out, _ = self.run_cli("--tz", "UTC", "--start", "2031-01-01T00:00", "--length", "5h")
        self.assertEqual(code, 0)
        self.assertIn("n/a (no cache reads)", out)

    def test_window_beyond_store_coverage_is_noted(self):
        r = self.report_json("--tz", "UTC", "--start", "2030-01-15T12:00", "--end", "2030-01-16T00:00")
        notes = " ".join(r["warnings"])
        self.assertIn("starts before the store's first recorded assistant turn", notes)
        self.assertIn("ends after the store's last recorded assistant turn", notes)
        inside = self.report_json(*FIVE_HOURS)
        self.assertNotIn("first recorded", " ".join(inside["warnings"]))
        self.assertEqual(inside["store_coverage"]["assistant_turns"], 13)
        self.assertEqual(inside["store_coverage"]["without_completed_time"], 1)
        self.assertEqual(inside["store_coverage"]["first_completed"], "2030-01-15T08:59:59.999-08:00")


class ReconciliationTests(FixtureCase):
    def oracle_turn_count(self, start_ms: int, end_ms: int) -> int:
        """Count in-window assistant rows straight from the fixture, without the script."""
        con = sqlite3.connect(self.db)
        try:
            return con.execute(
                "SELECT count(*) FROM session_message WHERE type = 'assistant' "
                "AND json_extract(data, '$.model.providerID') = 'opencode-go' "
                "AND json_extract(data, '$.time.completed') >= ? AND json_extract(data, '$.time.completed') < ?",
                (start_ms, end_ms),
            ).fetchone()[0]
        finally:
            con.close()

    def test_groups_reconcile_with_unclassified_and_no_double_counting(self):
        for args, end_ms in ((FIVE_HOURS, FIVE_END_MS), (SIX_HOURS, SIX_END_MS)):
            with self.subTest(window=args[-1]):
                r = self.report_json(*args)
                total = r["total"]
                for group in ("chats", "models", "cohorts"):
                    summed = {m: sum(row[m] for row in r[group]) for m in report.METRICS}
                    self.assertEqual(summed, total, group)
                    self.assertTrue(r["reconciliation"][group])
                self.assertEqual(total["turns"], self.oracle_turn_count(START_MS, end_ms))
                unclassified = next(c for c in r["cohorts"] if c["cohort"] == "unclassified")
                self.assertEqual(unclassified, {"cohort": "unclassified", **metrics(2, 0, 130, 1300, 13)})

    def test_per_model_totals(self):
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(
            r["models"],
            [
                {"model": "opencode-go/model-a", **metrics(5, 0, 940, 13400, 94)},
                {"model": "opencode-go/model-b", **metrics(3, 0, 320, 6200, 32)},
            ],
        )

    def test_turn_without_a_model_lands_in_a_named_bucket(self):
        self.mutate("UPDATE session_message SET data = json_remove(data, '$.model.id') WHERE id = 'msg-SENTINEL-ID-03';")
        r = self.report_json(*FIVE_HOURS)
        models = {m["model"]: m for m in r["models"]}
        self.assertEqual(models[report.UNKNOWN_MODEL], {"model": report.UNKNOWN_MODEL, **metrics(1, 0, 300, 3000, 30)})
        self.assertEqual({m: sum(row[m] for row in r["models"]) for m in report.METRICS}, r["total"])

    def test_a_chat_on_two_models_counts_once_in_each_view(self):
        r = self.report_json(*FIVE_HOURS)
        alpha = r["chats"][1]  # T1 on model-a, T2 on model-b
        self.assertEqual(alpha["turns"], 2)
        self.assertEqual(sum(m["turns"] for m in r["models"]), sum(c["turns"] for c in r["chats"]))

    def test_errored_turn_is_counted_and_named_not_zeroed(self):
        r = self.report_json(*SIX_HOURS)
        beta = next(c for c in r["chats"] if c["turns_without_counters"])
        self.assertEqual(beta, {"label": "chat-03", "cohort": "ordinary", **metrics(2, 1, 300, 3000, 30)})
        self.assertTrue(any("1 assistant turn(s) in the window have no token record (each has an error object)" in w for w in r["warnings"]))
        code, out, _ = self.run_cli(*SIX_HOURS)
        self.assertEqual(code, 0)
        self.assertIn("no record", out)


class ProviderTests(FixtureCase):
    def test_other_provider_turns_are_left_out(self):
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["total"], metrics(8, 0, 1260, 19600, 126))
        self.assertEqual([m["model"] for m in r["models"]], ["opencode-go/model-a", "opencode-go/model-b"])
        self.assertEqual(r["provider"]["other_provider_turns_in_window"], 1)
        self.assertTrue(any("1 assistant turn(s) in the window are from other providers" in w for w in r["warnings"]))

    def test_turn_with_no_provider_is_left_out_and_counted(self):
        self.mutate("UPDATE session_message SET data = json_remove(data, '$.model') WHERE id = 'msg-SENTINEL-ID-03';")
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["total"], metrics(7, 0, 960, 16600, 96))
        self.assertEqual(r["provider"]["other_provider_turns_in_window"], 1)
        self.assertEqual(r["provider"]["turns_without_provider_in_window"], 1)
        self.assertTrue(any("1 assistant turn(s) in the window record no provider" in w for w in r["warnings"]))

    def test_provider_option(self):
        r = self.report_json(*FIVE_HOURS, "--provider", "synthetic-other")
        self.assertEqual(r["total"], metrics(1, 0, 7777, 77777, 777))
        self.assertEqual(r["provider"]["id"], "synthetic-other")
        self.assertEqual(r["provider"]["other_provider_turns_in_window"], 8)
        self.assertEqual(r["store_coverage"]["assistant_turns"], 1)

    def test_provider_absent_from_the_store_fails(self):
        self.assert_fails([*FIVE_HOURS, "--provider", "nobody"], "holds no assistant turn from provider 'nobody'")

    def test_store_without_assistant_turns_fails(self):
        self.mutate("DELETE FROM session_message WHERE type = 'assistant';")
        self.assert_fails(FIVE_HOURS, "holds no assistant turn from provider 'opencode-go'")


class CohortTests(FixtureCase):
    def test_bakeoff_cohort_by_directory_segments(self):
        r = self.report_json(*FIVE_HOURS)
        cohorts = {c["cohort"]: c for c in r["cohorts"]}
        # gamma (.../tools/bakeoff/run-1) and delta (.../tools/bakeoff) are bake-off;
        # near (.../tools/bakeoff-notes) is ordinary.
        self.assertEqual(cohorts["bakeoff"], {"cohort": "bakeoff", **metrics(2, 0, 450, 8500, 45)})
        self.assertEqual(cohorts["ordinary"], {"cohort": "ordinary", **metrics(4, 0, 680, 9800, 68)})
        self.assertEqual([c["cohort"] for c in r["chats"]].count("bakeoff"), 2)

    def test_top_share_with_and_without_bakeoff(self):
        r = self.report_json(*FIVE_HOURS)
        included, excluded = r["top_share"]["bakeoff_included"], r["top_share"]["bakeoff_excluded"]
        self.assertEqual(r["top_share"]["n"], 3)
        self.assertEqual(included["chats"], ["chat-01", "chat-02", "chat-03"])
        self.assertEqual((included["cache_read"], included["denominator"]), (17000, 19600))
        self.assertAlmostEqual(included["share"], 17000 / 19600)
        # chat-01 is a bake-off chat, so the bake-off-free view skips it.
        self.assertEqual(excluded["chats"], ["chat-02", "chat-03", "chat-04"])
        self.assertEqual((excluded["cache_read"], excluded["denominator"]), (9800, 11100))
        code, out, _ = self.run_cli(*FIVE_HOURS)
        self.assertIn(
            "Bake-off excluded: top 3 chats outside the bake-off cohort / cache reads outside it:\n"
            "    chat-02, chat-03, chat-04 = 9,800 of 11,100 (88.3%)",
            out,
        )
        self.assertIn(
            "Bake-off included: top 3 of all chats / all cache reads:\n"
            "    chat-01, chat-02, chat-03 = 17,000 of 19,600 (86.7%)",
            out,
        )

    def test_bakeoff_marker_option(self):
        r = self.report_json(*FIVE_HOURS, "--bakeoff-marker", "tools/bakeoff-notes")
        cohorts = {c["cohort"]: c for c in r["cohorts"]}
        self.assertEqual(cohorts["bakeoff"]["turns"], 1)
        self.assert_fails([*FIVE_HOURS, "--bakeoff-marker", "/"], "at least one directory segment")


class MissingDataTests(FixtureCase):
    def test_missing_column_fails(self):
        self.mutate("ALTER TABLE session_v2 DROP COLUMN directory;")
        self.assert_fails(FIVE_HOURS, "column session_v2.directory", "schema has changed")

    def test_missing_table_fails(self):
        self.mutate("DROP TABLE session_message;")
        self.assert_fails(FIVE_HOURS, "table session_message")

    def test_missing_counter_fails(self):
        self.mutate(
            "UPDATE session_message SET data = json_remove(data, '$.tokens.cache.read') "
            "WHERE id = 'msg-SENTINEL-ID-03';"
        )
        self.assert_fails(FIVE_HOURS, "$.tokens.cache.read missing or not a non-negative 64-bit integer on 1 turn(s)")

    def test_counter_of_wrong_type_fails(self):
        self.mutate(
            "UPDATE session_message SET data = json_set(data, '$.tokens.output', 'many') "
            "WHERE id = 'msg-SENTINEL-ID-04';"
        )
        self.assert_fails(FIVE_HOURS, "$.tokens.output missing or not a non-negative 64-bit integer on 1 turn(s)")

    def test_turn_without_tokens_or_error_fails(self):
        self.mutate("UPDATE session_message SET data = json_remove(data, '$.error') WHERE id = 'msg-SENTINEL-ID-10';")
        self.assert_fails(SIX_HOURS, "no $.tokens object and no $.error object on 1 turn(s)")

    def test_null_error_is_not_an_error(self):
        self.mutate("UPDATE session_message SET data = json_set(data, '$.error', json('null')) WHERE id = 'msg-SENTINEL-ID-10';")
        self.assert_fails(SIX_HOURS, "no $.tokens object and no $.error object on 1 turn(s)")

    def test_negative_counter_fails(self):
        self.mutate(
            "UPDATE session_message SET data = json_set(data, '$.tokens.cache.read', -5) "
            "WHERE id = 'msg-SENTINEL-ID-04';"
        )
        self.assert_fails(FIVE_HOURS, "$.tokens.cache.read missing or not a non-negative 64-bit integer on 1 turn(s)")

    def test_tokens_of_wrong_type_fails(self):
        # cc06b7d#1: an errored turn whose $.tokens is present but not an object.
        for value in ("'many'", "json('[1, 2]')"):
            with self.subTest(tokens=value):
                self.setUp()
                self.mutate(
                    f"UPDATE session_message SET data = json_set(data, '$.tokens', {value}) "
                    "WHERE id = 'msg-SENTINEL-ID-10';"
                )
                self.assert_fails(SIX_HOURS, "$.tokens is present but not an object on 1 turn(s)")

    def test_null_tokens_with_an_error_is_an_errored_turn(self):
        self.mutate("UPDATE session_message SET data = json_set(data, '$.tokens', json('null')) WHERE id = 'msg-SENTINEL-ID-10';")
        self.assertEqual(self.report_json(*SIX_HOURS)["total"], metrics(10, 1, 1350, 28600, 135))

    def test_counter_null_or_real_fails(self):
        for path, value in (("$.tokens.cache.read", "json('null')"), ("$.tokens.output", "1.5")):
            with self.subTest(path=path):
                self.setUp()
                self.mutate(
                    f"UPDATE session_message SET data = json_set(data, '{path}', {value}) "
                    "WHERE id = 'msg-SENTINEL-ID-04';"
                )
                self.assert_fails(FIVE_HOURS, f"{path} missing or not a non-negative 64-bit integer on 1 turn(s)")

    def test_error_of_wrong_type_without_tokens_fails(self):
        self.mutate("UPDATE session_message SET data = json_set(data, '$.error', 'boom') WHERE id = 'msg-SENTINEL-ID-10';")
        self.assert_fails(SIX_HOURS, "no $.tokens object and no $.error object on 1 turn(s)")

    def test_model_fields_of_wrong_type_fail(self):
        cases = (
            ("$.model", "'opencode-go/model-a'", "$.model is present but not an object"),
            ("$.model.providerID", "5", "$.model.providerID is present but not text"),
            ("$.model.id", "7", "$.model.id is present but not text"),
        )
        for path, value, needle in cases:
            with self.subTest(path=path):
                self.setUp()
                self.mutate(
                    f"UPDATE session_message SET data = json_set(data, '{path}', {value}) "
                    "WHERE id = 'msg-SENTINEL-ID-03';"
                )
                self.assert_fails(FIVE_HOURS, f"{needle} on 1 turn(s)")

    def test_null_model_fields_are_named_not_dropped(self):
        self.mutate("UPDATE session_message SET data = json_set(data, '$.model.id', json('null')) WHERE id = 'msg-SENTINEL-ID-03';")
        models = {m["model"]: m for m in self.report_json(*FIVE_HOURS)["models"]}
        self.assertEqual(models[report.UNKNOWN_MODEL]["turns"], 1)
        self.setUp()
        self.mutate(
            "UPDATE session_message SET data = json_set(data, '$.model.providerID', json('null')) "
            "WHERE id = 'msg-SENTINEL-ID-03';"
        )
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["provider"]["turns_without_provider_in_window"], 1)
        self.assertEqual(r["total"]["turns"], 7)

    def test_time_fields_of_wrong_type_fail(self):
        for path, value in (("$.time.completed", "'1894735800000'"), ("$.time", "'late'")):
            with self.subTest(path=path):
                self.setUp()
                self.mutate(
                    f"UPDATE session_message SET data = json_set(data, '{path}', {value}) "
                    "WHERE id = 'msg-SENTINEL-ID-03';"
                )
                self.assert_fails(FIVE_HOURS, "$.time or $.time.completed has the wrong type on 1 assistant turn(s)")

    def test_null_completed_time_is_left_out_and_counted(self):
        self.mutate(
            "UPDATE session_message SET data = json_set(data, '$.time.completed', json('null')) "
            "WHERE id = 'msg-SENTINEL-ID-03';"
        )
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["total"], metrics(7, 0, 960, 16600, 96))
        self.assertEqual(r["store_coverage"]["without_completed_time"], 2)
        self.assertTrue(any("2 assistant turn(s) from the provider in the store have no completed time" in w for w in r["warnings"]))

    def test_row_data_that_is_not_an_object_fails(self):
        for value in ("'[]'", "'\"text\"'"):
            with self.subTest(data=value):
                self.setUp()
                self.mutate(f"UPDATE session_message SET data = {value} WHERE id = 'msg-SENTINEL-ID-03';")
                self.assert_fails(FIVE_HOURS, "1 assistant turn(s) in the store have no data or data that is not a JSON object")

    def test_directory_of_wrong_type_fails(self):
        self.mutate("UPDATE session_v2 SET directory = X'2f61' WHERE id = 'ses-SENTINEL-ID-beta';")
        self.assert_fails(FIVE_HOURS, "session_v2.directory is present but not text on 1 turn(s)")

    def test_counter_beyond_64_bits_fails(self):
        # SQLite types this JSON number "integer" but returns it as the float 1e20.
        self.mutate(
            "UPDATE session_message SET data = json_set(data, '$.tokens.cache.read', json('99999999999999999999')) "
            "WHERE id = 'msg-SENTINEL-ID-04';"
        )
        self.assert_fails(FIVE_HOURS, "$.tokens.cache.read missing or not a non-negative 64-bit integer on 1 turn(s)")

    def test_completed_time_outside_representable_dates_fails(self):
        # T11 is outside both windows, so only the store coverage reads it.
        for value in ("1000000000000000000", "9223372036854775807", "-1000000000000000000", "json('1e400')"):
            with self.subTest(completed=value):
                self.setUp()
                self.mutate(
                    f"UPDATE session_message SET data = json_set(data, '$.time.completed', {value}) "
                    "WHERE id = 'msg-SENTINEL-ID-11';"
                )
                self.assert_fails(FIVE_HOURS, "outside the dates this script can represent")
                code, out, err = self.run_cli(*FIVE_HOURS)
                self.assertNotIn("Traceback", err)
                self.assertNotIn(self.tmp.name, err)

    def test_chat_keys_of_mixed_types_sort_without_error(self):
        # A BLOB session id (bytes) tied with a text session id on turns, fresh input, cache reads and output.
        self.mutate(
            "UPDATE session_message SET session_id = X'01' WHERE id = 'msg-SENTINEL-ID-07';"
            "UPDATE session_message SET data = json_set(data, '$.tokens.input', 70, '$.tokens.cache.read', 700, "
            "'$.tokens.output', 7) WHERE id = 'msg-SENTINEL-ID-06';"
        )
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["total"], metrics(8, 0, 1270, 19700, 127))
        tied = [c for c in r["chats"] if c["cache_read"] == 700]
        self.assertEqual(len(tied), 2)

    def test_no_token_records_fails(self):
        # The mutation gives each assistant turn an error object and removes its $.tokens.
        self.mutate(
            "UPDATE session_message SET data = json_set(json_remove(data, '$.tokens'), '$.error', "
            "json('{\"type\":\"APIError\"}')) WHERE type = 'assistant';"
        )
        self.assert_fails(FIVE_HOURS, "none of the 8 assistant turns in the window has a token record")

    def test_no_completed_times_fails(self):
        self.mutate(
            "UPDATE session_message SET data = json_remove(data, '$.time.completed') WHERE type = 'assistant';"
        )
        self.assert_fails(FIVE_HOURS, "$.time.completed")

    def test_missing_or_bad_database_fails(self):
        self.db = Path(self.tmp.name) / "copy" / "absent.db"
        self.assert_fails(FIVE_HOURS, "no database file")
        self.db = Path(self.tmp.name) / "copy" / "not-sqlite.db"
        self.db.write_text("not a database")
        self.assert_fails(FIVE_HOURS, "cannot read")

    def test_command_line_exit_code(self):
        missing = subprocess.run(
            [sys.executable, str(SCRIPT), "--db", str(Path(self.tmp.name) / "absent.db"), *FIVE_HOURS],
            capture_output=True,
            text=True,
        )
        self.assertEqual(missing.returncode, 2)
        self.assertIn("no database file", missing.stderr)
        ok = subprocess.run(
            [sys.executable, str(SCRIPT), "--db", str(self.db), *FIVE_HOURS],
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("Provider headroom: unknown", ok.stdout)


class SafetyTests(FixtureCase):
    def test_error_messages_carry_no_paths(self):
        absent = Path(self.tmp.name) / "SENTINEL-DIR-ab12" / "opencode.db"
        code, out, err = self.run_cli_with_db(absent, *FIVE_HOURS)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("no database file", err)
        self.assertNotIn(self.tmp.name, err)
        self.assertNotIn("SENTINEL", err)
        live = Path(self.tmp.name) / "SENTINEL-LIVE-cd34" / "opencode"
        live.mkdir(parents=True)
        shutil.copy(self.db, live / "opencode.db")
        with self.assertRaises(report.ReportError) as caught:
            report.run(["--db", str(live / "opencode.db"), *FIVE_HOURS], live_dir=live)
        self.assertNotIn(self.tmp.name, str(caught.exception))
        self.assertNotIn("SENTINEL", str(caught.exception))

    def test_symlink_loop_fails_without_a_path(self):
        loop_a = Path(self.tmp.name) / "SENTINEL-LOOP-a"
        loop_b = Path(self.tmp.name) / "SENTINEL-LOOP-b"
        os.symlink(loop_b, loop_a)
        os.symlink(loop_a, loop_b)
        code, out, err = self.run_cli_with_db(loop_a, *FIVE_HOURS)
        self.assertEqual((code, out), (2, ""), err)
        self.assertNotIn("SENTINEL", err)
        self.assertNotIn(self.tmp.name, err)

    def test_custom_bakeoff_marker_is_not_echoed(self):
        marker = "/synthetic/work/tools/bakeoff"  # the fixture's own path, given as a marker
        for fmt in ("text", "json"):
            with self.subTest(fmt=fmt):
                code, out, err = self.run_cli(*FIVE_HOURS, "--bakeoff-marker", marker, "--format", fmt)
                self.assertEqual(code, 0, err)
                self.assertNotIn("synthetic", out + err)
                self.assertIn("(custom, not shown)", out)
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(r["aggregation"]["bakeoff_marker"], "tools/bakeoff")

    def test_output_is_redacted(self):
        for args in (FIVE_HOURS, SIX_HOURS):
            for fmt in ("text", "json"):
                with self.subTest(window=args[-1], fmt=fmt):
                    code, out, err = self.run_cli(*args, "--format", fmt)
                    self.assertEqual(code, 0, err)
                    for needle in SENTINELS + (self.tmp.name, "opencode.db"):
                        self.assertNotIn(needle, out + err)

    def test_headroom_unknown_and_tokens_labelled_local(self):
        code, out, _ = self.run_cli(*FIVE_HOURS)
        self.assertEqual(code, 0)
        self.assertIn("Provider headroom: unknown", out)
        self.assertIn("Provider reset: unknown", out)
        self.assertIn("not provider quota consumed", out)
        for heading in ("Per chat (local estimate", "Per model (local estimate)", "Per cohort (local estimate)",
                        "Total (local estimate)", "share of cache reads (local estimate)"):
            self.assertIn(heading, out)
        r = self.report_json(*FIVE_HOURS)
        self.assertEqual(
            r["provider"],
            {
                "id": "opencode-go",
                "headroom": "unknown",
                "reset": "unknown",
                "other_provider_turns_in_window": 1,
                "turns_without_provider_in_window": 0,
            },
        )
        self.assertIn("not provider quota consumed", r["basis"])

    def test_credential_tables_are_never_queried(self):
        statements: list[str] = []
        reads: list[str] = []
        original = report.open_snapshot

        def traced(path, **kwargs):
            return original(path, trace=statements.append, read_log=reads, **kwargs)

        report.open_snapshot = traced
        try:
            code, _, err = self.run_cli(*SIX_HOURS)
        finally:
            report.open_snapshot = original
        self.assertEqual(code, 0, err)
        self.assertTrue(statements)
        for sql in statements:
            for table in ("credential", "account"):
                self.assertNotIn(table, sql.lower())
        self.assertTrue(reads)
        self.assertLessEqual(set(reads), set(report.ALLOWED_TABLES))

    def test_authorizer_denies_other_tables(self):
        con = report.open_snapshot(self.db)
        try:
            for sql in (
                "SELECT value FROM credential",
                "SELECT access_token FROM account",
                "SELECT m.id FROM session_message m JOIN credential c ON 1",
                "PRAGMA table_info(credential)",
                "UPDATE session_v2 SET title = 'x'",
            ):
                with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                    con.execute(sql).fetchall()
        finally:
            con.close()

    def test_refuses_the_live_store_directory(self):
        live = Path(self.tmp.name) / "share" / "opencode"
        live.mkdir(parents=True)
        shutil.copy(self.db, live / "opencode.db")
        with self.assertRaises(report.ReportError) as caught:
            report.run(["--db", str(live / "opencode.db"), *FIVE_HOURS], live_dir=live)
        self.assertIn("live data directory", str(caught.exception))
        # A hard link to the live database is refused too.
        linked = Path(self.tmp.name) / "elsewhere.db"
        os.link(live / "opencode.db", linked)
        with self.assertRaises(report.ReportError):
            report.run(["--db", str(linked), *FIVE_HOURS], live_dir=live)
        # A copy elsewhere opens.
        self.assertIn("Provider headroom", report.run(["--db", str(self.db), *FIVE_HOURS], live_dir=live))

    def test_copy_taken_while_a_writer_holds_uncheckpointed_wal_data(self):
        # The documented workflow: copy db, -wal and -shm while OpenCode is writing.
        live = Path(self.tmp.name) / "live" / "opencode.db"
        live.parent.mkdir()
        writer = sqlite3.connect(live)
        try:
            writer.execute("PRAGMA journal_mode = WAL")
            writer.execute("PRAGMA wal_autocheckpoint = 0")
            writer.executescript(FIXTURE.read_text())
            writer.commit()
            wal = live.with_name("opencode.db-wal")
            self.assertGreater(wal.stat().st_size, 0, "the fixture rows should still be in the WAL")
            snap = Path(self.tmp.name) / "snap"
            snap.mkdir()
            for name in ("opencode.db", "opencode.db-wal", "opencode.db-shm"):
                shutil.copy(live.with_name(name), snap / name)
        finally:
            writer.close()
        r = json.loads(report.run(["--db", str(snap / "opencode.db"), *FIVE_HOURS, "--format", "json"]))
        self.assertEqual(r["total"], metrics(8, 0, 1260, 19600, 126))

    def test_snapshot_data_is_not_changed(self):
        before = self.db.read_bytes()
        self.assertEqual(self.run_cli(*SIX_HOURS)[0], 0)
        self.assertEqual(self.db.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
