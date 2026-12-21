"""End-to-end backend tests for Teacher & Student Assessment System."""

from app.services.judge0_service import Judge0Result


def _build_minimal_text_pdf(text: str) -> bytes:
    """Create a valid minimal single-page text PDF in memory for pypdf extraction tests."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 50 750 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = []
    body = b""
    pos = len(header)
    for obj in objs:
        offsets.append(pos)
        body += obj
        pos += len(obj)
    xref_pos = len(header) + len(body)
    xref = f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for off in offsets:
        xref += f"{off:010d} 00000 n \n".encode("latin-1")
    trailer = f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    return header + body + xref + trailer


def test_teacher_registration_and_rbac(client):
    # Register teacher 1
    reg = client.post(
        "/api/auth/teacher/register",
        json={
            "id_token": "valid-token-teacher-1",
            "name": "Prof. Ada Lovelace",
            "department": "CS",
            "institution": "KodeTest Univ",
        },
    )
    assert reg.status_code == 200
    assert reg.json()["user"]["role"] == "teacher"

    # Student 1 logs in -> role is student
    s_reg = client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "Student One", "mobile": "9876543210"},
    )
    assert s_reg.status_code == 200
    assert s_reg.json()["user"]["role"] == "student"

    # Student cannot elevate to teacher
    elevate = client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-user-1", "name": "Hacker"},
    )
    assert elevate.status_code == 403

    # Student cannot access teacher endpoints
    forbidden = client.get(
        "/api/teacher/assessments",
        headers={"Authorization": "Bearer valid-token-user-1"},
    )
    assert forbidden.status_code == 403


def test_full_assessment_lifecycle_evaluation_leaderboard_and_analytics(client, monkeypatch):
    # Mock Judge0 to echo stdin * 2 or return syntax error
    async def _mock_judge0(code: str, stdin: str = "") -> Judge0Result:
        if "broken" in code:
            return Judge0Result(
                token="tok-err",
                stdout="",
                stderr="SyntaxError: invalid syntax",
                compile_output="",
                status_id=11,
                status_description="Runtime Error (NZEC)",
                time="0.01",
                memory=3000,
                is_error=True,
            )
        val = (stdin or "").strip()
        out = f"{int(val) * 2}\n" if val.isdigit() else "0\n"
        return Judge0Result(
            token="tok-ok",
            stdout=out,
            stderr="",
            compile_output="",
            status_id=3,
            status_description="Accepted",
            time="0.012",
            memory=3200,
            is_error=False,
        )

    monkeypatch.setattr("app.services.student_assessment_service.execute_python_via_judge0", _mock_judge0)

    # Register teacher 1, teacher 2, student 1, student 2
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "Teacher One"},
    )
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-2", "name": "Teacher Two"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "Alice", "mobile": "9876543210"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-2", "name": "Bob", "mobile": "9876543211"},
    )

    t1_headers = {"Authorization": "Bearer valid-token-teacher-1"}
    t2_headers = {"Authorization": "Bearer valid-token-teacher-2"}
    s1_headers = {"Authorization": "Bearer valid-token-user-1"}
    s2_headers = {"Authorization": "Bearer valid-token-user-2"}

    # Teacher 1 creates assessment
    create_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "Python Lab 1", "duration_minutes": 30, "violation_limit": 2},
        headers=t1_headers,
    )
    assert create_resp.status_code == 200
    assessment_id = create_resp.json()["id"]

    # Teacher 2 cannot access Teacher 1's assessment
    assert (
        client.get(f"/api/teacher/assessments/{assessment_id}", headers=t2_headers).status_code
        == 403
    )

    # Add 2 stdio questions
    q1_resp = client.post(
        f"/api/teacher/assessments/{assessment_id}/questions",
        json={
            "title": "Double Integer",
            "problem_statement": "Read n and print 2*n",
            "execution_mode": "stdio",
            "points": 20,
            "test_cases": [
                {"input_data": "5", "expected_output": "10", "is_hidden": True},
                {"input_data": "7", "expected_output": "14", "is_hidden": True},
            ],
        },
        headers=t1_headers,
    )
    assert q1_resp.status_code == 200
    q1_id = q1_resp.json()["id"]

    q2_resp = client.post(
        f"/api/teacher/assessments/{assessment_id}/questions",
        json={"title": "Second Q", "execution_mode": "stdio", "points": 10, "test_cases": []},
        headers=t1_headers,
    )
    q2_id = q2_resp.json()["id"]

    # Reorder questions
    reorder = client.post(
        f"/api/teacher/assessments/{assessment_id}/questions/reorder",
        json={"question_ids": [q2_id, q1_id]},
        headers=t1_headers,
    )
    assert reorder.status_code == 200
    assert [q["id"] for q in reorder.json()] == [q2_id, q1_id]

    # Publish -> unique 8-digit code
    pub = client.post(f"/api/teacher/assessments/{assessment_id}/publish", headers=t1_headers)
    assert pub.status_code == 200
    code = pub.json()["access_code"]
    assert len(code) == 8 and code.isdigit()
    assert pub.json()["total_marks"] == 30

    # Student 1 joins by 8-digit code & starts
    join1 = client.post("/api/student/assessments/join", json={"code": code}, headers=s1_headers)
    assert join1.status_code == 200
    assert join1.json()["question_count"] == 2
    client.post(f"/api/student/assessments/{assessment_id}/start", headers=s1_headers)

    # Workspace must NOT expose hidden test cases
    ws = client.get(f"/api/student/assessments/{assessment_id}/workspace", headers=s1_headers)
    assert ws.status_code == 200
    assert "test_cases" not in ws.json()["questions"][0]

    # Auto-save & submit Q1
    save_r = client.post(
        f"/api/student/assessments/{assessment_id}/questions/{q1_id}/save",
        json={"source_code": "print(int(input()) * 2)"},
        headers=s1_headers,
    )
    assert save_r.status_code == 200

    sub_q1 = client.post(
        f"/api/student/assessments/{assessment_id}/questions/{q1_id}/submit",
        json={"source_code": "print(int(input()) * 2)"},
        headers=s1_headers,
    )
    assert sub_q1.status_code == 200
    assert sub_q1.json()["passed_test_cases"] == 2
    assert sub_q1.json()["score"] == 20.0

    # Submit full assessment & prevent duplicate submission
    sub_all = client.post(f"/api/student/assessments/{assessment_id}/submit", headers=s1_headers)
    assert sub_all.status_code == 200
    assert sub_all.json()["total_score"] == 20.0

    dup = client.post(f"/api/student/assessments/{assessment_id}/submit", headers=s1_headers)
    assert dup.status_code == 403

    # Student 2 joins, triggers 2 violations -> terminated
    client.post("/api/student/assessments/join", json={"code": code}, headers=s2_headers)
    client.post(f"/api/student/assessments/{assessment_id}/start", headers=s2_headers)
    v1 = client.post(
        f"/api/student/assessments/{assessment_id}/violation",
        json={"violation_type": "tab_switch", "details": "Left tab"},
        headers=s2_headers,
    )
    assert v1.json()["action_taken"] == "warning"
    v2 = client.post(
        f"/api/student/assessments/{assessment_id}/violation",
        json={"violation_type": "fullscreen_exit", "details": "Exited fullscreen"},
        headers=s2_headers,
    )
    assert v2.json()["action_taken"] == "terminated"

    # Leaderboard: Alice (20) ranks #1 ahead of Bob (0)
    lb = client.get(f"/api/assessments/{assessment_id}/leaderboard", headers=s1_headers)
    assert lb.status_code == 200
    entries = lb.json()["entries"]
    assert len(entries) == 2
    assert entries[0]["student_name"] == "Alice"
    assert entries[0]["rank"] == 1

    # Teacher analytics & student detail
    analytics = client.get(
        f"/api/teacher/assessments/{assessment_id}/analytics", headers=t1_headers
    )
    assert analytics.status_code == 200
    assert analytics.json()["registered_count"] == 2
    assert analytics.json()["completed_count"] == 2
    p_alice = next(p for p in analytics.json()["participants"] if p["student_name"] == "Alice")

    detail = client.get(
        f"/api/teacher/assessments/{assessment_id}/students/{p_alice['participant_id']}",
        headers=t1_headers,
    )
    assert detail.status_code == 200
    assert detail.json()["student_email"] == "student1@example.com"
    assert detail.json()["total_score"] == 20.0


def test_pdf_extraction_text_and_scanned_rejection(client):
    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "Teacher One"},
    )
    t_headers = {"Authorization": "Bearer valid-token-teacher-1"}

    # Text PDF succeeds
    pdf_bytes = _build_minimal_text_pdf(
        "Question 1: Reverse String. Problem Statement: Print the reversed string."
    )
    ok_resp = client.post(
        "/api/teacher/pdf/extract",
        files={"file": ("questions.pdf", pdf_bytes, "application/pdf")},
        headers=t_headers,
    )
    assert ok_resp.status_code == 200
    assert len(ok_resp.json()["extracted_questions"]) >= 1

    # Empty text PDF returns 422
    empty_pdf = _build_minimal_text_pdf("   ")
    bad_resp = client.post(
        "/api/teacher/pdf/extract",
        files={"file": ("scanned.pdf", empty_pdf, "application/pdf")},
        headers=t_headers,
    )
    assert bad_resp.status_code == 422


def test_function_based_leetcode_workflow_and_hidden_protection(client, monkeypatch):
    """Verify default function-based question creation, starter code, Run (public), and Submit (all) with weighted scoring."""
    from app.services.harness_service import build_python_harness
    import json
    import re

    # Execute the generated harness locally in-process only for this unit test (real Judge0 tested separately)
    async def _local_eval_harness(code: str, stdin: str = "") -> Judge0Result:
        import io
        import contextlib

        buf = io.StringIO()
        ns = {}
        with contextlib.redirect_stdout(buf):
            exec(compile(code, "harness.py", "exec"), ns)
        return Judge0Result(
            token="local-harness",
            stdout=buf.getvalue(),
            stderr="",
            compile_output="",
            status_id=3,
            status_description="Accepted",
            time="0.01",
            memory=3000,
            is_error=False,
        )

    monkeypatch.setattr("app.services.harness_service.execute_python_via_judge0", _local_eval_harness)

    client.post(
        "/api/auth/teacher/register",
        json={"id_token": "valid-token-teacher-1", "name": "Teacher One"},
    )
    client.post(
        "/api/auth/profile",
        json={"id_token": "valid-token-user-1", "name": "Alice", "mobile": "9876543210"},
    )
    t_hdr = {"Authorization": "Bearer valid-token-teacher-1"}
    s_hdr = {"Authorization": "Bearer valid-token-user-1"}

    a_resp = client.post(
        "/api/teacher/assessments",
        json={"title": "LeetCode Python Test", "duration_minutes": 30},
        headers=t_hdr,
    )
    aid = a_resp.json()["id"]

    # Default execution_mode is "function"
    q_resp = client.post(
        f"/api/teacher/assessments/{aid}/questions",
        json={
            "title": "Second Largest Distinct",
            "problem_statement": "Return the second largest distinct integer or -1.",
            "function_name": "second_largest",
            "function_params": [{"name": "nums", "type": "list[int]"}],
            "return_type": "int",
            "points": 30,
            "test_cases": [
                {
                    "input_args": {"nums": [12, 35, 1, 10, 34, 1]},
                    "expected_output": 34,
                    "weight": 1.0,
                    "is_hidden": False,
                },
                {
                    "input_args": {"nums": [7, 7, 7, 7]},
                    "expected_output": -1,
                    "weight": 2.0,
                    "is_hidden": True,
                },
            ],
        },
        headers=t_hdr,
    )
    assert q_resp.status_code == 200
    q_data = q_resp.json()
    assert q_data["execution_mode"] == "function"
    assert "def second_largest(nums):" in q_data["starter_code"]
    qid = q_data["id"]

    pub = client.post(f"/api/teacher/assessments/{aid}/publish", headers=t_hdr)
    code = pub.json()["access_code"]

    client.post("/api/student/assessments/join", json={"code": code}, headers=s_hdr)
    client.post(f"/api/student/assessments/{aid}/start", headers=s_hdr)

    # Workspace exposes ONLY public_test_cases (1), NEVER hidden test case [7,7,7,7]
    ws = client.get(f"/api/student/assessments/{aid}/workspace", headers=s_hdr)
    assert ws.status_code == 200
    ws_q = ws.json()["questions"][0]
    assert ws_q["execution_mode"] == "function"
    assert len(ws_q["public_test_cases"]) == 1
    assert ws_q["public_test_cases"][0]["expected_output"] == 34
    assert "7, 7, 7, 7" not in ws.text

    # Partial solution: passes public case [12,35,1,10,34,1] (weight 1) but fails [7,7,7,7] (weight 2)
    partial_code = (
        "def second_largest(nums):\n"
        "    s = sorted(set(nums))\n"
        "    return s[-2]\n"  # raises IndexError on [7,7,7,7]
    )

    # Run executes public test cases only
    run_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/run",
        json={"source_code": partial_code},
        headers=s_hdr,
    )
    assert run_r.status_code == 200
    assert run_r.json()["passed_count"] == 1
    assert run_r.json()["total_count"] == 1
    assert len(run_r.json()["public_results"]) == 1

    # Submit executes public + hidden (weight 1 / 3 * 30 = 10.0), without leaking hidden inputs
    sub_r = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": partial_code},
        headers=s_hdr,
    )
    assert sub_r.status_code == 200
    sub_json = sub_r.json()
    assert sub_json["passed_test_cases"] == 1
    assert sub_json["total_test_cases"] == 2
    assert sub_json["hidden_passed"] == 0
    assert sub_json["hidden_total"] == 1
    assert sub_json["score"] == 10.0
    assert "7, 7, 7, 7" not in sub_r.text

    # Full correct solution -> 30.0 points
    full_code = (
        "def second_largest(nums):\n"
        "    s = sorted(set(nums))\n"
        "    return s[-2] if len(s) >= 2 else -1\n"
    )
    sub_full = client.post(
        f"/api/student/assessments/{aid}/questions/{qid}/submit",
        json={"source_code": full_code},
        headers=s_hdr,
    )
    assert sub_full.status_code == 200
    assert sub_full.json()["passed_test_cases"] == 2
    assert sub_full.json()["hidden_passed"] == 1
    assert sub_full.json()["score"] == 30.0
