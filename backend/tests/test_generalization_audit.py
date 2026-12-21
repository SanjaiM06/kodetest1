"""Generalization audit tests: 5 distinct newly created Python questions & 5 distinct newly created SQL questions."""

import json
import subprocess
import sys

from app.services.judge0_service import Judge0Result


def _local_python_runner(code: str, stdin: str = "") -> Judge0Result:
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
                token="gen-err",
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
            token="gen-ok",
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
            token="gen-tle",
            status_id=5,
            stdout="",
            stderr="Time Limit Exceeded",
            compile_output="",
            status_description="Time Limit Exceeded",
            time="2.000",
            memory=1024,
            is_error=True,
        )


def test_five_distinct_newly_created_python_questions_run_and_submit(client, monkeypatch):
    async def fake_exec(code: str, stdin: str = ""):
        return _local_python_runner(code, stdin)

    monkeypatch.setattr("app.services.student_assessment_service.execute_python_via_judge0", fake_exec)
    monkeypatch.setattr("app.services.harness_service.execute_python_via_judge0", fake_exec)

    client.post("/api/auth/teacher/register", json={"id_token": "valid-token-teacher-1", "name": "Gen Py Teacher"})
    client.post("/api/auth/profile", json={"id_token": "valid-token-user-1", "name": "Gen Py Student", "mobile": "9876543210"})
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post("/api/teacher/assessments", json={"title": "Python Generalization 5Q", "duration_minutes": 60}, headers=t_hdr)
    aid = a_resp.json()["id"]

    questions_spec = [
        # Q1: function (list[int] -> int)
        {
            "payload": {
                "title": "Max Subarray Sum",
                "description": "Return maximum contiguous subarray sum.",
                "language": "python",
                "execution_mode": "function",
                "function_name": "max_subarray",
                "function_params": [{"name": "nums", "type": "list[int]"}],
                "return_type": "int",
                "points": 10,
                "test_cases": [
                    {"input_args": {"nums": [-2, 1, -3, 4, -1, 2, 1, -5, 4]}, "expected_output": 6, "is_hidden": False, "weight": 1.0},
                    {"input_args": {"nums": [-5, -1, -8]}, "expected_output": -1, "is_hidden": True, "weight": 1.0},
                ],
            },
            "code": (
                "def max_subarray(nums):\n"
                "    best = cur = nums[0]\n"
                "    for x in nums[1:]:\n"
                "        cur = max(x, cur + x)\n"
                "        best = max(best, cur)\n"
                "    return best\n"
            ),
            "stdin": "",
        },
        # Q2: function (str, str -> bool)
        {
            "payload": {
                "title": "Valid Anagram",
                "description": "Return True if s1 and s2 are anagrams.",
                "language": "python",
                "execution_mode": "function",
                "function_name": "is_anagram",
                "function_params": [{"name": "s1", "type": "str"}, {"name": "s2", "type": "str"}],
                "return_type": "bool",
                "points": 10,
                "test_cases": [
                    {"input_args": {"s1": "listen", "s2": "silent"}, "expected_output": True, "is_hidden": False, "weight": 1.0},
                    {"input_args": {"s1": "rat", "s2": "car"}, "expected_output": False, "is_hidden": True, "weight": 1.0},
                ],
            },
            "code": "def is_anagram(s1, s2):\n    return sorted(s1) == sorted(s2)\n",
            "stdin": "",
        },
        # Q3: function (list[str] -> dict)
        {
            "payload": {
                "title": "Count Word Lengths",
                "description": "Return dict mapping word to length.",
                "language": "python",
                "execution_mode": "function",
                "function_name": "word_lengths",
                "function_params": [{"name": "words", "type": "list[str]"}],
                "return_type": "dict",
                "points": 10,
                "test_cases": [
                    {"input_args": {"words": ["hi", "code"]}, "expected_output": {"hi": 2, "code": 4}, "is_hidden": False, "weight": 1.0},
                    {"input_args": {"words": ["sql"]}, "expected_output": {"sql": 3}, "is_hidden": True, "weight": 1.0},
                ],
            },
            "code": "def word_lengths(words):\n    return {w: len(w) for w in words}\n",
            "stdin": "",
        },
        # Q4: stdio (multi-line string/int parsing)
        {
            "payload": {
                "title": "Vowel Counter Stdio",
                "description": "Read a string and print vowel count.",
                "language": "python",
                "execution_mode": "stdio",
                "points": 10,
                "test_cases": [
                    {"input_data": "KodeTest\n", "expected_output": "3", "is_hidden": False, "weight": 1.0},
                    {"input_data": "AEIOUaeiou\n", "expected_output": "10", "is_hidden": True, "weight": 1.0},
                ],
            },
            "code": "s = input().strip().lower()\nprint(sum(1 for c in s if c in 'aeiou'))\n",
            "stdin": "KodeTest\n",
        },
        # Q5: stdio (recursion + edge case 0)
        {
            "payload": {
                "title": "Fibonacci Number",
                "description": "Read n and print nth Fibonacci number.",
                "language": "python",
                "execution_mode": "stdio",
                "points": 10,
                "test_cases": [
                    {"input_data": "0\n", "expected_output": "0", "is_hidden": False, "weight": 1.0},
                    {"input_data": "7\n", "expected_output": "13", "is_hidden": True, "weight": 1.0},
                ],
            },
            "code": (
                "def fib(n):\n"
                "    if n <= 1: return n\n"
                "    a, b = 0, 1\n"
                "    for _ in range(n - 1): a, b = b, a + b\n"
                "    return b\n"
                "print(fib(int(input())))\n"
            ),
            "stdin": "7\n",
        },
    ]

    qids = []
    for spec in questions_spec:
        qr = client.post(f"/api/teacher/assessments/{aid}/questions", json=spec["payload"], headers=t_hdr)
        assert qr.status_code == 200
        qids.append(qr.json()["id"])

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]
    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    for idx, spec in enumerate(questions_spec):
        qid = qids[idx]
        run_r = client.post(
            f"/api/student/assessments/{aid}/questions/{qid}/run",
            json={"source_code": spec["code"], "stdin": spec["stdin"]},
            headers=s_hdr,
        )
        assert run_r.status_code == 200
        assert not run_r.json()["is_error"], f"Q{idx+1} run failed: {run_r.json()}"

        sub_r = client.post(
            f"/api/student/assessments/{aid}/questions/{qid}/submit",
            json={"source_code": spec["code"]},
            headers=s_hdr,
        )
        assert sub_r.status_code == 200
        assert sub_r.json()["score"] == 10.0
        assert sub_r.json()["status_label"] == "Accepted – 10/10 points"


def test_five_distinct_newly_created_sql_questions_dynamic_rules_and_scoring(client):
    client.post("/api/auth/teacher/register", json={"id_token": "valid-token-teacher-1", "name": "Gen SQL Teacher"})
    client.post("/api/auth/profile", json={"id_token": "valid-token-user-1", "name": "Gen SQL Student", "mobile": "9876543210"})
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post("/api/teacher/assessments", json={"title": "SQL Generalization 5Q", "duration_minutes": 60}, headers=t_hdr)
    aid = a_resp.json()["id"]

    # 4 distinct stateful SQL practical questions (different tables, columns, marks, and operations)
    # plus 1 multi-table read-only JOIN question
    sql_specs = [
        # SQL Q1: books (40 marks)
        {
            "payload": {
                "title": "Library Books Management",
                "language": "sql",
                "sql_execution_mode": "stateful_database_task",
                "points": 40,
                "problem_statement": (
                    "Create a table named books with columns:\n"
                    "Column\nData type\nConstraint\n"
                    "book_id\nINTEGER\nPRIMARY KEY\n"
                    "title\nTEXT\nNOT NULL\n"
                    "genre\nTEXT\nNOT NULL\n"
                    "price\nREAL\n> 0\n"
                    "Insert these records:\n"
                    "book_id\ntitle\ngenre\nprice\n"
                    "1\nClean Code\nTech\n500\n"
                    "2\nDune\nSciFi\n400\n"
                    "3\nRefactoring\nTech\n600\n"
                    "4\nFoundation\nSciFi\n300\n"
                    "Tasks:\n"
                    "1. Update the price of book_id 2 to 450.\n"
                    "2. Add a new column named isbn with TEXT data type.\n"
                    "3. Delete the record where book_id is 4.\n"
                    "4. Display the number of books in each genre.\n"
                ),
            },
            "script": (
                "CREATE TABLE books (book_id INTEGER PRIMARY KEY, title TEXT NOT NULL, genre TEXT NOT NULL, price REAL);\n"
                "INSERT INTO books VALUES (1, 'Clean Code', 'Tech', 500), (2, 'Dune', 'SciFi', 400), (3, 'Refactoring', 'Tech', 600), (4, 'Foundation', 'SciFi', 300);\n"
                "UPDATE books SET price = 450 WHERE book_id = 2;\n"
                "ALTER TABLE books ADD COLUMN isbn TEXT;\n"
                "DELETE FROM books WHERE book_id = 4;\n"
                "SELECT genre, COUNT(*) FROM books GROUP BY genre;\n"
            ),
            "expected_score": 40.0,
        },
        # SQL Q2: orders (30 marks)
        {
            "payload": {
                "title": "E-Commerce Orders",
                "language": "sql",
                "sql_execution_mode": "stateful_database_task",
                "points": 30,
                "problem_statement": (
                    "Create a table named orders with columns:\n"
                    "Column\nData type\nConstraint\n"
                    "order_id\nINTEGER\nPRIMARY KEY\n"
                    "customer\nTEXT\nNOT NULL\n"
                    "category\nTEXT\nNOT NULL\n"
                    "amount\nREAL\n> 0\n"
                    "Insert these records:\n"
                    "order_id\ncustomer\ncategory\namount\n"
                    "10\nAsha\nElectronics\n1200\n"
                    "11\nRavi\nBooks\n300\n"
                    "12\nNeha\nElectronics\n800\n"
                    "Tasks:\n"
                    "1. Change Asha's amount to 1500.\n"
                    "2. Delete the record where order_id is 11.\n"
                ),
            },
            "script": (
                "CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer TEXT NOT NULL, category TEXT NOT NULL, amount REAL);\n"
                "INSERT INTO orders VALUES (10, 'Asha', 'Electronics', 1200), (11, 'Ravi', 'Books', 300), (12, 'Neha', 'Electronics', 800);\n"
                "UPDATE orders SET amount = 1500 WHERE order_id = 10;\n"
                "DELETE FROM orders WHERE order_id = 11;\n"
                "SELECT * FROM orders;\n"
            ),
            "expected_score": 30.0,
        },
        # SQL Q3: patients (25 marks)
        {
            "payload": {
                "title": "Hospital Patients",
                "language": "sql",
                "sql_execution_mode": "stateful_database_task",
                "points": 25,
                "problem_statement": (
                    "Create a table named patients with columns:\n"
                    "Column\nData type\nConstraint\n"
                    "patient_id\nINTEGER\nPRIMARY KEY\n"
                    "patient_name\nTEXT\nNOT NULL\n"
                    "ward\nTEXT\nNOT NULL\n"
                    "bill\nREAL\n> 0\n"
                    "Insert these records:\n"
                    "patient_id\npatient_name\nward\nbill\n"
                    "501\nKiran\nICU\n9000\n"
                    "502\nSita\nGeneral\n3000\n"
                    "503\nManoj\nGeneral\n4000\n"
                    "Tasks:\n"
                    "1. Add a new column named phone with TEXT data type.\n"
                    "2. Update the bill of patient_id 502 to 3500.\n"
                ),
            },
            "script": (
                "CREATE TABLE patients (patient_id INTEGER PRIMARY KEY, patient_name TEXT NOT NULL, ward TEXT NOT NULL, bill REAL);\n"
                "INSERT INTO patients VALUES (501, 'Kiran', 'ICU', 9000), (502, 'Sita', 'General', 3000), (503, 'Manoj', 'General', 4000);\n"
                "ALTER TABLE patients ADD COLUMN phone TEXT;\n"
                "UPDATE patients SET bill = 3500 WHERE patient_id = 502;\n"
                "SELECT * FROM patients;\n"
            ),
            "expected_score": 25.0,
        },
        # SQL Q4: products (20 marks)
        {
            "payload": {
                "title": "Inventory Products",
                "language": "sql",
                "sql_execution_mode": "stateful_database_task",
                "points": 20,
                "problem_statement": (
                    "Create a table named products with columns:\n"
                    "Column\nData type\nConstraint\n"
                    "product_id\nINTEGER\nPRIMARY KEY\n"
                    "product_name\nTEXT\nNOT NULL\n"
                    "category\nTEXT\nNOT NULL\n"
                    "stock\nINTEGER\n>= 0\n"
                    "Insert these records:\n"
                    "product_id\nproduct_name\ncategory\nstock\n"
                    "1\nMouse\nHardware\n15\n"
                    "2\nKeyboard\nHardware\n10\n"
                    "Tasks:\n"
                    "1. Update the stock of product_id 1 to 25.\n"
                ),
            },
            "script": (
                "CREATE TABLE products (product_id INTEGER PRIMARY KEY, product_name TEXT NOT NULL, category TEXT NOT NULL, stock INTEGER);\n"
                "INSERT INTO products VALUES (1, 'Mouse', 'Hardware', 15), (2, 'Keyboard', 'Hardware', 10);\n"
                "UPDATE products SET stock = 25 WHERE product_id = 1;\n"
                "SELECT * FROM products;\n"
            ),
            "expected_score": 20.0,
        },
        # SQL Q5: read_only_query multi-table JOIN (15 marks)
        {
            "payload": {
                "title": "Course Enrollment Counts",
                "language": "sql",
                "sql_execution_mode": "read_only_query",
                "sql_require_order": True,
                "points": 15,
                "problem_statement": "Return course title and enrollment count ordered by title.",
                "sql_schema": [
                    {
                        "table_name": "courses",
                        "columns": [{"name": "id", "type": "INTEGER"}, {"name": "title", "type": "TEXT"}],
                        "sample_rows": [[1, "DBMS"], [2, "OS"]],
                    },
                    {
                        "table_name": "enrollments",
                        "columns": [{"name": "cid", "type": "INTEGER"}, {"name": "student", "type": "TEXT"}],
                        "sample_rows": [[1, "A"], [1, "B"], [2, "C"]],
                    },
                ],
                "test_cases": [
                    {
                        "is_hidden": False,
                        "sql_expected": {"columns": ["title", "cnt"], "rows": [["DBMS", 2], ["OS", 1]]},
                        "weight": 1.0,
                    },
                    {
                        "is_hidden": True,
                        "sql_seed": [
                            {"table_name": "courses", "rows": [[1, "DBMS"], [2, "OS"]]},
                            {"table_name": "enrollments", "rows": [[1, "A"], [2, "B"], [2, "C"]]},
                        ],
                        "sql_expected": {"columns": ["title", "cnt"], "rows": [["DBMS", 1], ["OS", 2]]},
                        "weight": 2.0,
                    },
                ],
            },
            "script": "SELECT c.title, COUNT(e.student) AS cnt FROM courses c JOIN enrollments e ON c.id = e.cid GROUP BY c.title ORDER BY c.title;",
            "expected_score": 15.0,
        },
    ]

    qids = []
    for idx, spec in enumerate(sql_specs):
        qr = client.post(f"/api/teacher/assessments/{aid}/questions", json=spec["payload"], headers=t_hdr)
        assert qr.status_code == 200
        q_json = qr.json()
        qids.append(q_json["id"])
        if spec["payload"]["sql_execution_mode"] == "stateful_database_task":
            rules = q_json["sql_validation_rules"]
            assert len(rules) >= 4
            assert round(sum(r["points"] for r in rules), 2) == float(spec["payload"]["points"])
            # Ensure rules reference this question's own table, never 'students'
            assert "students" not in json.dumps(rules).lower()

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]
    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    for idx, spec in enumerate(sql_specs):
        qid = qids[idx]
        run_r = client.post(
            f"/api/student/assessments/{aid}/questions/{qid}/run",
            json={"source_code": spec["script"]},
            headers=s_hdr,
        )
        assert run_r.status_code == 200
        assert not run_r.json()["is_error"], f"Q{idx+1} run failed: {run_r.json()}"

        sub_r = client.post(
            f"/api/student/assessments/{aid}/questions/{qid}/submit",
            json={"source_code": spec["script"]},
            headers=s_hdr,
        )
        assert sub_r.status_code == 200
        assert sub_r.json()["score"] == spec["expected_score"]
        assert sub_r.json()["status_label"].startswith("Accepted")
