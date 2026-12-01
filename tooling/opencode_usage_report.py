#!/usr/bin/env python3
"""Report OpenCode Go usage by chat and model over one fixed window (VIL-1366).

Reads a snapshot copy of OpenCode's local store (`opencode.db`) and prints
redacted aggregates for one provider (`opencode-go` unless `--provider` names
another): per-chat rows under opaque labels, per-model, per-cohort and grand
totals, and the top-N share of cache reads with and without the bake-off
cohort. Stdlib only. For example, a six-hour window as JSON:

    python3 tooling/opencode_usage_report.py --db scratch/opencode.db --tz America/Los_Angeles --start 2030-01-15T09:00 --length 6h --format json

Omit `--format json` for text; give `--end` instead of `--length` for a fixed
end; `--top` sets N (default 3).

Work on a copy. OpenCode keeps writing to its live store
(`~/.local/share/opencode/opencode.db`, with `-wal` and `-shm` beside it while
a connection is open). Make the copy by hand; the script performs none of
these steps and checks none of their results:

1. Note each source file's size and modification time.
2. Copy `opencode.db` and whichever of `opencode.db-wal` and `opencode.db-shm`
   exist into a fresh, empty scratch directory, then again into a second
   fresh, empty one.
3. Note the sizes and modification times again.
4. Keep the first copy only if both directories hold exactly the files the
   source held, with the same checksums, and step 3 matches step 1. Otherwise
   start over with new empty directories, so a sidecar from an earlier attempt
   can't pair with a newer database.
5. Optionally, run `PRAGMA quick_check` on the copy yourself (for example in
   the sqlite3 shell).

These steps lower the chance that the copy mixes two transaction states, but
they do not guarantee one state. The files are copied one after another, and
the steps only see a change that shows in the sizes, modification times or
checksums they compare. A guarantee would need SQLite's backup API on the live
store or a stopped writer; this procedure does not open the live store or stop
OpenCode, so it offers neither.

The script refuses a path inside the live store's directory or a hard link to
its database (test_refuses_the_live_store_directory). It opens the copy
read-only (`mode=ro`, plus `PRAGMA query_only`); SQLite may still rebuild the
copy's `-shm` index, which changes no data (test_snapshot_data_is_not_changed).

What it reads. An SQLite authorizer denies reads of other tables and writes
(test_authorizer_denies_other_tables, test_credential_tables_are_never_queried):
- `session_message`: rows with `type = 'assistant'`, one per assistant turn,
  and from `data` (JSON): `$.time` and `$.time.completed` (epoch ms),
  `$.model`, `$.model.providerID` and `$.model.id`, `$.tokens` with
  `$.tokens.input` (fresh input), `$.tokens.cache.read` and `$.tokens.output`,
  and the type of `$.error`.
- `session_v2`: `id` (the chat) and `directory`, which sorts each chat into a
  cohort inside the script: `bakeoff` when the directory has the path segments
  `tools/bakeoff` (change with `--bakeoff-marker`), `unclassified` when the
  chat's row is missing or its directory is empty, `ordinary` otherwise.

The window is set once: a turn is in it when its completed time is at or after
the start and before the end, both given to the whole second (a finer time is
refused: test_window_input_errors_fail_visibly). The per-chat, per-model and
per-cohort tables and the total use that one set of turns, each turn once
(test_groups_reconcile_with_unclassified_and_no_double_counting). In-window
turns from other providers, or with no provider recorded, are left out and
counted in the notes. The report and its error messages leave out prompts,
responses, tool output, titles, directories (the store's, and the `--db` and
`--bakeoff-marker` arguments), chat and message ids, and credentials
(test_output_is_redacted, test_error_messages_carry_no_paths,
test_custom_bakeoff_marker_is_not_echoed); chats are labelled `chat-01`,
`chat-02`, ... by rank in this report. Token figures are labelled local
estimates from the store's counters, not provider quota consumed; provider
headroom and reset print as `unknown`, since the script asks no provider
(test_headroom_unknown_and_tokens_labelled_local).

Checks by field, and where the code applies each one. A failed check exits 2
with a message on stderr.

Before any turn is counted:
- The row's `data`, on assistant rows of any provider: SQL NULL, or valid JSON
  that is not an object, exits 2 (test_row_data_that_is_not_an_object_fails).
  Malformed JSON stops the query and exits 2 (not tested).
- `$.time` and `$.time.completed`, on assistant rows whose `$.model.providerID`
  is the provider, anywhere in the store: `$.time` present but not an object,
  or `$.time.completed` present but not a number, exits 2
  (test_time_fields_of_wrong_type_fail). A row with no completed time (absent
  or null) is in no window and is counted in the notes
  (test_null_completed_time_is_left_out_and_counted); if none of those rows has
  one, exit 2 (test_no_completed_times_fails). The earliest and latest completed
  times are shown as dates; a number past the representable dates (10^18 ms,
  a 64-bit extreme or infinity) exits 2
  (test_completed_time_outside_representable_dates_fails).

On each in-window turn, from any provider:
- `$.model` present but not an object, or `$.model.providerID` present but not
  text, exits 2 (test_model_fields_of_wrong_type_fail). These two decide the
  turn's provider. With `$.model.providerID` absent or null, the turn is left
  out and counted as having no provider
  (test_turn_with_no_provider_is_left_out_and_counted,
  test_null_model_fields_are_named_not_dropped). With another provider's id,
  the turn is left out and counted, and none of the checks below runs on it
  (test_other_provider_turns_are_left_out).

On each reported turn (in the window, from the provider):
- `$.model.id`: present but not text exits 2
  (test_model_fields_of_wrong_type_fail); absent or null puts the turn in a
  "(no model recorded)" row (test_turn_without_a_model_lands_in_a_named_bucket,
  test_null_model_fields_are_named_not_dropped).
- `session_v2.directory`: present but not text exits 2
  (test_directory_of_wrong_type_fails).
- `$.tokens`: present but not an object exits 2
  (test_tokens_of_wrong_type_fails). When it is an object, `$.tokens.input`,
  `$.tokens.cache.read` and `$.tokens.output` each have to be a non-negative
  64-bit integer; absent, null, a real, text, a negative value or an integer
  past 64 bits exits 2 (test_missing_counter_fails, test_counter_null_or_real_fails,
  test_counter_of_wrong_type_fails, test_negative_counter_fails,
  test_counter_beyond_64_bits_fails).
- `$.error`: the query fetches its type, and the script uses it only when
  `$.tokens` is absent or null. Then an `$.error` object makes the turn an
  errored turn, counted in its own "no record" column and named in the notes,
  adding nothing to the token sums (test_errored_turn_is_counted_and_named_not_zeroed,
  test_null_tokens_with_an_error_is_an_errored_turn); anything else (absent,
  null or another type) exits 2 (test_turn_without_tokens_or_error_fails,
  test_null_error_is_not_an_error, test_error_of_wrong_type_without_tokens_fails).
  When `$.tokens` is present, `$.error` is not checked.

After the turns: if the window has reported turns and none of them has a
`$.tokens` object, exit 2 (test_no_token_records_fails).

It also exits 2 when the store lacks a table or column (test_missing_column_fails,
test_missing_table_fails) or holds no assistant turn from the provider
(test_provider_absent_from_the_store_fails,
test_store_without_assistant_turns_fails). A window with no turns, in a store
that has some, prints as empty with a note (test_empty_window_says_so).

Tests (synthetic fixture): python3 tooling/test_opencode_usage_report.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python < 3.9
    sys.exit("opencode_usage_report: needs Python 3.9 or later (zoneinfo)")

COHORTS = ("ordinary", "bakeoff", "unclassified")
METRICS = ("turns", "turns_without_counters", "fresh_input", "cache_read", "output")
COUNTERS = (
    ("fresh_input", "$.tokens.input"),
    ("cache_read", "$.tokens.cache.read"),
    ("output", "$.tokens.output"),
)
REQUIRED_COLUMNS = {
    "session_message": ("id", "session_id", "type", "data"),
    "session_v2": ("id", "directory"),
}
# The only tables any statement may read. Everything else, including the
# `credential`, `account` and `control_account` tables, is denied by the
# authorizer before SQLite runs the statement.
ALLOWED_TABLES = frozenset({"session_message", "session_v2"})
UNKNOWN_MODEL = "(no model recorded)"
DEFAULT_PROVIDER = "opencode-go"
DEFAULT_BAKEOFF_MARKER = "tools/bakeoff"
MAX_LENGTH_MINUTES = 366 * 24 * 60
BASIS = (
    "Token figures are local estimates from the per-turn counters OpenCode "
    "stored, not provider quota consumed."
)


class ReportError(Exception):
    """A condition the report must not paper over; main() exits 2 with it."""


@dataclass(frozen=True)
class Window:
    start: dt.datetime  # aware, in tz
    end: dt.datetime  # aware, in tz
    tz_name: str

    @property
    def start_ms(self) -> int:
        return _epoch_ms(self.start)

    @property
    def end_ms(self) -> int:
        return _epoch_ms(self.end)


@dataclass(frozen=True)
class Turn:
    turn_id: str
    chat_key: str
    cohort: str
    model: str
    has_counters: bool
    fresh_input: int
    cache_read: int
    output: int


@dataclass
class Tally:
    turns: int = 0
    turns_without_counters: int = 0
    fresh_input: int = 0
    cache_read: int = 0
    output: int = 0

    def add(self, turn: Turn) -> None:
        self.turns += 1
        if not turn.has_counters:
            self.turns_without_counters += 1
            return
        self.fresh_input += turn.fresh_input
        self.cache_read += turn.cache_read
        self.output += turn.output

    def as_dict(self) -> dict:
        return {m: getattr(self, m) for m in METRICS}


@dataclass
class Coverage:
    assistant_rows: int = 0
    without_completed_time: int = 0
    first_completed_ms: int | None = None
    last_completed_ms: int | None = None


@dataclass
class Snapshot:
    turns: list[Turn]
    coverage: Coverage
    other_provider_turns: int = 0
    no_provider_turns: int = 0


# --- window -----------------------------------------------------------------


def _epoch_ms(moment: dt.datetime) -> int:
    delta = moment.astimezone(dt.timezone.utc) - dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    return (delta.days * 86_400 + delta.seconds) * 1000 + delta.microseconds // 1000


def parse_length(text: str) -> dt.timedelta:
    """Parse a window length such as `5h`, `6h`, `90m` or `1h30m`."""
    # [0-9], not \d: \d would match any Unicode decimal digit. \s stays Unicode-aware.
    match = re.fullmatch(r"\s*(?:([0-9]+)h)?\s*(?:([0-9]+)m)?\s*", text)
    if not match or not any(match.groups()):
        raise ReportError(f"length {text!r} is not like 5h, 6h, 90m or 1h30m")
    if any(g and len(g) > 7 for g in match.groups()):
        # The raw digit count, zeros included, checked before int(): Python 3.11+
        # refuses to convert digit strings over 4,300 characters long.
        raise ReportError(f"length {text[:20]!r}{'...' if len(text) > 20 else ''} has a number over 7 digits")
    hours, minutes = (int(g) if g else 0 for g in match.groups())
    total = hours * 60 + minutes
    if total <= 0:
        raise ReportError(f"length {text!r} must be positive")
    if total > MAX_LENGTH_MINUTES:
        raise ReportError(f"length {text!r} is longer than 366 days")
    return dt.timedelta(minutes=total)


def _zone(name: str) -> dt.tzinfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise ReportError(f"unknown timezone {name!r}") from exc


def parse_moment(text: str, tz: dt.tzinfo, what: str) -> dt.datetime:
    """Parse an ISO 8601 time; a time without an offset is local time in tz."""
    raw = text.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    try:
        moment = dt.datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ReportError(f"{what} {text!r} is not an ISO 8601 time like 2030-01-15T09:00") from exc
    if moment.tzinfo is not None:
        return moment.astimezone(tz)
    early, late = moment.replace(tzinfo=tz, fold=0), moment.replace(tzinfo=tz, fold=1)
    if early.utcoffset() != late.utcoffset():
        raise ReportError(
            f"{what} {text!r} is ambiguous or does not exist in {tz} (a clock change); "
            "give it an explicit UTC offset"
        )
    return early


def resolve_window(start: str, end: str | None, length: str | None, tz_name: str) -> Window:
    if (end is None) == (length is None):
        raise ReportError("give exactly one of --end or --length")
    tz = _zone(tz_name)
    try:
        start_at = parse_moment(start, tz, "start")
        if end is not None:
            end_at = parse_moment(end, tz, "end")
        else:
            # Add elapsed time in UTC: adding to local time would follow the wall
            # clock, giving a 4h or 6h window for --length 5h across a clock change.
            end_at = (start_at.astimezone(dt.timezone.utc) + parse_length(length)).astimezone(tz)
    except OverflowError as exc:
        raise ReportError("the window falls outside the dates this script can represent") from exc
    if start_at.microsecond or end_at.microsecond:
        # Turns are stored to the millisecond and the report shows whole seconds,
        # so a finer boundary would be rounded silently: refuse it instead.
        raise ReportError("give the window's start and end to the whole second")
    # Compare instants, not wall-clock times: two times in the same zone compare
    # by local clock, so 01:30 PDT and 01:30 PST would look equal.
    if _epoch_ms(end_at) <= _epoch_ms(start_at):
        raise ReportError("the window's end must be after its start")
    return Window(start=start_at, end=end_at, tz_name=tz_name)


# --- store ------------------------------------------------------------------


def default_live_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / "opencode"


def refuse_live_store(db_path: Path, live_dir: Path) -> None:
    """Refuse a path inside OpenCode's live data directory, or a hard link to its
    opencode.db: read a copy instead."""
    try:
        db = db_path.resolve()
        live = live_dir.resolve()
    except (OSError, RuntimeError, ValueError) as exc:  # a symlink loop, or a NUL byte
        raise ReportError("cannot resolve the --db path (a symlink loop?)") from exc
    live_db = live / "opencode.db"
    try:
        hard_link = db.is_file() and live_db.is_file() and os.path.samefile(db, live_db)
    except OSError as exc:
        raise ReportError("cannot check whether the --db file is OpenCode's live database") from exc
    # No path in the message: error output is held to the same redaction as the report.
    if db == live or live in db.parents or hard_link:
        raise ReportError(
            "refusing to open a file inside OpenCode's live data directory, or a hard link to its "
            "database; copy opencode.db, opencode.db-wal and opencode.db-shm elsewhere and pass the copy"
        )


def _authorizer(read_log: list | None) -> Callable:
    def check(action, arg1, arg2, _db, _source):
        if action == sqlite3.SQLITE_READ:
            if read_log is not None:
                read_log.append(arg1)
            return sqlite3.SQLITE_OK if arg1 in ALLOWED_TABLES else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA:
            if arg1 == "table_info" and arg2 in ALLOWED_TABLES:
                return sqlite3.SQLITE_OK
            if arg1 == "query_only":
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    return check


def open_snapshot(
    db_path: Path,
    *,
    live_dir: Path | None = None,
    trace: Callable[[str], None] | None = None,
    read_log: list | None = None,
) -> sqlite3.Connection:
    """Open a snapshot copy read-only, with reads limited to ALLOWED_TABLES."""
    refuse_live_store(db_path, live_dir if live_dir is not None else default_live_dir())
    if not db_path.is_file():
        raise ReportError("no database file at the --db path")
    uri = db_path.resolve().as_uri() + "?mode=ro"  # resolve() succeeded in refuse_live_store
    try:
        con = sqlite3.connect(uri, uri=True)
        if trace is not None:
            con.set_trace_callback(trace)
        con.execute("PRAGMA query_only = ON")
        con.set_authorizer(_authorizer(read_log))
        con.execute("PRAGMA table_info(session_message)").fetchall()
    except sqlite3.DatabaseError as exc:
        raise ReportError(f"cannot read the --db file as an SQLite database: {exc}") from exc
    return con


def check_schema(con: sqlite3.Connection) -> None:
    missing = []
    for table, columns in REQUIRED_COLUMNS.items():
        present = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
        if not present:
            missing.append(f"table {table}")
            continue
        missing.extend(f"column {table}.{c}" for c in columns if c not in present)
    if missing:
        raise ReportError("the store lacks " + ", ".join(missing) + "; the schema has changed")


_COMPLETED = "json_extract(m.data, '$.time.completed')"
_HAS_COMPLETED = "json_type(m.data, '$.time.completed') IN ('integer', 'real')"
# Present but of the wrong type: $.time not an object, or $.time.completed not a
# number. json_type is NULL for an absent path, so absent values don't count here.
_BAD_TIME = (
    "json_type(m.data, '$.time') NOT IN ('object', 'null') "
    "OR json_type(m.data, '$.time.completed') NOT IN ('integer', 'real', 'null')"
)

COVERAGE_SQL = f"""
SELECT count(*),
       coalesce(sum(CASE WHEN {_HAS_COMPLETED} THEN 0 ELSE 1 END), 0),
       min(CASE WHEN {_HAS_COMPLETED} THEN {_COMPLETED} END),
       max(CASE WHEN {_HAS_COMPLETED} THEN {_COMPLETED} END),
       coalesce(sum(CASE WHEN {_BAD_TIME} THEN 1 ELSE 0 END), 0)
FROM session_message AS m
WHERE m.type = 'assistant'
  AND json_extract(m.data, '$.model.providerID') = :provider
"""

# The row's whole data value: absent (SQL NULL) or not a JSON object. Such a row
# can't be placed in a window or tied to a provider, so it is counted store-wide.
DATA_SQL = """
SELECT count(*)
FROM session_message AS m
WHERE m.type = 'assistant'
  AND (m.data IS NULL OR json_type(m.data) IS NOT 'object')
"""

TURNS_SQL = f"""
SELECT m.id,
       m.session_id,
       s.id IS NOT NULL,
       s.directory,
       json_type(m.data, '$.model'),
       json_type(m.data, '$.model.providerID'), json_extract(m.data, '$.model.providerID'),
       json_type(m.data, '$.model.id'), json_extract(m.data, '$.model.id'),
       json_type(m.data, '$.tokens'),
       json_type(m.data, '$.error'),
       json_type(m.data, '$.tokens.input'), json_extract(m.data, '$.tokens.input'),
       json_type(m.data, '$.tokens.cache.read'), json_extract(m.data, '$.tokens.cache.read'),
       json_type(m.data, '$.tokens.output'), json_extract(m.data, '$.tokens.output')
FROM session_message AS m
LEFT JOIN session_v2 AS s ON s.id = m.session_id
WHERE m.type = 'assistant'
  AND {_HAS_COMPLETED}
  AND {_COMPLETED} >= :start_ms
  AND {_COMPLETED} < :end_ms
"""

ABSENT = (None, "null")  # json_type of a missing path, or of a JSON null


def classify(directory: str | None, has_session: bool, marker: str) -> str:
    if not has_session or not directory or not directory.strip():
        return "unclassified"
    wanted = [p for p in marker.replace("\\", "/").split("/") if p]
    parts = [p for p in directory.replace("\\", "/").split("/") if p]
    for i in range(len(parts) - len(wanted) + 1):
        if parts[i : i + len(wanted)] == wanted:
            return "bakeoff"
    return "ordinary"


def read_snapshot(con: sqlite3.Connection, window: Window, bakeoff_marker: str, provider: str) -> Snapshot:
    """Run the store queries and check each turn; the window's bounds are set once.

    The module docstring lists each field's checks and the turns they apply to.
    """
    try:
        check_schema(con)
        (bad_data,) = con.execute(DATA_SQL).fetchone()
        rows_total, no_time, first, last, bad_time = con.execute(COVERAGE_SQL, {"provider": provider}).fetchone()
        rows = con.execute(TURNS_SQL, {"start_ms": window.start_ms, "end_ms": window.end_ms}).fetchall()
    except sqlite3.DatabaseError as exc:
        raise ReportError(f"reading the store failed: {exc}") from exc

    if bad_data:
        raise ReportError(
            f"{bad_data} assistant turn(s) in the store have no data or data that is not a JSON object; "
            "the schema has changed"
        )
    coverage = Coverage(rows_total, no_time, first, last)
    if not rows_total:
        raise ReportError(
            f"the store holds no assistant turn from provider {provider!r} ($.model.providerID)"
        )
    if bad_time:
        # A completed time of the wrong type can't be placed, so it may belong in any window.
        raise ReportError(
            f"$.time or $.time.completed has the wrong type on {bad_time} assistant turn(s) "
            f"from provider {provider!r}; the schema has changed"
        )
    if no_time == rows_total:
        raise ReportError(
            f"no assistant turn from provider {provider!r} has $.time.completed; the schema has changed"
        )

    turns: list[Turn] = []
    gaps: dict[str, int] = {}
    seen: set[str] = set()
    other_provider = no_provider = 0

    def gap(what: str) -> None:
        gaps[what] = gaps.get(what, 0) + 1

    for row in rows:
        (turn_id, chat_key, has_session, directory, model_type, pid_type, provider_id,
         mid_type, model_id, tokens_type, error_type) = row[:11]
        counters = list(zip(COUNTERS, zip(row[11::2], row[12::2])))
        if turn_id in seen:
            raise ReportError("an assistant turn appeared twice in the window query")
        seen.add(turn_id)
        # The provider decides whether the turn is reported, so its type is checked first.
        if model_type not in ABSENT + ("object",):
            gap("$.model is present but not an object")
            continue
        if pid_type not in ABSENT + ("text",):
            gap("$.model.providerID is present but not text")
            continue
        if pid_type in ABSENT:
            no_provider += 1
            continue
        if provider_id != provider:
            other_provider += 1
            continue
        if mid_type not in ABSENT + ("text",):
            gap("$.model.id is present but not text")
        if directory is not None and not isinstance(directory, str):
            gap("session_v2.directory is present but not text")
            continue
        values = {}
        has_counters = tokens_type == "object"
        if tokens_type in ABSENT:
            if error_type != "object":
                # Only an errored turn may lack a token record; anything else is drift.
                gap("no $.tokens object and no $.error object")
        elif not has_counters:
            gap("$.tokens is present but not an object")
        else:
            for (name, path), (jtype, value) in counters:
                # SQLite reports an integer past 64 bits as "integer" but returns a float.
                if jtype != "integer" or not isinstance(value, int) or value < 0:
                    gap(f"{path} missing or not a non-negative 64-bit integer")
                else:
                    values[name] = value
        model = f"{provider_id}/{model_id}" if mid_type == "text" and model_id else UNKNOWN_MODEL
        turns.append(
            Turn(
                turn_id=turn_id,
                chat_key=chat_key,
                cohort=classify(directory, bool(has_session), bakeoff_marker),
                model=model,
                has_counters=has_counters,
                fresh_input=values.get("fresh_input", 0),
                cache_read=values.get("cache_read", 0),
                output=values.get("output", 0),
            )
        )
    if gaps:
        detail = ", ".join(f"{what} on {n} turn(s)" for what, n in sorted(gaps.items()))
        raise ReportError(f"unexpected data in the window: {detail}; the schema has changed")
    if turns and not any(t.has_counters for t in turns):
        raise ReportError(
            f"none of the {len(turns)} assistant turns in the window has a token record ($.tokens)"
        )
    return Snapshot(turns=turns, coverage=coverage, other_provider_turns=other_provider, no_provider_turns=no_provider)


# --- report -----------------------------------------------------------------


def _sum(tallies: Iterable[Tally]) -> Tally:
    out = Tally()
    for t in tallies:
        for m in METRICS:
            setattr(out, m, getattr(out, m) + getattr(t, m))
    return out


def _share(chats: list[dict], top_n: int, rule: str) -> dict:
    top = chats[:top_n]
    numerator = sum(c["cache_read"] for c in top)
    denominator = sum(c["cache_read"] for c in chats)
    return {
        "rule": rule,
        "chats": [c["label"] for c in top],
        "cache_read": numerator,
        "denominator": denominator,
        "share": (numerator / denominator) if denominator else None,
    }


def _iso(ms: int | float | None, tz: dt.tzinfo) -> str | None:
    """Show a stored epoch-ms time; a number past the representable dates exits 2."""
    if ms is None:
        return None
    try:
        moment = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=ms)
        return moment.astimezone(tz).isoformat(timespec="milliseconds")
    except (OverflowError, ValueError) as exc:  # 1e18, a 64-bit extreme, or infinity
        raise ReportError(
            "a completed time in the store falls outside the dates this script can represent; "
            "the data has changed"
        ) from exc


def build_report(snapshot: Snapshot, window: Window, top_n: int, bakeoff_marker: str, provider: str) -> dict:
    turns = snapshot.turns
    tz = window.start.tzinfo
    total = Tally()
    by_chat: dict[str, Tally] = {}
    chat_cohort: dict[str, str] = {}
    by_model: dict[str, Tally] = {}
    by_cohort: dict[str, Tally] = {c: Tally() for c in COHORTS}
    for turn in turns:
        total.add(turn)
        by_chat.setdefault(turn.chat_key, Tally()).add(turn)
        chat_cohort[turn.chat_key] = turn.cohort
        by_model.setdefault(turn.model, Tally()).add(turn)
        by_cohort[turn.cohort].add(turn)

    reconciliation = {
        "chats": _sum(by_chat.values()).as_dict() == total.as_dict(),
        "models": _sum(by_model.values()).as_dict() == total.as_dict(),
        "cohorts": _sum(by_cohort.values()).as_dict() == total.as_dict(),
    }
    if not all(reconciliation.values()):
        raise ReportError(f"totals do not reconcile: {reconciliation}")

    # Rank chats; the label is the rank, and the chat key is not copied into the report
    # (test_output_is_redacted).
    ranked = sorted(
        by_chat,
        # The last element breaks ties; a chat key can be text or, from a BLOB, bytes,
        # so the type name comes first and text and bytes keys are not compared with each other.
        key=lambda k: (
            -by_chat[k].cache_read, -by_chat[k].turns, -by_chat[k].fresh_input, -by_chat[k].output,
            type(k).__name__, str(k),
        ),
    )
    width = max(2, len(str(len(ranked))))
    chats = [
        {"label": f"chat-{i:0{width}d}", "cohort": chat_cohort[k], **by_chat[k].as_dict()}
        for i, k in enumerate(ranked, start=1)
    ]
    models = [
        {"model": name, **tally.as_dict()}
        for name, tally in sorted(by_model.items(), key=lambda kv: (-kv[1].cache_read, kv[0]))
    ]

    cov = snapshot.coverage
    warnings: list[str] = []
    if not turns:
        warnings.append(f"No assistant turn from provider {provider} completed inside this window.")
    if snapshot.other_provider_turns:
        warnings.append(
            f"{snapshot.other_provider_turns} assistant turn(s) in the window are from other providers; "
            "they are left out of every table."
        )
    if snapshot.no_provider_turns:
        warnings.append(
            f"{snapshot.no_provider_turns} assistant turn(s) in the window record no provider "
            "($.model.providerID absent or null); they are left out of every table."
        )
    if total.turns_without_counters:
        warnings.append(
            f"{total.turns_without_counters} assistant turn(s) in the window have no token record "
            "(each has an error object); they count as turns and add nothing to the token sums."
        )
    if by_cohort["unclassified"].turns:
        warnings.append(
            f"{by_cohort['unclassified'].turns} assistant turn(s) belong to chats with no session row "
            "or an empty directory (cohort unclassified); they are in every total."
        )
    # read_snapshot has already failed if no turn from the provider has a completed time.
    if window.start_ms < cov.first_completed_ms:
        warnings.append(
            "The window starts before the store's first recorded assistant turn from the provider; "
            "turns from before that point are not in this store."
        )
    if window.end_ms > cov.last_completed_ms:
        warnings.append(
            "The window ends after the store's last recorded assistant turn from the provider; "
            "the window may not be complete in this snapshot."
        )
    if cov.without_completed_time:
        warnings.append(
            f"{cov.without_completed_time} assistant turn(s) from the provider in the store have no completed time "
            "(for example, still running) and cannot be placed in any window."
        )

    return {
        "report": "OpenCode usage by chat and model",
        "basis": BASIS,
        "window": {
            "timezone": window.tz_name,
            "start": window.start.isoformat(timespec="seconds"),
            "end": window.end.isoformat(timespec="seconds"),
            "start_utc": window.start.astimezone(dt.timezone.utc).isoformat(timespec="seconds"),
            "end_utc": window.end.astimezone(dt.timezone.utc).isoformat(timespec="seconds"),
            "length_seconds": (window.end_ms - window.start_ms) // 1000,
            "rule": "an assistant turn counts when its completed time is at or after start and before end",
        },
        "provider": {
            "id": provider,
            "headroom": "unknown",
            "reset": "unknown",
            "other_provider_turns_in_window": snapshot.other_provider_turns,
            "turns_without_provider_in_window": snapshot.no_provider_turns,
        },
        "aggregation": {
            "turn": "one session_message row with type 'assistant' from the provider",
            "chat": "one session_v2 row (sub-agent sessions are chats of their own)",
            "fresh_input": "$.tokens.input",
            "cache_read": "$.tokens.cache.read",
            "output": "$.tokens.output",
            "model": "$.model.providerID/$.model.id of each turn",
            # A custom marker is the caller's own path fragment, so only the default is shown.
            "bakeoff_marker": bakeoff_marker if bakeoff_marker == DEFAULT_BAKEOFF_MARKER else "(custom, not shown)",
        },
        "chats": chats,
        "models": models,
        "cohorts": [{"cohort": c, **by_cohort[c].as_dict()} for c in COHORTS],
        "total": total.as_dict(),
        "reconciliation": reconciliation,
        "top_share": {
            "n": top_n,
            "bakeoff_excluded": _share(
                [c for c in chats if c["cohort"] != "bakeoff"],
                top_n,
                f"Bake-off excluded: top {top_n} chats outside the bake-off cohort / cache reads outside it",
            ),
            "bakeoff_included": _share(
                chats, top_n, f"Bake-off included: top {top_n} of all chats / all cache reads"
            ),
        },
        "store_coverage": {
            "assistant_turns": cov.assistant_rows,
            "without_completed_time": cov.without_completed_time,
            "first_completed": _iso(cov.first_completed_ms, tz),
            "last_completed": _iso(cov.last_completed_ms, tz),
        },
        "warnings": warnings,
    }


# --- rendering --------------------------------------------------------------


def _table(headers: list[str], rows: list[list], right_from: int) -> list[str]:
    cells = [headers] + [[f"{v:,}" if isinstance(v, int) else str(v) for v in row] for row in rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    lines = []
    for r in cells:
        parts = [r[i].rjust(widths[i]) if i >= right_from else r[i].ljust(widths[i]) for i in range(len(r))]
        lines.append("  " + "  ".join(parts).rstrip())
    return lines


_COLS = ["turns", "no record", "fresh input", "cache reads", "output"]


def _metric_row(d: dict) -> list:
    return [d[m] for m in METRICS]


def _pct(share: float | None) -> str:
    return "n/a (no cache reads)" if share is None else f"{share * 100:.1f}%"


def _duration(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}h {minutes}m" + (f" {secs}s" if secs else "")


def render_text(report: dict) -> str:
    w = report["window"]
    lines = [
        f"OpenCode usage by chat and model, provider {report['provider']['id']} "
        "(read-only, from a snapshot copy of the local store)",
        f"Window: {w['start']} to {w['end']} ({w['timezone']}), {_duration(w['length_seconds'])}",
        f"        {w['start_utc']} to {w['end_utc']} (UTC)",
        f"        Rule: {w['rule']}.",
        f"Provider headroom: {report['provider']['headroom']}",
        f"Provider reset: {report['provider']['reset']}",
        report["basis"],
        "",
        "Per chat (local estimate; labels are ranks in this report and identify no chat)",
    ]
    if report["chats"]:
        lines += _table(
            ["chat", "cohort"] + _COLS,
            [[c["label"], c["cohort"]] + _metric_row(c) for c in report["chats"]],
            right_from=2,
        )
    else:
        lines.append("  (none)")
    lines += ["", "Per model (local estimate)"]
    if report["models"]:
        lines += _table(["model"] + _COLS, [[m["model"]] + _metric_row(m) for m in report["models"]], right_from=1)
    else:
        lines.append("  (none)")
    lines += ["", "Per cohort (local estimate)"]
    lines += _table(["cohort"] + _COLS, [[c["cohort"]] + _metric_row(c) for c in report["cohorts"]], right_from=1)
    lines += ["", "Total (local estimate)"]
    lines += _table(["", *_COLS], [["all"] + _metric_row(report["total"])], right_from=1)

    ts = report["top_share"]
    lines += ["", f"Top-{ts['n']} share of cache reads (local estimate)"]
    for key in ("bakeoff_excluded", "bakeoff_included"):
        s = ts[key]
        who = ", ".join(s["chats"]) or "no chats"
        lines.append(f"  {s['rule']}:")
        lines.append(f"    {who} = {s['cache_read']:,} of {s['denominator']:,} ({_pct(s['share'])})")

    lines += [
        "",
        "Reconciliation: per-chat, per-model and per-cohort sums equal the total; each turn counted once.",
    ]
    agg = report["aggregation"]
    lines += [
        "Aggregation: turn = " + agg["turn"] + "; chat = " + agg["chat"] + ";",
        f"  fresh input = {agg['fresh_input']}, cache reads = {agg['cache_read']}, output = {agg['output']};",
        f"  model = {agg['model']}; bake-off = directory has the segments {agg['bakeoff_marker']}.",
    ]
    cov = report["store_coverage"]
    lines.append(
        f"Store coverage for the provider: {cov['assistant_turns']:,} assistant turns; first completed {cov['first_completed']}, "
        f"last completed {cov['last_completed']}."
    )
    if report["warnings"]:
        lines += ["", "Notes:"] + [f"  - {msg}" for msg in report["warnings"]]
    return "\n".join(lines) + "\n"


# --- CLI --------------------------------------------------------------------


def run(argv: list[str] | None = None, *, live_dir: Path | None = None) -> str:
    parser = argparse.ArgumentParser(
        description="Report OpenCode Go usage by chat and model from a snapshot copy of opencode.db.",
    )
    parser.add_argument("--db", required=True, type=Path, help="path to a COPY of opencode.db (with its -wal and -shm beside it)")
    parser.add_argument("--tz", required=True, help="IANA timezone for the window, e.g. America/Los_Angeles")
    parser.add_argument("--start", required=True, help="window start, ISO 8601 (local time in --tz unless it has an offset)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--end", help="window end (exclusive), ISO 8601")
    group.add_argument("--length", help="window length, e.g. 5h, 6h, 90m")
    parser.add_argument("--top", type=int, default=3, help="N for the top-N cache-read share (default 3)")
    parser.add_argument("--bakeoff-marker", default=DEFAULT_BAKEOFF_MARKER, help="directory segments that mark the bake-off cohort")
    parser.add_argument("--provider", default=DEFAULT_PROVIDER, help=f"$.model.providerID to report (default {DEFAULT_PROVIDER})")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    if args.top < 1:
        raise ReportError("--top must be at least 1")
    if not [p for p in args.bakeoff_marker.replace("\\", "/").split("/") if p]:
        raise ReportError("--bakeoff-marker must name at least one directory segment")

    window = resolve_window(args.start, args.end, args.length, args.tz)
    con = open_snapshot(args.db, live_dir=live_dir)
    try:
        snapshot = read_snapshot(con, window, args.bakeoff_marker, args.provider)
    finally:
        con.close()
    report = build_report(snapshot, window, args.top, args.bakeoff_marker, args.provider)
    if args.format == "json":
        return json.dumps(report, indent=2) + "\n"
    return render_text(report)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.write(run(argv))
    except ReportError as exc:
        print(f"opencode_usage_report: error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
