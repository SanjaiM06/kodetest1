"""Judge0 API client for secure, sandboxed Python code execution."""

import asyncio
import base64
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError


@dataclass
class Judge0Result:
    token: str
    stdout: str
    stderr: str
    compile_output: str
    status_id: int | None
    status_description: str
    time: str | None
    memory: int | None
    is_error: bool


def _encode_b64(text: str) -> str:
    return base64.b64encode((text or "").encode("utf-8")).decode("ascii")


def _decode_b64(value: str | None) -> str:
    if not value:
        return ""
    try:
        return base64.b64decode(value).decode("utf-8", errors="replace")
    except Exception:
        return value


def _build_headers() -> dict[str, str]:
    settings = get_settings()
    headers = {"Content-Type": "application/json"}
    if settings.judge0_api_key:
        headers["X-RapidAPI-Key"] = settings.judge0_api_key
        if settings.judge0_api_host:
            headers["X-RapidAPI-Host"] = settings.judge0_api_host
    return headers


async def execute_python_via_judge0(code: str, stdin: str = "") -> Judge0Result:
    """
    Submit Python code to Judge0 and poll until execution completes.

    Note: Judge0 standard execution runs non-interactively; any input()
    calls read from the pre-execution stdin string provided here.
    """
    settings = get_settings()
    base_url = settings.judge0_api_url.rstrip("/")
    if not base_url:
        raise ServiceUnavailableError("JUDGE0_API_URL is not configured.")

    if "rapidapi.com" in base_url and not settings.judge0_api_key:
        raise ServiceUnavailableError(
            "JUDGE0_API_KEY is not configured. Set Judge0 credentials in backend/.env."
        )

    headers = _build_headers()
    payload = {
        "language_id": settings.judge0_python_language_id,
        "source_code": _encode_b64(code),
        "stdin": _encode_b64(stdin),
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            submit_resp = await client.post(
                f"{base_url}/submissions",
                params={"base64_encoded": "true", "wait": "false"},
                json=payload,
                headers=headers,
            )
            submit_resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text.strip()[:200] if exc.response is not None else ""
            msg = f"Judge0 submission failed with status {exc.response.status_code}."
            if detail:
                msg = f"{msg} {detail}"
            raise ServiceUnavailableError(msg) from exc
        except httpx.RequestError as exc:
            raise ServiceUnavailableError(
                f"Unable to reach Judge0 service: {exc}"
            ) from exc

        token = submit_resp.json().get("token")
        if not token:
            raise ServiceUnavailableError("Judge0 did not return a submission token.")

        # Poll until Judge0 finishes (status_id 1 = In Queue, 2 = Processing)
        elapsed = 0.0
        poll_interval = max(0.1, settings.judge0_poll_interval_seconds)
        max_wait = max(1.0, settings.judge0_max_poll_seconds)

        data: dict = {}
        while elapsed < max_wait:
            try:
                poll_resp = await client.get(
                    f"{base_url}/submissions/{token}",
                    params={
                        "base64_encoded": "true",
                        "fields": "stdout,stderr,compile_output,message,status,time,memory,token",
                    },
                    headers=headers,
                )
                poll_resp.raise_for_status()
                data = poll_resp.json()
            except httpx.HTTPError as exc:
                raise ServiceUnavailableError(
                    f"Judge0 polling failed: {exc}"
                ) from exc

            status_info = data.get("status") or {}
            status_id = status_info.get("id")
            if status_id not in (1, 2, None):
                break

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

    status_info = data.get("status") or {}
    status_id = status_info.get("id")
    status_desc = status_info.get("description") or "Unknown"

    if status_id in (1, 2, None):
        raise ServiceUnavailableError(
            f"Judge0 execution timed out while still in '{status_desc}' state."
        )

    stdout = _decode_b64(data.get("stdout"))
    stderr = _decode_b64(data.get("stderr"))
    compile_output = _decode_b64(data.get("compile_output"))
    message = _decode_b64(data.get("message"))

    if message and not stderr:
        stderr = message

    # Status ID 3 = Accepted; anything else > 3 or non-empty stderr/compile_output is an error
    is_error = bool(stderr or compile_output or (status_id is not None and status_id != 3))

    return Judge0Result(
        token=token,
        stdout=stdout,
        stderr=stderr,
        compile_output=compile_output,
        status_id=status_id,
        status_description=status_desc,
        time=str(data["time"]) if data.get("time") is not None else None,
        memory=int(data["memory"]) if data.get("memory") is not None else None,
        is_error=is_error,
    )
