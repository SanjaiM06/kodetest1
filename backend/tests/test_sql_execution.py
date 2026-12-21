"""Comprehensive real SQLite execution, security, comparison, and SQL assessment workflow tests."""

from app.services.sql_execution_service import (
    SqlTableResult,
    compare_sql_results,
    execute_single_sql_testcase,
)
from tests.test_assessment_system import _build_minimal_text_pdf

EMPLOYEES_SCHEMA = [
    {
        "table_name": "employees",
        "columns": [
            {"name": "id", "type": "INTEGER"},
            {"name": "name", "type": "TEXT"},
            {"name": "dept_id", "type": "INTEGER"},
            {"name": "salary", "type": "INTEGER"},
        ],
        "sample_rows": [
            [1, "Arun", 10, 60000],
            [2, "Bala", 20, 45000],
            [3, "Kumar", 10, 75000],
            [4, "Divya", 20, None],
        ],
    },
    {
        "table_name": "departments",
        "columns": [
            {"name": "id", "type": "INTEGER"},
            {"name": "dept_name", "type": "TEXT"},
        ],
        "sample_rows": [
            [10, "IT"],
            [20, "HR"],
        ],
    },
]


def test_sql_execution_features_real_sqlite():
    # Basic SELECT + WHERE + ORDER BY
    res, err, _ = execute_single_sql_testcase(
        "SELECT name, salary FROM employees WHERE salary > 50000 ORDER BY salary DESC;",
        EMPLOYEES_SCHEMA,
        None,
    )
    assert err == ""
    assert res is not None
    assert res.columns == ["name", "salary"]
    assert res.rows == [["Kumar", 75000], ["Arun", 60000]]

    # JOIN + GROUP BY + COUNT/SUM/AVG/MIN/MAX
    res_agg, err_agg, _ = execute_single_sql_testcase(
        """
        SELECT d.dept_name, COUNT(e.id) AS cnt, SUM(e.salary) AS total_sal,
               AVG(e.salary) AS avg_sal, MIN(e.salary) AS min_sal, MAX(e.salary) AS max_sal
        FROM departments d
        JOIN employees e ON e.dept_id = d.id
        GROUP BY d.dept_name
        """,
        EMPLOYEES_SCHEMA,
        None,
    )
    assert err_agg == ""
    assert res_agg is not None
    assert len(res_agg.rows) == 2

    # DISTINCT + NULL handling + Subquery
    res_sub, err_sub, _ = execute_single_sql_testcase(
        "SELECT DISTINCT dept_id FROM employees WHERE salary IS NOT NULL AND salary >= (SELECT MAX(salary) FROM employees);",
        EMPLOYEES_SCHEMA,
        None,
    )
    assert err_sub == ""
    assert res_sub is not None and res_sub.rows == [[10]]

    # Empty result
    res_empty, err_empty, _ = execute_single_sql_testcase(
        "SELECT name FROM employees WHERE salary > 999999;",
        EMPLOYEES_SCHEMA,
        None,
    )
    assert err_empty == ""
    assert res_empty is not None and res_empty.rows == []

    # Syntax error
    res_bad, err_bad, _ = execute_single_sql_testcase(
        "SELEC * FORM employees;",
        EMPLOYEES_SCHEMA,
        None,
    )
    assert res_bad is None and "SQL Error" in err_bad


def test_sql_result_comparison_rules():
    exp = SqlTableResult(columns=["name", "dept_id"], rows=[["Arun", 10], ["Arun", 10], ["Bala", 20]])
    # Order-independent preserves duplicate counts
    act_reordered = SqlTableResult(columns=["NAME", "dept_id"], rows=[["Bala", 20], ["Arun", 10], ["Arun", 10]])
    assert compare_sql_results(act_reordered, exp, require_order=False) is True
    assert compare_sql_results(act_reordered, exp, require_order=True) is False

    # Missing duplicate fails
    act_missing_dup = SqlTableResult(columns=["name", "dept_id"], rows=[["Arun", 10], ["Bala", 20]])
    assert compare_sql_results(act_missing_dup, exp, require_order=False) is False

    # Wrong column name fails
    act_wrong_col = SqlTableResult(columns=["emp_name", "dept_id"], rows=[["Arun", 10], ["Arun", 10], ["Bala", 20]])
    assert compare_sql_results(act_wrong_col, exp, require_order=False) is False


def test_sql_security_restrictions_real_sqlite():
    dangerous_queries = [
        "INSERT INTO employees VALUES (5, 'Evil', 10, 99999);",
        "UPDATE employees SET salary = 0;",
        "DELETE FROM employees;",
        "DROP TABLE employees;",
        "ALTER TABLE employees ADD COLUMN hacked TEXT;",
        "CREATE TABLE evil (x INT);",
        "ATTACH DATABASE ':memory:' AS extra;",
        "PRAGMA table_info(employees);",
        "SELECT load_extension('evil.so');",
        "SELECT * FROM employees; DROP TABLE employees;",
    ]
    for q in dangerous_queries:
        res, err, _ = execute_single_sql_testcase(q, EMPLOYEES_SCHEMA, None)
        assert res is None and err != "", f"Expected rejection for: {q}"

    # Infinite / expensive recursive query timeout
    res_timeout, err_timeout, _ = execute_single_sql_testcase(
        "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt) SELECT * FROM cnt;",
        EMPLOYEES_SCHEMA,
        None,
        time_limit_ms=250,
    )
    assert res_timeout is None and ("Time Limit Exceeded" in err_timeout or "exceeded" in err_timeout.lower() or "maximum" in err_timeout.lower())

    # Excessive result size (> 1000 rows)
    res_rows, err_rows, _ = execute_single_sql_testcase(
        "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt WHERE x < 1500) SELECT * FROM cnt;",
        EMPLOYEES_SCHEMA,
        None,
        time_limit_ms=2000,
    )
    assert res_rows is None and "1000" in err_rows


def test_sql_assessment_end_to_end_and_hidden_protection(client):
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "SQL Teacher"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "SQL Student", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "SQL Midterm", "duration_minutes": 30},
        headers=t_hdr,
    )
    aid = a_resp.json()["id"]

    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Employees Salary > 50000",
            "difficulty": "Easy",
            "language": "sql",
            "problem_statement": "Select name and salary of employees earning more than 50000.",
            "sql_schema": [
                {
                    "table_name": "employees",
                    "columns": [
                        {"name": "id", "type": "INTEGER"},
                        {"name": "name", "type": "TEXT"},
                        {"name": "salary", "type": "INTEGER"},
                    ],
                    "sample_rows": [[1, "Arun", 60000], [2, "Bala", 45000], [3, "Kumar", 75000]],
                }
            ],
            "points": 30,
            "test_cases": [
                {
                    "is_hidden": False,
                    "weight": 1.0,
                    "sql_expected": {"columns": ["name", "salary"], "rows": [["Arun", 60000], ["Kumar", 75000]]},
                },
                {
                    "is_hidden": True,
                    "weight": 2.0,
                    "sql_seed": [{"table_name": "employees", "rows": [[1, "SecretEmp", 90000], [2, "LowEmp", 30000]]}],
                    "sql_expected": {"columns": ["name", "salary"], "rows": [["SecretEmp", 90000]]},
                },
            ],
        },
        headers=t_hdr,
    )
    assert q_resp.status_code == 200
    qid = q_resp.json()["id"]
    assert q_resp.json()["language"] == "sql"

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]

    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    # Workspace never exposes hidden seed/expected data
    ws = client.get(f"/api/student/assessments/{aid}/workspace", headers=s_hdr)
    assert ws.status_code == 200
    assert "SecretEmp" not in ws.text

    # Run executes public case only
    run_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": "SELECT name, salary FROM employees WHERE salary > 50000;"},
        headers=s_hdr,
    )
    assert run_r.status_code == 200
    assert run_r.json()["execution_mode"] == "sql"
    assert run_r.json()["passed_count"] == 1
    assert run_r.json()["total_count"] == 1

    # Partial wrong query (hardcodes Arun/Kumar) passes public (weight 1) but fails hidden (weight 2) -> 10.0 pts
    hardcoded_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": "SELECT name, salary FROM employees WHERE name IN ('Arun', 'Kumar');"},
        headers=s_hdr,
    )
    assert hardcoded_r.status_code == 200
    assert hardcoded_r.json()["passed_test_cases"] == 1
    assert hardcoded_r.json()["hidden_passed"] == 0
    assert hardcoded_r.json()["hidden_total"] == 1
    assert hardcoded_r.json()["score"] == 10.0
    assert "SecretEmp" not in hardcoded_r.text

    # Real query passes all -> 30.0 pts
    sub_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": "SELECT name, salary FROM employees WHERE salary > 50000;"},
        headers=s_hdr,
    )
    assert sub_r.status_code == 200
    assert sub_r.json()["passed_test_cases"] == 2
    assert sub_r.json()["hidden_passed"] == 1
    assert sub_r.json()["score"] == 30.0


def test_sql_pdf_extraction(client):
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "SQL Teacher"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    pdf_bytes = _build_minimal_text_pdf(
        "Question 1: High Earners. CREATE TABLE employees (id INTEGER, name TEXT, salary INTEGER). Problem Statement: Write a SQL query to select name."
    )
    resp = client.post(
        "/api/teacher/pdf/extract",
        files={"file": ("sql_exam.pdf", pdf_bytes, "application/pdf")},
        headers=t_hdr,
    )
    assert resp.status_code == 200
    drafts = resp.json()["extracted_questions"]
    assert len(drafts) >= 1
    assert drafts[0]["language"] == "sql"
    assert drafts[0]["sql_schema"][0]["table_name"] == "employees"
