"""Comprehensive Python & SQL end-to-end and feature verification tests."""

import io
import json
import subprocess
import sys

from app.services.judge0_service import Judge0Result
from app.services.sql_execution_service import (
    MAX_SQL_ROWS,
    execute_stateful_sql_script,
)


def _local_python_runner(code: str, stdin: str = "") -> Judge0Result:
    """Execute Python locally inside tests with timeout to verify real Python logic & harness."""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            input=stdin,
            text=True,
            capture_output=True,
            timeout=2.0,
        )
        if proc.returncode != 0:
            return Judge0Result(
                token="local-err",
                status_id=11,
                stdout=proc.stdout,
                stderr=proc.stderr,
                compile_output="",
                status_description="Runtime Error (NZEC)",
                time="0.020",
                memory=1024,
                is_error=True,
            )
        return Judge0Result(
            token="local-ok",
            status_id=3,
            stdout=proc.stdout,
            stderr=proc.stderr,
            compile_output="",
            status_description="Accepted",
            time="0.015",
            memory=1024,
            is_error=False,
        )
    except subprocess.TimeoutExpired:
        return Judge0Result(
            token="local-tle",
            status_id=5,
            stdout="",
            stderr="Time Limit Exceeded",
            compile_output="",
            status_description="Time Limit Exceeded",
            time="2.000",
            memory=1024,
            is_error=True,
        )


def test_python_stdio_e2e_run_submit_and_features(client, monkeypatch):
    async def fake_exec(code: str, stdin: str = ""):
        return _local_python_runner(code, stdin)

    monkeypatch.setattr("app.services.student_assessment_service.execute_python_via_judge0", fake_exec)

    client.post("/api/auth/teacher/register", json={"id_token": "valid-token-teacher-1", "name": "Py Teacher"})
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "Py Student", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "Python E2E Assessment", "duration_minutes": 30},
        headers=t_hdr,
    )
    aid = a_resp.json()["id"]

    # Stdio question with multiple inputs, loops, OOP, sorting, partial & hidden cases
    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Sum and Sort Scores",
            "description": "Read N and N numbers, print sum and sorted list.",
            "language": "python",
            "execution_mode": "stdio",
            "points": 20,
            "test_cases": [
                {"input_data": "3\n30 10 20\n", "expected_output": "60\n10 20 30", "is_hidden": False, "weight": 1.0},
                {"input_data": "4\n5 1 4 2\n", "expected_output": "12\n1 2 4 5", "is_hidden": True, "weight": 1.0},
            ],
        },
        headers=t_hdr,
    )
    qid = q_resp.json()["id"]
    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]

    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    # 1. Run simple print + OOP + recursion + dicts/lists
    oop_code = (
        "class Acc:\n"
        "    def __init__(self, x): self.x = x\n"
        "def fact(n): return 1 if n <= 1 else n * fact(n - 1)\n"
        "d = {'a': 1}\n"
        "print(Acc(fact(4)).x, d['a'])\n"
    )
    r_oop = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": oop_code, "stdin": ""},
        headers=s_hdr,
    )
    assert r_oop.status_code == 200
    assert r_oop.json()["stdout"].strip() == "24 1"
    assert not r_oop.json()["is_error"]

    # 2. Run syntax error -> reports error cleanly
    r_syn = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": "def bad(:\n    pass\n", "stdin": ""},
        headers=s_hdr,
    )
    assert r_syn.status_code == 200
    assert r_syn.json()["is_error"]
    assert "SyntaxError" in r_syn.json()["stderr"]

    # 3. Run runtime error -> reports ZeroDivisionError
    r_rt = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": "x = 1 / 0\n", "stdin": ""},
        headers=s_hdr,
    )
    assert r_rt.status_code == 200
    assert r_rt.json()["is_error"]
    assert "ZeroDivisionError" in r_rt.json()["stderr"]

    # 4. Run infinite loop timeout
    r_to = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": "while True:\n    pass\n", "stdin": ""},
        headers=s_hdr,
    )
    assert r_to.status_code == 200
    assert r_to.json()["is_error"]
    assert "Time Limit" in r_to.json()["status_description"]

    # 5. Run with multiple input lines
    valid_stdio = (
        "n = int(input())\n"
        "nums = list(map(int, input().split()))\n"
        "print(sum(nums))\n"
        "print(' '.join(map(str, sorted(nums))))\n"
    )
    r_in = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": valid_stdio, "stdin": "3\n30 10 20\n"},
        headers=s_hdr,
    )
    assert r_in.status_code == 200
    assert r_in.json()["stdout"].strip() == "60\n10 20 30"

    # 6. Submit partial answer (passes public case 1 only, fails hidden case 2) -> 10/20
    partial_stdio = (
        "n = int(input())\n"
        "nums = list(map(int, input().split()))\n"
        "if n == 3:\n"
        "    print(60)\n"
        "    print('10 20 30')\n"
        "else:\n"
        "    print(0)\n"
    )
    s_part = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": partial_stdio},
        headers=s_hdr,
    )
    assert s_part.status_code == 200
    assert s_part.json()["score"] == 10.0
    assert s_part.json()["status_label"] == "Partially Accepted – 10/20 points"

    # 7. Submit full answer -> 20/20 Accepted
    s_full = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": valid_stdio},
        headers=s_hdr,
    )
    assert s_full.status_code == 200
    assert s_full.json()["score"] == 20.0
    assert s_full.json()["passed_test_cases"] == 2
    assert s_full.json()["total_test_cases"] == 2
    assert s_full.json()["status_label"] == "Accepted – 20/20 points"


def test_sql_advanced_features_joins_ctes_having_constraints_and_limits():
    # JOINs (INNER + LEFT), GROUP BY + HAVING, CTEs, subqueries, CASE, NULLs, constraints
    script = """
    CREATE TABLE departments (
        dept_id INTEGER PRIMARY KEY,
        dept_name TEXT NOT NULL UNIQUE
    );
    CREATE TABLE staff (
        staff_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        dept_id INTEGER,
        salary REAL
    );
    INSERT INTO departments VALUES (1, 'AI&DS'), (2, 'CSE'), (3, 'ECE');
    INSERT INTO staff VALUES
        (10, 'Arun', 1, 90000),
        (11, 'Bala', 1, 80000),
        (12, 'Divya', 2, 70000),
        (13, 'Meena', NULL, 60000);

    -- INNER JOIN + GROUP BY + HAVING
    SELECT d.dept_name, COUNT(s.staff_id) AS emp_cnt, SUM(s.salary) AS total_sal
    FROM departments d
    INNER JOIN staff s ON d.dept_id = s.dept_id
    GROUP BY d.dept_name
    HAVING COUNT(s.staff_id) >= 2;

    -- LEFT JOIN + NULL handling + CASE
    SELECT s.name, COALESCE(d.dept_name, 'Unassigned') AS dept,
           CASE WHEN s.salary >= 80000 THEN 'Senior' ELSE 'Junior' END AS tier
    FROM staff s
    LEFT JOIN departments d ON s.dept_id = d.dept_id
    ORDER BY s.staff_id;

    -- CTE + Subquery
    WITH high_earners AS (
        SELECT name, salary FROM staff WHERE salary > (SELECT AVG(salary) FROM staff)
    )
    SELECT name FROM high_earners ORDER BY name;
    """
    res = execute_stateful_sql_script(script)
    assert res.error == ""
    assert len(res.query_results) == 3
    # Result 1: AI&DS with 2 staff and 170000.0
    assert res.query_results[0].rows == [["AI&DS", 2, 170000.0]]
    # Result 2: LEFT JOIN + COALESCE + CASE
    assert res.query_results[1].rows == [
        ["Arun", "AI&DS", "Senior"],
        ["Bala", "AI&DS", "Senior"],
        ["Divya", "CSE", "Junior"],
        ["Meena", "Unassigned", "Junior"],
    ]
    # Result 3: CTE + Subquery (avg=75000 -> Arun, Bala)
    assert res.query_results[2].rows == [["Arun"], ["Bala"]]

    # Invalid SQL reports line number & meaningful error
    bad = execute_stateful_sql_script("CREATE TABLE x (id INT);\nSELECT * FROM missing_tbl;")
    assert bad.error != ""
    assert bad.error_line == 2
    assert "missing_tbl" in bad.error

    # Timeout protection via recursive CTE
    inf = execute_stateful_sql_script(
        "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM cnt) SELECT COUNT(*) FROM cnt;",
        time_limit_ms=250,
    )
    assert inf.error != ""

    # Excessive output (> MAX_SQL_ROWS) protection
    big = execute_stateful_sql_script(
        f"WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM cnt WHERE x < {MAX_SQL_ROWS + 50}) SELECT x FROM cnt;"
    )
    assert big.error != ""
    assert str(MAX_SQL_ROWS) in big.error
