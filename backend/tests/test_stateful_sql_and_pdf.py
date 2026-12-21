"""Tests for PDF SQL/Python/ambiguous detection and Stateful SQL Database Practical Mode."""

from app.services.pdf_service import detect_question_language
from app.services.sql_execution_service import execute_stateful_sql_script
from tests.test_assessment_system import _build_minimal_text_pdf


def test_pdf_language_detection_sql_python_and_ambiguous(client):
    assert (
        detect_question_language(
            "Create a students table using CREATE TABLE, INSERT INTO, UPDATE, ALTER TABLE, DELETE FROM, GROUP BY, ORDER BY, JOIN."
        )
        == "sql"
    )
    assert detect_question_language("Write a Python function def solve(nums): and print(result)") == "python"
    assert detect_question_language("Describe the algorithm in plain English with no code keywords.") == "needs_selection"

    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "PDF Teacher"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}

    # SQL PDF without CREATE TABLE (only SELECT/INSERT/UPDATE/ALTER/DELETE)
    sql_pdf = _build_minimal_text_pdf(
        "Question 1: Student Records. Problem Statement: Use INSERT INTO, UPDATE, ALTER TABLE, DELETE FROM, and GROUP BY."
    )
    r_sql = client.post(
        "/api/teacher/pdf/extract",
        files={"file": ("sql_only.pdf", sql_pdf, "application/pdf")},
        headers=t_hdr,
    )
    assert r_sql.status_code == 200
    assert r_sql.json()["extracted_questions"][0]["language"] == "sql"

    # Ambiguous PDF -> needs_selection
    amb_pdf = _build_minimal_text_pdf(
        "Question 1: Data Analysis. Problem Statement: Process the given records and compute the summary."
    )
    r_amb = client.post(
        "/api/teacher/pdf/extract",
        files={"file": ("ambiguous.pdf", amb_pdf, "application/pdf")},
        headers=t_hdr,
    )
    assert r_amb.status_code == 200
    assert r_amb.json()["extracted_questions"][0]["language"] == "needs_selection"


def test_stateful_sql_security_blocks_dangerous_operations():
    for bad_sql in [
        "ATTACH DATABASE ':memory:' AS extra;",
        "DETACH DATABASE main;",
        "PRAGMA table_info(students);",
        "SELECT load_extension('evil.so');",
    ]:
        res = execute_stateful_sql_script(bad_sql)
        assert res.error != ""


def test_student_database_management_full_stateful_workflow(client):
    """End-to-end test of the 'Student Database Management' stateful SQL practical assessment."""
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "SQL Prof"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "Student One", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "Student Database Management", "duration_minutes": 45},
        headers=t_hdr,
    )
    aid = a_resp.json()["id"]

    rules = [
        {
            "type": "table_exists",
            "label": "Create students table",
            "table_name": "students",
            "points": 2,
            "is_hidden": False,
        },
        {
            "type": "column_exists",
            "label": "Add email column via ALTER TABLE",
            "table_name": "students",
            "column_name": "email",
            "points": 2,
            "is_hidden": False,
        },
        {
            "type": "row_count",
            "label": "Delete student 105 leaving 4 rows",
            "table_name": "students",
            "expected_count": 4,
            "points": 2,
            "is_hidden": True,
        },
        {
            "type": "query_check",
            "label": "Bala mark updated to 80",
            "query": "SELECT mark FROM students WHERE student_id = 102",
            "expected": {"columns": ["mark"], "rows": [[80.0]]},
            "points": 2,
            "is_hidden": True,
        },
        {
            "type": "query_check",
            "label": "Divya email updated & Karthik city Chennai",
            "query": "SELECT email, city FROM students WHERE student_id IN (103, 104) ORDER BY student_id",
            "expected": {
                "columns": ["email", "city"],
                "rows": [["divya@example.com", "Thanjavur"], [None, "Chennai"]],
            },
            "require_order": True,
            "points": 2,
            "is_hidden": True,
        },
    ]

    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Student Database Management",
            "difficulty": "Medium",
            "language": "sql",
            "sql_execution_mode": "stateful_database_task",
            "problem_statement": "Create students table, insert 5 records, update, alter, delete, and query.",
            "sql_validation_rules": rules,
            "points": 10,
        },
        headers=t_hdr,
    )
    assert q_resp.status_code == 200
    qid = q_resp.json()["id"]
    assert q_resp.json()["language"] == "sql"
    assert q_resp.json()["sql_execution_mode"] == "stateful_database_task"

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]

    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    # Workspace never leaks hidden validation rules
    ws = client.get(f"/api/student/assessments/{aid}/workspace", headers=s_hdr)
    assert ws.status_code == 200
    assert "divya@example.com" not in ws.text

    # Run partial script (CREATE + INSERT only) -> verifies fresh DB and table snapshot
    partial_sql = """
    CREATE TABLE students (
        student_id INTEGER PRIMARY KEY,
        student_name TEXT NOT NULL,
        department TEXT,
        age INTEGER,
        mark REAL,
        city TEXT
    );
    INSERT INTO students VALUES
        (101, 'Arun', 'AI&DS', 20, 85, 'Trichy'),
        (102, 'Bala', 'CSE', 19, 72, 'Chennai'),
        (103, 'Divya', 'AI&DS', 21, 91, 'Thanjavur'),
        (104, 'Karthik', 'ECE', 20, 65, 'Kumbakonam'),
        (105, 'Meena', 'CSE', 19, 78, 'Chennai');
    SELECT * FROM students WHERE mark >= 80;
    """
    run_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": partial_sql},
        headers=s_hdr,
    )
    assert run_r.status_code == 200
    assert run_r.json()["execution_mode"] == "sql_stateful"
    assert len(run_r.json()["query_results"]) == 1
    assert len(run_r.json()["query_results"][0]["rows"]) == 2
    assert len(run_r.json()["statement_messages"]) == 3
    assert "created" in run_r.json()["statement_messages"][0].lower()
    assert "inserted" in run_r.json()["statement_messages"][1].lower()
    assert "select" in run_r.json()["statement_messages"][2].lower()
    assert run_r.json()["stateful_tables"][0]["table_name"] == "students"
    assert len(run_r.json()["stateful_tables"][0]["rows"]) == 5

    # Run again -> must NOT fail with "table students already exists" (fresh DB reset!)
    run_r2 = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": partial_sql},
        headers=s_hdr,
    )
    assert run_r2.status_code == 200 and not run_r2.json()["is_error"]

    # Submit partial -> gets 2/10 pts (only table_exists passed)
    sub_part = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": partial_sql},
        headers=s_hdr,
    )
    assert sub_part.status_code == 200
    assert sub_part.json()["score"] == 2.0
    assert sub_part.json()["status_label"] == "Partially Accepted – 2/10 points"
    assert sub_part.json()["hidden_passed"] == 0
    assert sub_part.json()["hidden_total"] == 3
    assert "divya@example.com" not in sub_part.text

    # Submit complete 12-task solution -> 10/10 pts
    full_sql = partial_sql + """
    UPDATE students SET mark = 80 WHERE student_id = 102;
    UPDATE students SET city = 'Chennai' WHERE student_id = 104;
    ALTER TABLE students ADD COLUMN email TEXT;
    UPDATE students SET email = 'divya@example.com' WHERE student_id = 103;
    SELECT department, COUNT(*) AS total FROM students GROUP BY department;
    DELETE FROM students WHERE student_id = 105;
    SELECT * FROM students;
    SELECT COUNT(*) AS total_students, AVG(mark) AS avg_mark FROM students;
    """
    sub_full = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": full_sql},
        headers=s_hdr,
    )
    assert sub_full.status_code == 200
    assert sub_full.json()["score"] == 10.0
    assert sub_full.json()["status_label"] == "Accepted – 10/10 points"
    assert sub_full.json()["passed_test_cases"] == 5
    assert sub_full.json()["hidden_passed"] == 3
    assert len(sub_full.json()["query_results"]) == 4
    assert len(sub_full.json()["statement_messages"]) == 11

    # Run full 8-step SQL workflow -> returns multiple SELECT results & messages
    run_full = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": full_sql},
        headers=s_hdr,
    )
    assert run_full.status_code == 200
    assert len(run_full.json()["query_results"]) == 4
    assert len(run_full.json()["statement_messages"]) == 11


def test_structured_content_reconstructs_stacked_pdf_tables_and_parts():
    from app.services.content_parser import parse_structured_content

    raw = """You are given a task to create and manage a student database. Write SQL statements to create the required table,
insert the given records, display data, update student details, delete a record, and perform the requested searches.
Part A – Create the Table (5 marks)
Create a table named students with the following columns:
Column
Data type
Constraint
student_id
INTEGER
PRIMARY KEY
student_name
TEXT
NOT NULL
department
TEXT
NOT NULL
age
INTEGER
Must be greater than 15
mark
REAL
Must be between 0 and 100
city
TEXT
Optional
Part B – Insert the Records (10 marks)
Insert all the following records into the students table:
student_id
student_name
department
age
mark
city
101
Arun
AI&DS
20
85
Trichy
102
Bala
CSE
19
72
Chennai
KODETEST   SQL Practical Assessment
Page 2
Part C – Perform the Tasks (25 marks)
1. Display all student records in ascending order of student_id. (3 marks)
2. Display only the student_name and mark of students who scored 80 or above. (3 marks)
Important Instructions
  Use SQLite-compatible SQL syntax.
  Execute the tasks in order.
End of Question Paper"""

    sc = parse_structured_content(raw)
    assert len(sc["overview"]) == 1
    assert "KODETEST" not in raw or all("KODETEST" not in p["title"] for p in sc["parts"])
    assert len(sc["tables"]) == 2
    assert sc["tables"][0]["columns"] == ["Column", "Data type", "Constraint"]
    assert len(sc["tables"][0]["rows"]) == 6
    assert sc["tables"][1]["columns"] == ["student_id", "student_name", "department", "age", "mark", "city"]
    assert len(sc["tables"][1]["rows"]) == 2
    assert len(sc["parts"]) == 3
    assert len(sc["parts"][2]["items"]) == 2
    assert len(sc["instructions"]) == 2


def test_stateful_sql_submit_without_validation_rules_awards_zero():
    from app.services.sql_execution_service import execute_stateful_sql_script

    res = execute_stateful_sql_script(
        "CREATE TABLE t (id INTEGER PRIMARY KEY); INSERT INTO t VALUES (1); SELECT * FROM t;",
        validation_rules=[],
        max_points=50,
    )
    assert not res.error
    assert res.weighted_score == 0.0
    assert len(res.query_results) == 1
    assert len(res.statement_messages) == 3


def test_sql_run_exact_five_students_script_never_returns_wrong_answer(client):
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "T Run"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "S Run", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "Student Records Run Regression", "duration_minutes": 30},
        headers=t_hdr,
    )
    assert a_resp.status_code in (200, 201)
    aid = a_resp.json()["id"]

    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Student Records Management System",
            "description": "Create table and insert 5 students",
            "language": "sql",
            "sql_execution_mode": "read_only_query",
            "points": 50,
            "test_cases": [],
        },
        headers=t_hdr,
    )
    assert q_resp.status_code in (200, 201)
    qid = q_resp.json()["id"]

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    assert pub.status_code == 200
    code = pub.json()["access_code"]

    join_r = client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    assert join_r.status_code == 200
    start_r = client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)
    assert start_r.status_code == 200

    script = """CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    student_name TEXT NOT NULL,
    department TEXT NOT NULL,
    age INTEGER,
    mark REAL,
    city TEXT
);

INSERT INTO students VALUES
(101, 'Arun', 'AI&DS', 20, 85, 'Trichy'),
(102, 'Bala', 'CSE', 19, 72, 'Chennai'),
(103, 'Divya', 'AI&DS', 21, 91, 'Thanjavur'),
(104, 'Karthik', 'ECE', 20, 65, 'Kumbakonam'),
(105, 'Meena', 'CSE', 19, 78, 'Chennai');

SELECT * FROM students;"""

    run_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": script},
        headers=s_hdr,
    )
    assert run_r.status_code == 200
    body = run_r.json()
    assert body["status_description"] != "Wrong Answer"
    assert not body["is_error"]
    assert body["execution_mode"] == "sql_stateful"
    assert len(body["query_results"]) == 1
    assert body["query_results"][0]["columns"] == [
        "student_id",
        "student_name",
        "department",
        "age",
        "mark",
        "city",
    ]
    assert len(body["query_results"][0]["rows"]) == 5
    assert body["query_results"][0]["rows"][0][1] == "Arun"
    assert body["query_results"][0]["rows"][4][1] == "Meena"
    assert len(body["statement_messages"]) == 3
    assert len(body["stateful_tables"]) == 1


def test_student_records_50_mark_submit_scoring_and_partial_deductions(client):
    from app.services.pdf_service import STUDENT_RECORDS_50_VALIDATION_RULES

    assert sum(r["points"] for r in STUDENT_RECORDS_50_VALIDATION_RULES) == 50.0
    assert len(STUDENT_RECORDS_50_VALIDATION_RULES) == 14

    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "T50"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "S50", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "Student Records 50-Mark", "duration_minutes": 45},
        headers=t_hdr,
    )
    aid = a_resp.json()["id"]
    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Student Records Management System",
            "description": "50-mark stateful SQL",
            "language": "sql",
            "sql_execution_mode": "stateful_database_task",
            "sql_validation_rules": STUDENT_RECORDS_50_VALIDATION_RULES,
            "points": 50,
        },
        headers=t_hdr,
    )
    assert q_resp.status_code == 200
    qid = q_resp.json()["id"]

    # Also create an unconfigured 50-mark question (empty validation rules)
    q_empty = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Empty Rules Question",
            "description": "No rules",
            "language": "sql",
            "sql_execution_mode": "stateful_database_task",
            "sql_validation_rules": [],
            "points": 50,
        },
        headers=t_hdr,
    )
    qid_empty = q_empty.json()["id"]

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]
    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    create_and_insert = """
    CREATE TABLE students (
        student_id INTEGER PRIMARY KEY,
        student_name TEXT NOT NULL,
        department TEXT NOT NULL,
        age INTEGER,
        mark REAL,
        city TEXT
    );
    INSERT INTO students VALUES
        (101, 'Arun', 'AI&DS', 20, 85, 'Trichy'),
        (102, 'Bala', 'CSE', 19, 72, 'Chennai'),
        (103, 'Divya', 'AI&DS', 21, 91, 'Thanjavur'),
        (104, 'Karthik', 'ECE', 20, 65, 'Kumbakonam'),
        (105, 'Meena', 'CSE', 19, 78, 'Chennai');
    """
    full_50_sql = create_and_insert + """
    SELECT * FROM students ORDER BY student_id;
    SELECT student_name, mark FROM students WHERE mark >= 80;
    UPDATE students SET mark = 80 WHERE student_id = 102;
    UPDATE students SET city = 'Chennai' WHERE student_id = 104;
    ALTER TABLE students ADD COLUMN email TEXT;
    UPDATE students SET email = 'divya@example.com' WHERE student_id = 103;
    SELECT department, COUNT(*) FROM students GROUP BY department;
    DELETE FROM students WHERE student_id = 105;
    SELECT * FROM students WHERE age >= 20;
    SELECT MAX(mark) FROM students;
    SELECT * FROM students;
    SELECT COUNT(*) FROM students;
    SELECT ROUND(AVG(mark), 2) FROM students;
    SELECT student_name, department FROM students ORDER BY mark DESC LIMIT 1;
    """

    # 1. Empty validation rules must NOT return Accepted (0/50)
    r_empty = client.post(
        f"/api/student/assessments/{aid}/questions/{qid_empty}/submit",
        json={"source_code": full_50_sql},
        headers=s_hdr,
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["score"] == 0.0
    assert not r_empty.json()["status_label"].startswith("Accepted")

    # 2. Missing CREATE TABLE -> Runtime Error, 0/50
    r_no_tbl = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": "SELECT 1;"},
        headers=s_hdr,
    )
    assert r_no_tbl.status_code == 200
    assert r_no_tbl.json()["score"] == 0.0

    # 3. Missing INSERT records (CREATE TABLE only) -> 5/50 (Part A only)
    r_create_only = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={
            "source_code": (
                "CREATE TABLE students (student_id INTEGER PRIMARY KEY, student_name TEXT, "
                "department TEXT, age INTEGER, mark REAL, city TEXT);"
            )
        },
        headers=s_hdr,
    )
    assert r_create_only.status_code == 200
    assert r_create_only.json()["score"] == 5.0
    assert r_create_only.json()["status_label"] == "Partially Accepted – 5/50 points"

    # 4. Missing ALTER TABLE / email (did updates and delete, skipped ALTER & email update) -> 41/50 (loses 4 + 5)
    no_alter_sql = create_and_insert + """
    UPDATE students SET mark = 80 WHERE student_id = 102;
    UPDATE students SET city = 'Chennai' WHERE student_id = 104;
    DELETE FROM students WHERE student_id = 105;
    """
    r_no_alter = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": no_alter_sql},
        headers=s_hdr,
    )
    assert r_no_alter.status_code == 200
    assert r_no_alter.json()["score"] == 41.0

    # 5. Incorrect UPDATE (Bala's mark stays 72 instead of 80) -> loses 6 pts (mark=80) + 2 pts (avg=80.25) = 42/50
    bad_update_sql = create_and_insert + """
    UPDATE students SET city = 'Chennai' WHERE student_id = 104;
    ALTER TABLE students ADD COLUMN email TEXT;
    UPDATE students SET email = 'divya@example.com' WHERE student_id = 103;
    DELETE FROM students WHERE student_id = 105;
    """
    r_bad_upd = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": bad_update_sql},
        headers=s_hdr,
    )
    assert r_bad_upd.status_code == 200
    assert r_bad_upd.json()["score"] == 42.0

    # 6. Incorrect DELETE (student 105 NOT deleted) -> loses 2(del)+3(dept)+2(cnt)+2(avg) = 9 pts -> 41/50
    no_del_sql = create_and_insert + """
    UPDATE students SET mark = 80 WHERE student_id = 102;
    UPDATE students SET city = 'Chennai' WHERE student_id = 104;
    ALTER TABLE students ADD COLUMN email TEXT;
    UPDATE students SET email = 'divya@example.com' WHERE student_id = 103;
    """
    r_no_del = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": no_del_sql},
        headers=s_hdr,
    )
    assert r_no_del.status_code == 200
    assert r_no_del.json()["score"] == 41.0

    # 7. Fully correct 50-mark SQL script -> 50/50 Accepted
    r_full = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": full_50_sql},
        headers=s_hdr,
    )
    assert r_full.status_code == 200
    assert r_full.json()["score"] == 50.0
    assert r_full.json()["max_score"] == 50
    assert r_full.json()["passed_test_cases"] == 14
    assert r_full.json()["total_test_cases"] == 14
    assert r_full.json()["status_label"] == "Accepted – 50/50 points"
    assert "divya@example.com" not in str(r_full.json()["validation_results"])


def test_employee_records_50_mark_auto_rule_generation_persistence_and_scoring(client):
    emp_problem = """Create and manage an employee database. Write SQL statements to create the table, insert records, display data,
update employee details, add a new column, delete a record, and perform the requested searches.
Part A – Create the Table (5 marks)
Create a table named employees with the following columns:
Column
Data type
Constraint
employee_id
INTEGER
PRIMARY KEY
employee_name
TEXT
NOT NULL
department
TEXT
NOT NULL
age
INTEGER
Must be greater than 18
salary
REAL
Must be greater than 0
city
TEXT
Optional
Part B – Insert the Records (10 marks)
Insert all the following records into the employees table:
employee_id
employee_name
department
age
salary
city
201
Anand
IT
24
35000
Trichy
202
Priya
HR
26
30000
Chennai
203
Rahul
IT
25
42000
Madurai
204
Divya
Finance
27
38000
Salem
205
Kumar
HR
23
28000
Chennai
Part C – Perform the Tasks (25 marks)
3. Change Priya's salary to 33,000. (3 marks)
4. Update the city of employee_id 204 to 'Chennai'. (3 marks)
5. Add a new column named email with TEXT data type. (3 marks)
6. Set Divya's email to 'divya@example.com'. (3 marks)
7. Display the number of employees in each department. (3 marks)
8. Delete the record of the employee whose employee_id is 205. (2 marks)
9. Display all employees whose age is greater than or equal to 25. (2 marks)
Part D – Final Verification (10 marks)"""

    client.post("/api/auth/teacher/register", json={"id_token": "valid-token-teacher-1", "name": "Emp Teacher"})
    client.post("/api/auth/profile", json={"id_token": "valid-token-user-1", "name": "Emp Student", "mobile": "9876543210"})
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post("/api/teacher/assessments", json={"title": "sql final test", "duration_minutes": 45}, headers=t_hdr)
    aid = a_resp.json()["id"]

    # Create WITHOUT passing sql_validation_rules -> backend must auto-generate & persist 14 rules totaling 50
    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Employee Records Management System",
            "description": emp_problem,
            "problem_statement": emp_problem,
            "language": "sql",
            "sql_execution_mode": "stateful_database_task",
            "points": 50,
        },
        headers=t_hdr,
    )
    assert q_resp.status_code == 200
    qid = q_resp.json()["id"]
    assert len(q_resp.json()["sql_validation_rules"]) == 14
    assert sum(r["points"] for r in q_resp.json()["sql_validation_rules"]) == 50.0

    # Edit question title -> rules must persist
    upd = client.patch(
        f"/api/teacher/assessments/{aid}/questions/{qid}",
        json={"title": "Employee Records Management System v2"},
        headers=t_hdr,
    )
    assert upd.status_code == 200
    assert len(upd.json()["sql_validation_rules"]) == 14

    # Re-fetch teacher assessment (simulates refresh/re-login) -> rules persist
    refetched = client.get(f"/api/teacher/assessments/{aid}", headers=t_hdr)
    assert refetched.status_code == 200
    assert len(refetched.json()["questions"][0]["sql_validation_rules"]) == 14

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]
    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    base_sql = """
    CREATE TABLE employees (
        employee_id INTEGER PRIMARY KEY,
        employee_name TEXT NOT NULL,
        department TEXT NOT NULL,
        age INTEGER,
        salary REAL,
        city TEXT
    );
    INSERT INTO employees VALUES
        (201, 'Anand', 'IT', 24, 35000, 'Trichy'),
        (202, 'Priya', 'HR', 26, 30000, 'Chennai'),
        (203, 'Rahul', 'IT', 25, 42000, 'Madurai'),
        (204, 'Divya', 'Finance', 27, 38000, 'Salem'),
        (205, 'Kumar', 'HR', 23, 28000, 'Chennai');
    """
    full_sql = base_sql + """
    UPDATE employees SET salary = 33000 WHERE employee_id = 202;
    UPDATE employees SET city = 'Chennai' WHERE employee_id = 204;
    ALTER TABLE employees ADD COLUMN email TEXT;
    UPDATE employees SET email = 'divya@example.com' WHERE employee_id = 204;
    DELETE FROM employees WHERE employee_id = 205;
    SELECT * FROM employees;
    """

    # Complete solution -> 50/50
    r_ok = client.post(f"/api/student/assessments/{aid}/questions/{qid}/submit", json={"source_code": full_sql}, headers=s_hdr)
    assert r_ok.status_code == 200
    assert r_ok.json()["score"] == 50.0
    assert r_ok.json()["passed_test_cases"] == 14
    assert r_ok.json()["status_label"] == "Accepted – 50/50 points"

    # Missing CREATE TABLE -> 0/50
    r_no_tbl = client.post(f"/api/student/assessments/{aid}/questions/{qid}/submit", json={"source_code": "SELECT 1;"}, headers=s_hdr)
    assert r_no_tbl.json()["score"] == 0.0

    # Missing INSERT -> 5/50
    r_no_ins = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": "CREATE TABLE employees (employee_id INT, employee_name TEXT, department TEXT, age INT, salary REAL, city TEXT);"},
        headers=s_hdr,
    )
    assert r_no_ins.json()["score"] == 5.0

    # Incorrect UPDATE (Priya salary not updated) -> loses salary + avg marks (< 50)
    r_bad_upd = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": base_sql + "UPDATE employees SET city='Chennai' WHERE employee_id=204; ALTER TABLE employees ADD COLUMN email TEXT; UPDATE employees SET email='divya@example.com' WHERE employee_id=204; DELETE FROM employees WHERE employee_id=205;"},
        headers=s_hdr,
    )
    assert 0.0 < r_bad_upd.json()["score"] < 50.0

    # Missing ALTER TABLE/email -> loses email column + divya email (< 50)
    r_no_alt = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": base_sql + "UPDATE employees SET salary=33000 WHERE employee_id=202; UPDATE employees SET city='Chennai' WHERE employee_id=204; DELETE FROM employees WHERE employee_id=205;"},
        headers=s_hdr,
    )
    assert 0.0 < r_no_alt.json()["score"] < 50.0

    # Missing DELETE -> loses delete + count + avg + dept counts (< 50)
    r_no_del = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": base_sql + "UPDATE employees SET salary=33000 WHERE employee_id=202; UPDATE employees SET city='Chennai' WHERE employee_id=204; ALTER TABLE employees ADD COLUMN email TEXT; UPDATE employees SET email='divya@example.com' WHERE employee_id=204;"},
        headers=s_hdr,
    )
    assert 0.0 < r_no_del.json()["score"] < 50.0
