"""Isolated, read-only SQLite execution and result comparison service for SQL assessments."""

from collections import Counter
from dataclasses import dataclass
import json
import math
import re
import sqlite3
import time
from typing import Any

MAX_SQL_ROWS = 1000
_ALLOWED_TYPES = {"INTEGER", "INT", "TEXT", "REAL", "FLOAT", "NUMERIC", "BOOLEAN", "BLOB", "DATE", "DATETIME", "VARCHAR"}
_BLOCKED_FUNCTIONS = {"load_extension"}


@dataclass
class SqlTableResult:
    columns: list[str]
    rows: list[list[Any]]


@dataclass
class SqlCaseResult:
    index: int
    is_hidden: bool
    seed_tables: list[dict[str, Any]]
    expected_table: SqlTableResult
    actual_table: SqlTableResult | None
    passed: bool
    error: str
    execution_time_ms: int
    weight: float


@dataclass
class SqlRunSummary:
    results: list[SqlCaseResult]
    passed_count: int
    total_count: int
    weighted_score: float
    total_time_ms: int
    status_description: str


def _quote_ident(name: str) -> str:
    clean = (name or "").strip()
    if not clean:
        raise ValueError("SQL identifier cannot be empty.")
    return '"' + clean.replace('"', '""') + '"'


def _sanitize_col_type(col_type: str) -> str:
    upper = (col_type or "TEXT").strip().upper().split("(")[0].strip()
    return upper if upper in _ALLOWED_TYPES else "TEXT"


def _strip_comments_and_check_single_stmt(query: str) -> str:
    q = (query or "").strip()
    if not q:
        raise ValueError("SQL query cannot be empty.")
    # Remove single-line and block comments for statement splitting check
    no_block = re.sub(r"/\*.*?\*/", " ", q, flags=re.DOTALL)
    no_comments = re.sub(r"--[^\n]*", " ", no_block)
    # Remove string literals before checking semicolons
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", no_comments)
    parts = [p.strip() for p in no_strings.split(";") if p.strip()]
    if len(parts) > 1:
        raise PermissionError("Only a single SQL SELECT statement is allowed per execution.")
    return q.rstrip().rstrip(";").strip()


def _readonly_authorizer(action: int, arg1: str | None, arg2: str | None, _db: str | None, _view: str | None) -> int:
    """Allow strictly read-only SELECT queries; deny all DDL/DML/ATTACH/PRAGMA/extensions."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        if arg2 and arg2.lower() in _BLOCKED_FUNCTIONS:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _normalize_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bool):
        return ("bool", val)
    if isinstance(val, int):
        return ("num", float(val))
    if isinstance(val, float):
        if math.isnan(val):
            return ("nan", "nan")
        return ("num", round(val, 6))
    return ("str", str(val))


def _normalize_row(row: list[Any]) -> tuple[Any, ...]:
    return tuple(_normalize_cell(cell) for cell in row)


def compare_sql_results(
    actual: SqlTableResult,
    expected: SqlTableResult,
    require_order: bool = False,
) -> bool:
    """
    Compare actual SQLite result against expected table:
    - Column count and column names (case-insensitive) must match in exact column order.
    - If require_order=True, row order must match exactly.
    - If require_order=False, compares multiset of rows (preserving duplicate row counts).
    - Handles NULLs, int/float equivalence, and empty results.
    """
    if len(actual.columns) != len(expected.columns):
        return False
    if [c.strip().lower() for c in actual.columns] != [c.strip().lower() for c in expected.columns]:
        return False

    actual_norm = [_normalize_row(r) for r in actual.rows]
    expected_norm = [_normalize_row(r) for r in expected.rows]

    if require_order:
        return actual_norm == expected_norm
    return Counter(actual_norm) == Counter(expected_norm)


def execute_single_sql_testcase(
    student_query: str,
    schema_tables: list[dict[str, Any]],
    seed_override: list[dict[str, Any]] | None,
    time_limit_ms: int = 2000,
) -> tuple[SqlTableResult | None, str, int]:
    """
    Create a fresh isolated in-memory SQLite DB, load teacher schema & testcase rows,
    enable strict read-only authorizer + progress timeout, and run student_query.
    """
    started = time.perf_counter()
    conn = sqlite3.connect(":memory:", isolation_level=None)
    try:
        # 1. Create teacher-defined tables & seed data before read-only mode
        seed_map = {
            str(item.get("table_name", "")).strip(): item.get("rows", [])
            for item in (seed_override or [])
            if item.get("table_name")
        }

        for tbl in schema_tables:
            tname = str(tbl.get("table_name", "")).strip()
            cols = tbl.get("columns", [])
            if not tname or not cols:
                continue
            col_defs = ", ".join(
                f"{_quote_ident(str(c['name']))} {_sanitize_col_type(str(c.get('type', 'TEXT')))}"
                for c in cols
                if str(c.get("name", "")).strip()
            )
            conn.execute(f"CREATE TABLE {_quote_ident(tname)} ({col_defs});")

            rows_to_insert = seed_map.get(tname, tbl.get("sample_rows", []))
            if rows_to_insert:
                placeholders = ", ".join(["?"] * len(cols))
                col_names = ", ".join(_quote_ident(str(c["name"])) for c in cols)
                sql_ins = f"INSERT INTO {_quote_ident(tname)} ({col_names}) VALUES ({placeholders});"
                conn.executemany(sql_ins, rows_to_insert)
        conn.commit()

        # 2. Enforce strict read-only mode, progress timeout, and authorizer
        clean_query = _strip_comments_and_check_single_stmt(student_query)
        conn.execute("PRAGMA query_only = ON;")

        deadline = time.monotonic() + max(0.2, time_limit_ms / 1000.0)

        def _progress() -> int:
            if time.monotonic() > deadline:
                return 1  # Abort query execution
            return 0

        conn.set_progress_handler(_progress, 5000)
        conn.set_authorizer(_readonly_authorizer)

        cursor = conn.execute(clean_query)
        if cursor.description is None:
            raise PermissionError("Only read-only SELECT queries that return a result set are allowed.")

        columns = [desc[0] for desc in cursor.description]
        fetched = cursor.fetchmany(MAX_SQL_ROWS + 1)
        if len(fetched) > MAX_SQL_ROWS:
            raise ValueError(f"Query returned more than the maximum allowed {MAX_SQL_ROWS} rows.")

        rows = [list(r) for r in fetched]
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return SqlTableResult(columns=columns, rows=rows), "", elapsed_ms
    except sqlite3.OperationalError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        msg = str(exc)
        if "interrupted" in msg.lower():
            return None, f"Time Limit Exceeded ({time_limit_ms} ms).", elapsed_ms
        if "not authorized" in msg.lower() or "attempt to write a readonly database" in msg.lower():
            return None, f"Security Error: Disallowed SQL operation ({msg}).", elapsed_ms
        return None, f"SQL Error: {msg}", elapsed_ms
    except sqlite3.DatabaseError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return None, f"SQL Error: {exc}", elapsed_ms
    except (PermissionError, ValueError) as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return None, str(exc), elapsed_ms
    finally:
        conn.close()


def run_sql_test_cases(
    student_query: str,
    schema_tables: list[dict[str, Any]],
    test_cases: list[Any],
    max_points: int,
    require_order: bool = False,
    time_limit_ms: int = 2000,
) -> SqlRunSummary:
    """Execute student SQL query across a list of SQL TestCase ORM objects."""
    results: list[SqlCaseResult] = []
    passed_count = 0
    total_time_ms = 0
    total_weight = sum(float(getattr(tc, "weight", 1.0) or 1.0) for tc in test_cases)
    passed_weight = 0.0

    for idx, tc in enumerate(test_cases):
        try:
            seed_override = json.loads(getattr(tc, "sql_seed_json", "[]") or "[]")
        except json.JSONDecodeError:
            seed_override = []
        try:
            exp_raw = json.loads(getattr(tc, "sql_expected_json", "{}") or "{}")
        except json.JSONDecodeError:
            exp_raw = {}

        expected_table = SqlTableResult(
            columns=list(exp_raw.get("columns", [])),
            rows=[list(r) for r in exp_raw.get("rows", [])],
        )

        # Build effective tables snapshot for public testcase display
        seed_map = {
            str(item.get("table_name", "")).strip(): item.get("rows", [])
            for item in (seed_override or [])
            if item.get("table_name")
        }
        effective_tables = [
            {
                "table_name": t.get("table_name", ""),
                "columns": t.get("columns", []),
                "rows": seed_map.get(str(t.get("table_name", "")).strip(), t.get("sample_rows", [])),
            }
            for t in schema_tables
        ]

        actual_table, err_msg, elapsed_ms = execute_single_sql_testcase(
            student_query=student_query,
            schema_tables=schema_tables,
            seed_override=seed_override,
            time_limit_ms=time_limit_ms,
        )
        total_time_ms += elapsed_ms

        passed = False
        if not err_msg and actual_table is not None:
            passed = compare_sql_results(actual_table, expected_table, require_order=require_order)

        weight = float(getattr(tc, "weight", 1.0) or 1.0)
        if passed:
            passed_count += 1
            passed_weight += weight

        results.append(
            SqlCaseResult(
                index=idx,
                is_hidden=bool(tc.is_hidden),
                seed_tables=effective_tables,
                expected_table=expected_table,
                actual_table=actual_table,
                passed=passed,
                error=err_msg,
                execution_time_ms=elapsed_ms,
                weight=weight,
            )
        )

    weighted_score = (
        round((passed_weight / total_weight) * max_points, 2) if total_weight > 0 else 0.0
    )
    all_passed = passed_count == len(test_cases) and len(test_cases) > 0
    first_err = next((r.error for r in results if r.error), "")
    status_desc = (
        "Accepted"
        if all_passed
        else (first_err.split(":")[0] if first_err else "Wrong Answer")
    )

    return SqlRunSummary(
        results=results,
        passed_count=passed_count,
        total_count=len(test_cases),
        weighted_score=weighted_score,
        total_time_ms=total_time_ms,
        status_description=status_desc,
    )


# =============================================================================
# STATEFUL SQL DATABASE TASK EXECUTION (DDL + DML + SELECT SEQUENTIAL)
# =============================================================================

MAX_STATEFUL_STATEMENTS = 60

_STATEFUL_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_RECURSIVE,
    sqlite3.SQLITE_INSERT,
    sqlite3.SQLITE_UPDATE,
    sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_CREATE_TABLE,
    sqlite3.SQLITE_CREATE_INDEX,
    sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_DROP_TABLE,
    sqlite3.SQLITE_DROP_INDEX,
    sqlite3.SQLITE_DROP_VIEW,
    sqlite3.SQLITE_ALTER_TABLE,
}


@dataclass
class StatefulTableSnapshot:
    table_name: str
    columns: list[str]
    rows: list[list[Any]]


@dataclass
class StatefulRuleResult:
    label: str
    type: str
    passed: bool
    points: float
    max_points: float
    is_hidden: bool
    details: str = ""


@dataclass
class StatefulSqlRunResult:
    query_results: list[SqlTableResult]
    final_tables: list[StatefulTableSnapshot]
    statement_messages: list[str]
    validation_results: list[StatefulRuleResult]
    passed_count: int
    total_count: int
    hidden_passed: int
    hidden_total: int
    weighted_score: float
    error: str
    error_line: int | None
    execution_time_ms: int


def _stateful_authorizer(
    action: int, arg1: str | None, arg2: str | None, _db: str | None, _view: str | None
) -> int:
    """Allow DDL/DML/SELECT on the isolated in-memory DB; block ATTACH, PRAGMA, VTABLE, load_extension."""
    if action in _STATEFUL_ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        if arg2 and arg2.lower() in _BLOCKED_FUNCTIONS:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _split_sql_statements_with_lines(script: str) -> list[tuple[str, int]]:
    """
    Split a SQL script into (statement_text, start_line_1based) tuples,
    respecting single/double quotes and '--' / '/* */' comments.
    """
    statements: list[tuple[str, int]] = []
    n = len(script)
    i = 0
    line = 1
    stmt_start = 0
    stmt_start_line = 1
    has_code = False

    while i < n:
        ch = script[i]

        # Track line numbers
        if ch == "\n":
            line += 1
            i += 1
            continue

        # Single-line comment
        if ch == "-" and i + 1 < n and script[i + 1] == "-":
            while i < n and script[i] != "\n":
                i += 1
            continue

        # Block comment
        if ch == "/" and i + 1 < n and script[i + 1] == "*":
            i += 2
            while i < n - 1 and not (script[i] == "*" and script[i + 1] == "/"):
                if script[i] == "\n":
                    line += 1
                i += 1
            i += 2
            continue

        # Single or double quoted string/identifier
        if ch in ("'", '"'):
            if not has_code:
                stmt_start_line = line
                has_code = True
            quote = ch
            i += 1
            while i < n:
                if script[i] == "\n":
                    line += 1
                if script[i] == quote:
                    if i + 1 < n and script[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue

        if ch == ";":
            raw_stmt = script[stmt_start:i].strip()
            if raw_stmt and has_code:
                statements.append((raw_stmt, stmt_start_line))
            i += 1
            stmt_start = i
            has_code = False
            stmt_start_line = line
            continue

        if not ch.isspace() and not has_code:
            stmt_start_line = line
            has_code = True

        i += 1

    tail = script[stmt_start:].strip()
    if tail and has_code:
        statements.append((tail, stmt_start_line))

    return statements


def _inspect_database_tables(conn: sqlite3.Connection) -> list[StatefulTableSnapshot]:
    """Inspect all user-created tables and their current rows."""
    tables: list[StatefulTableSnapshot] = []
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid;"
    )
    table_names = [row[0] for row in cur.fetchall()]
    for tname in table_names:
        data_cur = conn.execute(f"SELECT * FROM {_quote_ident(tname)} LIMIT 100;")
        cols = [d[0] for d in data_cur.description] if data_cur.description else []
        rows = [list(r) for r in data_cur.fetchall()]
        tables.append(StatefulTableSnapshot(table_name=tname, columns=cols, rows=rows))
    return tables


def _evaluate_validation_rules(
    conn: sqlite3.Connection,
    rules: list[dict[str, Any]],
    max_points: int,
) -> tuple[list[StatefulRuleResult], int, int, int, int, float]:
    results: list[StatefulRuleResult] = []
    passed_count = 0
    hidden_passed = 0
    hidden_total = 0
    total_weight = sum(float(r.get("points", 1.0) or 1.0) for r in rules)
    passed_weight = 0.0

    for r in rules:
        rtype = r.get("type", "table_exists")
        label = r.get("label") or rtype
        is_hidden = bool(r.get("is_hidden", False))
        rule_pts = float(r.get("points", 1.0) or 1.0)
        passed = False
        details = ""

        try:
            if rtype == "table_exists":
                tname = str(r.get("table_name", "")).strip()
                row = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND LOWER(name)=LOWER(?);",
                    (tname,),
                ).fetchone()
                passed = row is not None
                details = f"Table '{tname}' {'found' if passed else 'not found'}."
            elif rtype == "column_exists":
                tname = str(r.get("table_name", "")).strip()
                raw_cname = str(r.get("column_name", "")).strip()
                required_cols = [c.strip().lower() for c in raw_cname.split(",") if c.strip()]
                cols = [
                    row[1].lower()
                    for row in conn.execute(f"PRAGMA table_info({_quote_ident(tname)});").fetchall()
                ]
                passed = bool(required_cols) and all(c in cols for c in required_cols)
                details = (
                    f"Column(s) '{raw_cname}' in '{tname}' {'found' if passed else 'not found'}."
                )
            elif rtype == "row_count":
                tname = str(r.get("table_name", "")).strip()
                exp_cnt = int(r.get("expected_count", 0))
                cnt = conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(tname)};").fetchone()[0]
                passed = cnt == exp_cnt
                details = f"Row count in '{tname}': {cnt} (expected {exp_cnt})."
            elif rtype == "query_check":
                q = str(r.get("query", "")).strip().rstrip(";")
                exp_raw = r.get("expected") or {}
                exp_table = SqlTableResult(
                    columns=list(exp_raw.get("columns", [])),
                    rows=[list(row) for row in exp_raw.get("rows", [])],
                )
                conn.set_authorizer(_readonly_authorizer)
                try:
                    q_cur = conn.execute(q)
                    act_cols = [d[0] for d in q_cur.description] if q_cur.description else []
                    act_rows = [list(row) for row in q_cur.fetchmany(MAX_SQL_ROWS)]
                    act_table = SqlTableResult(columns=act_cols, rows=act_rows)
                    passed = compare_sql_results(
                        act_table,
                        exp_table,
                        require_order=bool(r.get("require_order", False)),
                    )
                    details = "Matched expected query result." if passed else "Query result did not match."
                finally:
                    conn.set_authorizer(None)
        except Exception as exc:
            passed = False
            details = str(exc)

        if passed:
            passed_count += 1
            passed_weight += rule_pts
        if is_hidden:
            hidden_total += 1
            if passed:
                hidden_passed += 1

        results.append(
            StatefulRuleResult(
                label=label,
                type=rtype,
                passed=passed,
                points=rule_pts if passed else 0.0,
                max_points=rule_pts,
                is_hidden=is_hidden,
                details=details,
            )
        )

    weighted_score = (
        round((passed_weight / total_weight) * max_points, 2) if total_weight > 0 else 0.0
    )
    return results, passed_count, len(rules), hidden_passed, hidden_total, weighted_score


def execute_stateful_sql_script(
    student_script: str,
    validation_rules: list[dict[str, Any]] | None = None,
    max_points: int = 10,
    time_limit_ms: int = 2000,
) -> StatefulSqlRunResult:
    """
    Create a fresh, completely empty in-memory SQLite database, execute all
    student SQL statements sequentially, inspect the resulting database tables,
    and optionally evaluate teacher validation rules.
    """
    started = time.perf_counter()
    if not (student_script or "").strip():
        return StatefulSqlRunResult(
            query_results=[],
            final_tables=[],
            statement_messages=[],
            validation_results=[],
            passed_count=0,
            total_count=len(validation_rules or []),
            hidden_passed=0,
            hidden_total=0,
            weighted_score=0.0,
            error="SQL script cannot be empty.",
            error_line=1,
            execution_time_ms=0,
        )

    statements = _split_sql_statements_with_lines(student_script)
    if not statements:
        return StatefulSqlRunResult(
            query_results=[],
            final_tables=[],
            statement_messages=[],
            validation_results=[],
            passed_count=0,
            total_count=len(validation_rules or []),
            hidden_passed=0,
            hidden_total=0,
            weighted_score=0.0,
            error="No executable SQL statements found.",
            error_line=1,
            execution_time_ms=0,
        )

    if len(statements) > MAX_STATEFUL_STATEMENTS:
        return StatefulSqlRunResult(
            query_results=[],
            final_tables=[],
            statement_messages=[],
            validation_results=[],
            passed_count=0,
            total_count=len(validation_rules or []),
            hidden_passed=0,
            hidden_total=0,
            weighted_score=0.0,
            error=f"Exceeded maximum allowed {MAX_STATEFUL_STATEMENTS} SQL statements.",
            error_line=statements[MAX_STATEFUL_STATEMENTS][1],
            execution_time_ms=0,
        )

    conn = sqlite3.connect(":memory:", isolation_level=None)
    query_results: list[SqlTableResult] = []
    final_tables: list[StatefulTableSnapshot] = []
    statement_messages: list[str] = []
    err_msg = ""
    err_line: int | None = None

    try:
        deadline = time.monotonic() + max(0.2, time_limit_ms / 1000.0)

        def _progress() -> int:
            if time.monotonic() > deadline:
                return 1
            return 0

        conn.set_progress_handler(_progress, 5000)
        conn.set_authorizer(_stateful_authorizer)

        for stmt_idx, (stmt_sql, start_line) in enumerate(statements, start=1):
            try:
                cur = conn.execute(stmt_sql)
                upper_stmt = stmt_sql.lstrip().upper()
                if cur.description is not None:
                    cols = [d[0] for d in cur.description]
                    fetched = cur.fetchmany(MAX_SQL_ROWS + 1)
                    if len(fetched) > MAX_SQL_ROWS:
                        err_msg = f"Query returned more than the maximum allowed {MAX_SQL_ROWS} rows."
                        err_line = start_line
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): Error - {err_msg}")
                        break
                    rows = [list(r) for r in fetched]
                    query_results.append(SqlTableResult(columns=cols, rows=rows))
                    statement_messages.append(
                        f"Statement {stmt_idx} (line {start_line}): SELECT returned {len(rows)} row(s)."
                    )
                else:
                    rc = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
                    if upper_stmt.startswith("CREATE TABLE"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): Table created successfully.")
                    elif upper_stmt.startswith("ALTER TABLE"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): Table altered successfully.")
                    elif upper_stmt.startswith("DROP TABLE"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): Table dropped.")
                    elif upper_stmt.startswith("INSERT"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): {rc} row(s) inserted.")
                    elif upper_stmt.startswith("UPDATE"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): {rc} row(s) updated.")
                    elif upper_stmt.startswith("DELETE"):
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): {rc} row(s) deleted.")
                    else:
                        statement_messages.append(f"Statement {stmt_idx} (line {start_line}): Executed successfully.")
            except sqlite3.OperationalError as exc:
                msg = str(exc)
                err_line = start_line
                if "interrupted" in msg.lower():
                    err_msg = f"Time Limit Exceeded ({time_limit_ms} ms)."
                elif "not authorized" in msg.lower():
                    err_msg = f"Security Error: Disallowed SQL operation ({msg})."
                else:
                    err_msg = f"SQL Error (line {start_line}): {msg}"
                statement_messages.append(f"Statement {stmt_idx} (line {start_line}): {err_msg}")
                break
            except sqlite3.DatabaseError as exc:
                err_line = start_line
                err_msg = f"SQL Error (line {start_line}): {exc}"
                statement_messages.append(f"Statement {stmt_idx} (line {start_line}): {err_msg}")
                break

        conn.commit()
        conn.set_authorizer(None)
        final_tables = _inspect_database_tables(conn)

        val_results: list[StatefulRuleResult] = []
        passed_cnt = 0
        total_cnt = len(validation_rules or [])
        hid_passed = 0
        hid_total = 0
        score = 0.0

        if validation_rules is not None:
            (
                val_results,
                passed_cnt,
                total_cnt,
                hid_passed,
                hid_total,
                score,
            ) = _evaluate_validation_rules(conn, validation_rules, max_points)
            # Never award marks if no validation rules exist or script had no valid operations
            if total_cnt == 0:
                score = 0.0

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return StatefulSqlRunResult(
            query_results=query_results,
            final_tables=final_tables,
            statement_messages=statement_messages,
            validation_results=val_results,
            passed_count=passed_cnt,
            total_count=total_cnt,
            hidden_passed=hid_passed,
            hidden_total=hid_total,
            weighted_score=score,
            error=err_msg,
            error_line=err_line,
            execution_time_ms=elapsed_ms,
        )
    finally:
        conn.close()
