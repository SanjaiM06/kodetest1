"""Trusted Python test harness generator & parser for LeetCode-style Judge0 execution."""

import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.exceptions import BadRequestError
from app.services.judge0_service import Judge0Result, execute_python_via_judge0

_BEGIN_MARKER = "___KODETEST_RESULT_BEGIN___"
_END_MARKER = "___KODETEST_RESULT_END___"
_LINE_RE = re.compile(r'File "(?:solution\.py|script\.py|<string>)", line (\d+)')


def extract_error_line(error_text: str) -> int | None:
    """Extract the student-code line number from a Python traceback."""
    if not error_text:
        return None
    matches = _LINE_RE.findall(error_text)
    if not matches:
        return None
    try:
        return int(matches[-1])
    except ValueError:
        return None


@dataclass
class HarnessCaseResult:
    index: int
    is_hidden: bool
    input_args: Any
    expected_output: Any
    actual_output: Any
    passed: bool
    stdout: str
    error: str
    error_line: int | None
    weight: float


@dataclass
class HarnessRunSummary:
    results: list[HarnessCaseResult]
    passed_count: int
    total_count: int
    weighted_score: float
    global_error: str
    global_error_line: int | None
    status_description: str
    execution_time: str | None
    memory_kb: int | None


def generate_starter_code(
    function_name: str,
    function_params: list[dict[str, str]] | list[str],
    return_type: str = "Any",
) -> str:
    """Generate clean LeetCode-style Python starter function code."""
    fn_name = (function_name or "solve").strip()
    if not fn_name.isidentifier():
        fn_name = "solve"

    param_names: list[str] = []
    for p in function_params or []:
        if isinstance(p, dict):
            name = str(p.get("name", "")).strip()
        else:
            name = str(p).strip()
        if name and name.isidentifier():
            param_names.append(name)

    params_str = ", ".join(param_names)
    return f"def {fn_name}({params_str}):\n    # Write your solution here\n    pass\n"


def build_python_harness(
    student_code: str,
    function_name: str,
    cases_payload: list[dict[str, Any]],
) -> str:
    """
    Build a self-contained, trusted Python harness script that executes
    student_code and invokes `function_name` independently for each test case.
    """
    if not function_name or not function_name.isidentifier():
        raise BadRequestError(f"Invalid Python function name: {function_name!r}")

    cases_json = json.dumps(cases_payload)
    student_json = json.dumps(student_code)
    fn_json = json.dumps(function_name)

    return f'''import contextlib
import io
import json
import math
import traceback

_STUDENT_CODE = {student_json}
_FUNCTION_NAME = {fn_json}
_CASES = json.loads({json.dumps(cases_json)})

def _values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-6)
        return False
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_values_equal(a[k], b[k]) for k in a)
    return a == b

def _safe_json_val(v):
    try:
        json.dumps(v)
        return v
    except Exception:
        return repr(v)

def _run():
    ns = {{}}
    results = []
    global_error = ""
    try:
        compiled = compile(_STUDENT_CODE, "solution.py", "exec")
        exec(compiled, ns)
    except Exception as exc:
        global_error = traceback.format_exc()

    fn = ns.get(_FUNCTION_NAME) if not global_error else None
    if not global_error and not callable(fn):
        global_error = f"Function '{{_FUNCTION_NAME}}' is not defined or not callable."

    for idx, case in enumerate(_CASES):
        if global_error:
            results.append({{
                "index": idx,
                "passed": False,
                "actual": None,
                "stdout": "",
                "error": global_error.strip(),
            }})
            continue

        buf = io.StringIO()
        actual = None
        err_msg = ""
        passed = False
        try:
            args = case.get("input_args", {{}})
            with contextlib.redirect_stdout(buf):
                if isinstance(args, dict):
                    actual = fn(**args)
                elif isinstance(args, list):
                    actual = fn(*args)
                else:
                    actual = fn(args)
            passed = _values_equal(actual, case.get("expected_output"))
        except Exception:
            err_msg = traceback.format_exc().strip()

        results.append({{
            "index": idx,
            "passed": bool(passed),
            "actual": _safe_json_val(actual),
            "stdout": buf.getvalue(),
            "error": err_msg,
        }})

    print("{_BEGIN_MARKER}")
    print(json.dumps({{"global_error": global_error.strip(), "results": results}}))
    print("{_END_MARKER}")

_run()
'''


async def run_function_test_cases(
    student_code: str,
    function_name: str,
    test_cases: list[Any],
    max_points: int,
) -> HarnessRunSummary:
    """Execute student function against a list of TestCase ORM objects via Judge0."""
    cases_payload: list[dict[str, Any]] = []
    for tc in test_cases:
        try:
            in_args = json.loads(tc.input_args_json or "{}")
        except json.JSONDecodeError:
            in_args = {}
        try:
            exp_out = json.loads(tc.expected_output_json or "null")
        except json.JSONDecodeError:
            exp_out = tc.expected_output_json
        cases_payload.append(
            {
                "input_args": in_args,
                "expected_output": exp_out,
            }
        )

    harness_script = build_python_harness(student_code, function_name, cases_payload)
    j0: Judge0Result = await execute_python_via_judge0(code=harness_script, stdin="")

    parsed_results: list[dict[str, Any]] = []
    global_error = ""

    pattern = re.compile(
        rf"{re.escape(_BEGIN_MARKER)}\s*(.*?)\s*{re.escape(_END_MARKER)}",
        re.DOTALL,
    )
    match = pattern.search(j0.stdout or "")
    if match:
        try:
            payload = json.loads(match.group(1))
            global_error = payload.get("global_error", "")
            parsed_results = payload.get("results", [])
        except json.JSONDecodeError:
            global_error = "Failed to parse test harness output."
    else:
        global_error = (
            j0.stderr
            or j0.compile_output
            or f"Execution failed: {j0.status_description}"
        ).strip()

    case_results: list[HarnessCaseResult] = []
    passed_count = 0
    total_weight = sum(float(getattr(tc, "weight", 1.0) or 1.0) for tc in test_cases)
    passed_weight = 0.0

    for idx, tc in enumerate(test_cases):
        raw = parsed_results[idx] if idx < len(parsed_results) else {}
        passed = bool(raw.get("passed", False)) and not global_error
        weight = float(getattr(tc, "weight", 1.0) or 1.0)
        if passed:
            passed_count += 1
            passed_weight += weight

        case_err = raw.get("error", global_error)
        case_results.append(
            HarnessCaseResult(
                index=idx,
                is_hidden=bool(tc.is_hidden),
                input_args=cases_payload[idx]["input_args"],
                expected_output=cases_payload[idx]["expected_output"],
                actual_output=raw.get("actual"),
                passed=passed,
                stdout=raw.get("stdout", ""),
                error=case_err,
                error_line=extract_error_line(case_err),
                weight=weight,
            )
        )

    if total_weight > 0:
        weighted_score = round((passed_weight / total_weight) * max_points, 2)
    else:
        weighted_score = float(max_points) if not global_error else 0.0

    return HarnessRunSummary(
        results=case_results,
        passed_count=passed_count,
        total_count=len(test_cases),
        weighted_score=weighted_score,
        global_error=global_error,
        global_error_line=extract_error_line(global_error),
        status_description=j0.status_description,
        execution_time=j0.time,
        memory_kb=j0.memory,
    )
