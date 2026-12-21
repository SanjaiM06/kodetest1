"""Session lifecycle and account/IP cooldown enforcement tests."""


def test_session_start_end_and_account_ip_cooldown(client):
    headers_u1 = {
        "Authorization": "Bearer valid-token-user-1",
        "X-Forwarded-For": "203.0.113.10",
    }

    # Initial status: no cooldown
    status_resp = client.get("/api/sessions/status", headers=headers_u1)
    assert status_resp.status_code == 200
    assert status_resp.json()["cooldown_remaining"] == 0

    # Start session
    start_resp = client.post("/api/sessions/start", headers=headers_u1)
    assert start_resp.status_code == 200
    session_id = start_resp.json()["session_id"]
    assert session_id

    # End session with violation reason
    end_resp = client.post(
        "/api/sessions/end",
        json={"session_id": session_id, "reason": "Left fullscreen mode"},
        headers=headers_u1,
    )
    assert end_resp.status_code == 200
    assert end_resp.json()["cooldown_seconds"] == 600

    # Same user from a DIFFERENT IP is still blocked (account-level cooldown)
    headers_u1_other_ip = {
        "Authorization": "Bearer valid-token-user-1",
        "X-Forwarded-For": "198.51.100.42",
    }
    blocked_u1 = client.post("/api/sessions/start", headers=headers_u1_other_ip)
    assert blocked_u1.status_code == 403
    assert blocked_u1.json()["remaining"] > 0

    # DIFFERENT user from the SAME IP is also blocked (IP-level cooldown)
    headers_u2_same_ip = {
        "Authorization": "Bearer valid-token-user-2",
        "X-Forwarded-For": "203.0.113.10",
    }
    blocked_u2 = client.post("/api/sessions/start", headers=headers_u2_same_ip)
    assert blocked_u2.status_code == 403
    assert blocked_u2.json()["remaining"] > 0

    # DIFFERENT user from a DIFFERENT IP can start normally
    headers_u2_other_ip = {
        "Authorization": "Bearer valid-token-user-2",
        "X-Forwarded-For": "198.51.100.99",
    }
    ok_u2 = client.post("/api/sessions/start", headers=headers_u2_other_ip)
    assert ok_u2.status_code == 200
