"""Code execution endpoint tests (mocked Judge0)."""

from app.services.judge0_service import Judge0Result


def test_execute_requires_active_session(client):
    headers = {"Authorization": "Bearer valid-token-user-1"}
    resp = client.post(
        "/api/execute",
        json={"code": "print('hello')", "stdin": ""},
        headers=headers,
    )
    assert resp.status_code == 403
    assert "Start a session first" in resp.json()["detail"]


def test_execute_success_and_history_saved(client, monkeypatch):
    async def _mock_judge0(code: str, stdin: str = "") -> Judge0Result:
        return Judge0Result(
            token="mock-token-123",
            stdout="Hello Alice\n",
            stderr="",
            compile_output="",
            status_id=3,
            status_description="Accepted",
            time="0.015",
            memory=3400,
            is_error=False,
        )

    monkeypatch.setattr("app.api.routes.execute.execute_python_via_judge0", _mock_judge0)

    headers = {"Authorization": "Bearer valid-token-user-1"}
    start_resp = client.post("/api/sessions/start", headers=headers)
    assert start_resp.status_code == 200
    session_id = start_resp.json()["session_id"]

    exec_resp = client.post(
        "/api/execute",
        json={
            "code": "name = input()\nprint('Hello', name)",
            "stdin": "Alice",
            "session_id": session_id,
        },
        headers=headers,
    )
    assert exec_resp.status_code == 200
    data = exec_resp.json()
    assert data["stdout"] == "Hello Alice\n"
    assert data["status_description"] == "Accepted"
    assert data["time"] == "0.015"
    assert data["memory"] == 3400
    assert data["is_error"] is False

    hist_resp = client.get("/api/execute/history", headers=headers)
    assert hist_resp.status_code == 200
    history = hist_resp.json()
    assert len(history) == 1
    assert history[0]["status_description"] == "Accepted"


def test_execute_runtime_error_returned(client, monkeypatch):
    async def _mock_judge0_err(code: str, stdin: str = "") -> Judge0Result:
        return Judge0Result(
            token="mock-token-err",
            stdout="",
            stderr="ZeroDivisionError: division by zero\n",
            compile_output="",
            status_id=11,
            status_description="Runtime Error (NZEC)",
            time="0.012",
            memory=3200,
            is_error=True,
        )

    monkeypatch.setattr("app.api.routes.execute.execute_python_via_judge0", _mock_judge0_err)

    headers = {"Authorization": "Bearer valid-token-user-1"}
    start_resp = client.post("/api/sessions/start", headers=headers)
    session_id = start_resp.json()["session_id"]

    exec_resp = client.post(
        "/api/execute",
        json={"code": "print(1/0)", "stdin": "", "session_id": session_id},
        headers=headers,
    )
    assert exec_resp.status_code == 200
    data = exec_resp.json()
    assert data["is_error"] is True
    assert "ZeroDivisionError" in data["stderr"]
    assert data["status_description"] == "Runtime Error (NZEC)"
