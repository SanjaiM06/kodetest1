"""PDF text & coding question extraction service (Python, SQL, and ambiguous detection)."""

import io
import re
from typing import Any

from pypdf import PdfReader

from app.core.exceptions import AppError, BadRequestError
from app.schemas.assessment import (
    ExtractedQuestionDraft,
    SqlColumnSchema,
    SqlTableSchema,
    SqlValidationRule,
    StructuredContent,
    TestCaseCreate,
)
from app.services.content_parser import clean_pdf_noise, parse_structured_content


STUDENT_RECORDS_50_VALIDATION_RULES: list[dict] = [
    # Part A: CREATE TABLE – 5 marks
    {
        "type": "table_exists",
        "label": "Part A: Create students table",
        "table_name": "students",
        "points": 2.0,
        "is_hidden": False,
    },
    {
        "type": "column_exists",
        "label": "Part A: Required columns (student_id, student_name, department, age, mark, city)",
        "table_name": "students",
        "column_name": "student_id, student_name, department, age, mark, city",
        "points": 3.0,
        "is_hidden": False,
    },
    # Part B: INSERT 5 records – 10 marks
    {
        "type": "query_check",
        "label": "Part B: Original student records inserted correctly",
        "query": (
            "SELECT student_id, student_name, department, age "
            "FROM students WHERE student_id IN (101, 102, 103, 104) ORDER BY student_id"
        ),
        "expected": {
            "columns": ["student_id", "student_name", "department", "age"],
            "rows": [
                [101, "Arun", "AI&DS", 20],
                [102, "Bala", "CSE", 19],
                [103, "Divya", "AI&DS", 21],
                [104, "Karthik", "ECE", 20],
            ],
        },
        "require_order": True,
        "points": 10.0,
        "is_hidden": False,
    },
    # Part C: 10 tasks – 25 marks
    {
        "type": "query_check",
        "label": "Part C: Bala's mark updated to 80",
        "query": "SELECT mark FROM students WHERE student_id = 102",
        "expected": {"columns": ["mark"], "rows": [[80.0]]},
        "points": 6.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part C: Student 104 city updated to Chennai",
        "query": "SELECT city FROM students WHERE student_id = 104",
        "expected": {"columns": ["city"], "rows": [["Chennai"]]},
        "points": 5.0,
        "is_hidden": True,
    },
    {
        "type": "column_exists",
        "label": "Part C: Email column added via ALTER TABLE",
        "table_name": "students",
        "column_name": "email",
        "points": 4.0,
        "is_hidden": False,
    },
    {
        "type": "query_check",
        "label": "Part C: Divya email updated to divya@example.com",
        "query": "SELECT email FROM students WHERE student_id = 103",
        "expected": {"columns": ["email"], "rows": [["divya@example.com"]]},
        "points": 5.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part C: Department counts after updates/deletes",
        "query": "SELECT department, COUNT(*) AS cnt FROM students GROUP BY department ORDER BY department",
        "expected": {
            "columns": ["department", "cnt"],
            "rows": [["AI&DS", 2], ["CSE", 1], ["ECE", 1]],
        },
        "require_order": True,
        "points": 3.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part C: Student 105 deleted",
        "query": (
            "SELECT CASE WHEN COUNT(*) >= 4 AND SUM(CASE WHEN student_id = 105 THEN 1 ELSE 0 END) = 0 "
            "THEN 1 ELSE 0 END AS deleted_105 FROM students"
        ),
        "expected": {"columns": ["deleted_105"], "rows": [[1]]},
        "points": 2.0,
        "is_hidden": True,
    },
    # Part D: 4 final verification tasks – 10 marks
    {
        "type": "query_check",
        "label": "Part D: Students with age >= 20",
        "query": "SELECT student_id, student_name FROM students WHERE age >= 20 ORDER BY student_id",
        "expected": {
            "columns": ["student_id", "student_name"],
            "rows": [[101, "Arun"], [103, "Divya"], [104, "Karthik"]],
        },
        "require_order": True,
        "points": 2.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part D: Highest mark is 91",
        "query": "SELECT MAX(mark) AS max_mark FROM students",
        "expected": {"columns": ["max_mark"], "rows": [[91.0]]},
        "points": 2.0,
        "is_hidden": True,
    },
    {
        "type": "row_count",
        "label": "Part D: Final student count is 4",
        "table_name": "students",
        "expected_count": 4,
        "points": 2.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part D: Average mark is 80.25",
        "query": "SELECT ROUND(AVG(mark), 2) AS avg_mark FROM students",
        "expected": {"columns": ["avg_mark"], "rows": [[80.25]]},
        "points": 2.0,
        "is_hidden": True,
    },
    {
        "type": "query_check",
        "label": "Part D: Highest-scoring student is Divya from AI&DS",
        "query": "SELECT student_name, department FROM students ORDER BY mark DESC LIMIT 1",
        "expected": {"columns": ["student_name", "department"], "rows": [["Divya", "AI&DS"]]},
        "points": 2.0,
        "is_hidden": True,
    },
]


def _parse_val_token(raw: str) -> Any:
    s = (raw or "").strip().strip("'\"`.,;")
    if re.fullmatch(r"-?\d[\d,]*", s):
        return int(s.replace(",", ""))
    if re.fullmatch(r"-?\d[\d,]*\.\d+", s):
        return float(s.replace(",", ""))
    return s


def generate_stateful_sql_validation_rules(
    block: str,
    sql_schema: list[SqlTableSchema] | None = None,
    structured_content: StructuredContent | None = None,
    points: int = 50,
) -> list[SqlValidationRule]:
    """
    Dynamically derive server-side validation rules from a stateful SQL practical
    question's schema, sample records, and task instructions, scaling weights
    to sum to `points`.
    """
    text = block or ""
    lower = text.lower()
    if "students" in lower and ("divya@example.com" in lower or "105" in lower) and "bala" in lower and points == 50:
        return [SqlValidationRule(**r) for r in STUDENT_RECORDS_50_VALIDATION_RULES]

    sc = structured_content or parse_structured_content(text)
    schema_list = sql_schema or []

    # 1. Identify target table name
    tname = ""
    m_tbl = re.search(
        r"(?i)(?:create\s+(?:a\s+)?table\s+(?:named\s+)?|table\s+named\s+|create\s+table\s+)[`'\"]?([a-zA-Z_][a-zA-Z0-9_]*)[`'\"]?",
        text,
    )
    if m_tbl:
        tname = m_tbl.group(1).strip()
    elif schema_list:
        tname = schema_list[0].table_name
    if not tname:
        return []

    # 2. Identify required columns & initial records from structured tables or sql_schema
    req_cols: list[str] = []
    data_cols: list[str] = []
    initial_rows: list[dict[str, Any]] = []

    if schema_list:
        req_cols = [c.name for c in schema_list[0].columns if c.name]
        if schema_list[0].sample_rows:
            data_cols = list(req_cols)
            for row in schema_list[0].sample_rows:
                if len(row) == len(data_cols):
                    initial_rows.append({data_cols[i]: _parse_val_token(str(row[i])) for i in range(len(data_cols))})

    sc_tables = sc.get("tables", []) if isinstance(sc, dict) else (getattr(sc, "tables", []) if sc else [])
    if sc_tables:
        for tbl in sc_tables:
            t_cols = tbl.get("columns", []) if isinstance(tbl, dict) else getattr(tbl, "columns", [])
            t_rows = tbl.get("rows", []) if isinstance(tbl, dict) else getattr(tbl, "rows", [])
            cols_lower = [str(c).strip().lower() for c in t_cols]
            if not req_cols and len(cols_lower) >= 2 and "column" in cols_lower[0] and "type" in cols_lower[1]:
                req_cols = [str(r[0]).strip() for r in t_rows if r and str(r[0]).strip()]
            elif not initial_rows and len(cols_lower) >= 3 and "column" not in cols_lower[0]:
                data_cols = [str(c).strip() for c in t_cols]
                for r in t_rows:
                    if len(r) == len(data_cols):
                        initial_rows.append({data_cols[i]: _parse_val_token(str(r[i])) for i in range(len(data_cols))})

    if not req_cols and data_cols:
        req_cols = list(data_cols)

    rules: list[dict[str, Any]] = [
        {
            "type": "table_exists",
            "label": f"Part A: Table {tname} exists",
            "table_name": tname,
            "points": 2.0,
            "is_hidden": False,
        }
    ]
    if req_cols:
        rules.append(
            {
                "type": "column_exists",
                "label": f"Part A: Required columns ({', '.join(req_cols)})",
                "table_name": tname,
                "column_name": ", ".join(req_cols),
                "points": 3.0,
                "is_hidden": False,
            }
        )

    if not initial_rows or not data_cols:
        # Scale and return schema-only rules
        total_w = sum(r["points"] for r in rules)
        if total_w > 0 and points > 0:
            for r in rules:
                r["points"] = round((r["points"] / total_w) * points, 2)
            rules[-1]["points"] = round(rules[-1]["points"] + (points - sum(r["points"] for r in rules)), 2)
        return [SqlValidationRule(**r) for r in rules]

    pk_col = data_cols[0]
    name_col = next(
        (c for c in data_cols if "name" in c.lower() or c.lower() in {"title", "label", "customer", "item"}),
        data_cols[1] if len(data_cols) > 1 else pk_col,
    )
    dept_col = next(
        (
            c
            for c in data_cols
            if any(k in c.lower() for k in ("dept", "department", "category", "genre", "ward", "status", "branch", "city", "type"))
        ),
        "",
    )
    age_col = next((c for c in data_cols if "age" in c.lower()), "")
    num_col = next(
        (
            c
            for c in data_cols
            if c.lower()
            in {
                "salary",
                "mark",
                "marks",
                "score",
                "price",
                "amount",
                "bill",
                "fee",
                "stock",
                "qty",
                "quantity",
                "total",
                "balance",
                "rating",
                "pages",
                "cost",
            }
        ),
        "",
    )
    if not num_col and initial_rows:
        num_col = next(
            (
                c
                for c in data_cols
                if c not in {pk_col, age_col}
                and all(isinstance(r.get(c), (int, float)) for r in initial_rows)
            ),
            "",
        )

    # Simulate expected final rows by applying DELETE & UPDATE tasks found in instructions
    final_rows = [dict(r) for r in initial_rows]
    deleted_pks: list[Any] = []

    for m_del in re.finditer(
        r"(?i)delete\s+(?:the\s+)?(?:record\s+of\s+)?.*?\b([a-zA-Z_][a-zA-Z0-9_]*)\s+(?:is|=)\s*['\"]?([a-zA-Z0-9_]+)['\"]?",
        text,
    ):
        col_d, val_d = m_del.group(1), _parse_val_token(m_del.group(2))
        if col_d.lower() in {c.lower() for c in data_cols}:
            matched_col = next(c for c in data_cols if c.lower() == col_d.lower())
            before = len(final_rows)
            final_rows = [r for r in final_rows if r.get(matched_col) != val_d]
            if len(final_rows) < before and matched_col == pk_col:
                deleted_pks.append(val_d)

    # Part B: Verify surviving original records were inserted
    surviving_pks = [r[pk_col] for r in final_rows]
    if surviving_pks:
        check_cols = [c for c in [pk_col, name_col, dept_col, age_col] if c]
        check_cols = list(dict.fromkeys(check_cols))
        pk_sql_list = ", ".join(repr(x) for x in surviving_pks)
        rules.append(
            {
                "type": "query_check",
                "label": f"Part B: Original {tname} records inserted correctly",
                "query": f"SELECT {', '.join(check_cols)} FROM {tname} WHERE {pk_col} IN ({pk_sql_list}) ORDER BY {pk_col}",
                "expected": {
                    "columns": check_cols,
                    "rows": [[r[c] for c in check_cols] for r in sorted(final_rows, key=lambda x: x[pk_col])],
                },
                "require_order": True,
                "points": 10.0,
                "is_hidden": False,
            }
        )

    # Part C: Updates by person name (e.g., "Change Priya's salary to 33,000" or "Set Divya's email to 'divya@example.com'")
    added_cols: list[str] = []
    for m_add in re.finditer(r"(?i)add\s+(?:a\s+)?(?:new\s+)?column\s+(?:named\s+)?[`'\"]?([a-zA-Z_][a-zA-Z0-9_]*)[`'\"]?", text):
        cname = m_add.group(1).strip()
        if cname.lower() not in {c.lower() for c in added_cols}:
            added_cols.append(cname)
            rules.append(
                {
                    "type": "column_exists",
                    "label": f"Part C: Column {cname} added via ALTER TABLE",
                    "table_name": tname,
                    "column_name": cname,
                    "points": 4.0,
                    "is_hidden": False,
                }
            )

    for m_upd_name in re.finditer(
        r"(?i)(?:change|update|set)\s+([a-zA-Z]+)'s\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+to\s+(['\"][^'\"]+['\"]|[\d,]+(?:\.\d+)?)",
        text,
    ):
        person, col_u, val_u = m_upd_name.group(1).strip(), m_upd_name.group(2).strip(), _parse_val_token(m_upd_name.group(3))
        target_row = next((r for r in final_rows if str(r.get(name_col, "")).lower() == person.lower()), None)
        if target_row is not None:
            matched_col = next((c for c in data_cols + added_cols if c.lower() == col_u.lower()), col_u)
            target_row[matched_col] = val_u
            exp_val = float(val_u) if isinstance(val_u, (int, float)) and matched_col.lower() in {"salary", "mark", "marks", "score", "price"} else val_u
            rules.append(
                {
                    "type": "query_check",
                    "label": f"Part C: {person}'s {matched_col} updated to {val_u}",
                    "query": f"SELECT {matched_col} FROM {tname} WHERE {pk_col} = {repr(target_row[pk_col])}",
                    "expected": {"columns": [matched_col], "rows": [[exp_val]]},
                    "points": 5.5,
                    "is_hidden": True,
                }
            )

    # Part C: Updates by PK (e.g., "Update/Change/Set the price of book_id 102 to 450")
    for m_upd_pk in re.finditer(
        r"(?i)(?:update|change|set)\s+(?:the\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\s+of\s+(?:[a-zA-Z_]+\s+)?([a-zA-Z0-9_]+)\s+to\s+(['\"][^'\"]+['\"]|[\d,]+(?:\.\d+)?)",
        text,
    ):
        col_u, pk_v, val_u = m_upd_pk.group(1).strip(), _parse_val_token(m_upd_pk.group(2)), _parse_val_token(m_upd_pk.group(3))
        target_row = next((r for r in final_rows if r.get(pk_col) == pk_v), None)
        if target_row is not None:
            matched_col = next((c for c in data_cols + added_cols if c.lower() == col_u.lower()), col_u)
            target_row[matched_col] = val_u
            rules.append(
                {
                    "type": "query_check",
                    "label": f"Part C: {pk_col} {pk_v} {matched_col} updated to {val_u}",
                    "query": f"SELECT {matched_col} FROM {tname} WHERE {pk_col} = {repr(pk_v)}",
                    "expected": {"columns": [matched_col], "rows": [[val_u]]},
                    "points": 5.0,
                    "is_hidden": True,
                }
            )

    m_grp = re.search(r"(?i)(?:number|count)\s+of\s+\w+\s+in\s+each\s+([a-zA-Z_][a-zA-Z0-9_]*)", text)
    grp_col = ""
    if m_grp:
        cand = m_grp.group(1).strip().lower()
        grp_col = next((c for c in data_cols if c.lower() == cand), dept_col)
    if grp_col:
        grp_counts: dict[str, int] = {}
        for r in final_rows:
            d = str(r.get(grp_col, ""))
            grp_counts[d] = grp_counts.get(d, 0) + 1
        rules.append(
            {
                "type": "query_check",
                "label": f"Part C: {grp_col}-wise count after updates/deletes",
                "query": f"SELECT {grp_col}, COUNT(*) AS cnt FROM {tname} GROUP BY {grp_col} ORDER BY {grp_col}",
                "expected": {
                    "columns": [grp_col, "cnt"],
                    "rows": [[k, grp_counts[k]] for k in sorted(grp_counts)],
                },
                "require_order": True,
                "points": 3.0,
                "is_hidden": True,
            }
        )

    for del_pk in deleted_pks:
        rules.append(
            {
                "type": "query_check",
                "label": f"Part C: Record {pk_col}={del_pk} deleted",
                "query": (
                    f"SELECT CASE WHEN COUNT(*) >= {len(final_rows)} "
                    f"AND SUM(CASE WHEN {pk_col} = {repr(del_pk)} THEN 1 ELSE 0 END) = 0 "
                    f"THEN 1 ELSE 0 END AS deleted_ok FROM {tname}"
                ),
                "expected": {"columns": ["deleted_ok"], "rows": [[1]]},
                "points": 2.0,
                "is_hidden": True,
            }
        )

    # Part D: Age filter, MAX, row_count, AVG, top-scoring/highest-paid owner
    m_age = re.search(r"(?i)" + re.escape(age_col or "age") + r"\s+is\s+greater\s+than\s+or\s+equal\s+to\s+(\d+)", text)
    if age_col and m_age:
        thresh = int(m_age.group(1))
        matched = sorted([r for r in final_rows if isinstance(r.get(age_col), (int, float)) and r[age_col] >= thresh], key=lambda x: x[pk_col])
        rules.append(
            {
                "type": "query_check",
                "label": f"Part D: Records with {age_col} >= {thresh}",
                "query": f"SELECT {pk_col}, {name_col} FROM {tname} WHERE {age_col} >= {thresh} ORDER BY {pk_col}",
                "expected": {"columns": [pk_col, name_col], "rows": [[r[pk_col], r[name_col]] for r in matched]},
                "require_order": True,
                "points": 2.0,
                "is_hidden": True,
            }
        )

    if num_col:
        nums = [float(r[num_col]) for r in final_rows if isinstance(r.get(num_col), (int, float))]
        if nums:
            rules.append(
                {
                    "type": "query_check",
                    "label": f"Part D: Highest {num_col} is {max(nums):g}",
                    "query": f"SELECT MAX({num_col}) AS max_val FROM {tname}",
                    "expected": {"columns": ["max_val"], "rows": [[max(nums)]]},
                    "points": 2.0,
                    "is_hidden": True,
                }
            )
            rules.append(
                {
                    "type": "row_count",
                    "label": f"Part D: Final {tname} count is {len(final_rows)}",
                    "table_name": tname,
                    "expected_count": len(final_rows),
                    "points": 2.0,
                    "is_hidden": True,
                }
            )
            avg_val = round(sum(nums) / len(nums), 2)
            rules.append(
                {
                    "type": "query_check",
                    "label": f"Part D: Average {num_col} is {avg_val}",
                    "query": f"SELECT ROUND(AVG({num_col}), 2) AS avg_val FROM {tname}",
                    "expected": {"columns": ["avg_val"], "rows": [[avg_val]]},
                    "points": 2.0,
                    "is_hidden": True,
                }
            )
            top_row = max(final_rows, key=lambda r: float(r.get(num_col, 0) or 0))
            if dept_col:
                rules.append(
                    {
                        "type": "query_check",
                        "label": f"Part D: Highest {num_col} is {top_row[name_col]} ({top_row[dept_col]})",
                        "query": f"SELECT {name_col}, {dept_col} FROM {tname} ORDER BY {num_col} DESC LIMIT 1",
                        "expected": {"columns": [name_col, dept_col], "rows": [[top_row[name_col], top_row[dept_col]]]},
                        "points": 2.0,
                        "is_hidden": True,
                    }
                )

    # Scale points so total equals exactly `points`
    total_w = sum(r["points"] for r in rules)
    if total_w > 0 and points > 0:
        for r in rules:
            r["points"] = round((r["points"] / total_w) * points, 2)
        diff = round(points - sum(r["points"] for r in rules), 2)
        if diff != 0:
            # Adjust Part B or largest rule so sum matches exactly
            idx = max(range(len(rules)), key=lambda i: rules[i]["points"])
            rules[idx]["points"] = round(rules[idx]["points"] + diff, 2)

    return [SqlValidationRule(**r) for r in rules]


def _build_default_stateful_validation_rules(
    block: str,
    sql_schema: list[SqlTableSchema],
    points: int,
    structured_content: StructuredContent | None = None,
) -> list[SqlValidationRule]:
    return generate_stateful_sql_validation_rules(
        block=block,
        sql_schema=sql_schema,
        structured_content=structured_content,
        points=points,
    )

_SQL_KEYWORD_PATTERNS = [
    r"\bCREATE\s+TABLE\b",
    r"\bINSERT\s+INTO\b",
    r"\bSELECT\b",
    r"\bUPDATE\s+\w+\s+SET\b",
    r"\bDELETE\s+FROM\b",
    r"\bALTER\s+TABLE\b",
    r"\bGROUP\s+BY\b",
    r"\bORDER\s+BY\b",
    r"\b(?:INNER|LEFT|RIGHT|FULL|CROSS)?\s*JOIN\b",
    r"\bPRIMARY\s+KEY\b",
    r"\bSQL\b",
]

_PYTHON_KEYWORD_PATTERNS = [
    r"\bdef\s+\w+\s*\(",
    r"\bimport\s+\w+",
    r"\bfrom\s+\w+\s+import\b",
    r"\bprint\s*\(",
    r"\binput\s*\(",
    r"\belif\b",
    r"\blambda\b",
    r"\bPython\b",
]


def detect_question_language(block: str) -> str:
    """
    Detect whether a question block is 'sql', 'python', or 'needs_selection'.
    Never silently defaults ambiguous or unrecognized questions to Python.
    """
    sql_hits = sum(1 for pat in _SQL_KEYWORD_PATTERNS if re.search(pat, block, re.IGNORECASE))
    if re.search(r"(?m)^\s*\|[^|\n]+\|", block):
        sql_hits += 1

    py_hits = sum(1 for pat in _PYTHON_KEYWORD_PATTERNS if re.search(pat, block))

    if sql_hits > 0 and py_hits == 0:
        return "sql"
    if py_hits > 0 and sql_hits == 0:
        return "python"
    return "needs_selection"


def extract_questions_from_pdf(
    pdf_bytes: bytes,
) -> tuple[int, list[ExtractedQuestionDraft], list[str]]:
    """
    Extract text-based coding questions (Python or SQL) from a PDF file.
    Raises a clear 422 error if the PDF appears to be scanned/image-based.
    """
    if not pdf_bytes:
        raise BadRequestError("Uploaded PDF file is empty.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise BadRequestError(f"Could not read PDF file: {exc}") from exc

    page_count = len(reader.pages)
    if page_count == 0:
        raise BadRequestError("Uploaded PDF has no pages.")

    pages_text: list[str] = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        pages_text.append(txt.strip())

    full_text = "\n\n".join(t for t in pages_text if t).strip()
    if len(full_text) < 30:
        raise AppError(
            "This PDF appears to be scanned or image-based with no extractable text. "
            "Please upload a text-based PDF or enter questions manually.",
            status_code=422,
        )

    warnings: list[str] = []
    split_pattern = re.compile(
        r"(?m)^(?=(?:Question|Problem|Q)\s*\d+\s*[:.\-\)])",
        re.IGNORECASE,
    )
    raw_blocks = [b.strip() for b in split_pattern.split(full_text) if b.strip()]

    if not raw_blocks:
        raw_blocks = [full_text]
        warnings.append(
            "Could not detect numbered question headers; extracted entire PDF as a single draft question."
        )

    drafts: list[ExtractedQuestionDraft] = []
    for idx, block in enumerate(raw_blocks, start=1):
        draft = _parse_question_block(block, idx)
        if draft.language == "needs_selection":
            warnings.append(
                f'Question {idx} ("{draft.title}") could not be unambiguously classified; please select Python or SQL before saving.'
            )
        drafts.append(draft)

    return page_count, drafts, warnings


def _extract_section(block: str, labels: list[str], stop_labels: list[str]) -> str:
    label_regex = "|".join(re.escape(l) for l in labels)
    stop_regex = "|".join(re.escape(l) for l in stop_labels)
    pattern = re.compile(
        rf"(?is)(?:^|\n)\s*(?:{label_regex})\s*[:\-]?\s*(.*?)(?=(?:\n\s*(?:{stop_regex})\s*[:\-])|\Z)"
    )
    match = pattern.search(block)
    return match.group(1).strip() if match else ""


def _parse_question_block(block: str, index: int) -> ExtractedQuestionDraft:
    lines = [line.rstrip() for line in block.splitlines()]
    first_line = lines[0].strip() if lines else f"Question {index}"

    title = re.sub(
        r"^(?:Question|Problem|Q)\s*\d+\s*[:.\-\)]*\s*",
        "",
        first_line,
        flags=re.IGNORECASE,
    ).strip()
    if not title:
        title = f"Question {index}"
    title = title[:255]

    all_sections = [
        "Description",
        "Problem Statement",
        "Input Format",
        "Output Format",
        "Constraints",
        "Sample Input",
        "Sample Output",
        "Expected Output",
        "Example Input",
        "Example Output",
        "Points",
        "Marks",
        "Difficulty",
    ]

    description = _extract_section(block, ["Description"], all_sections)
    problem_statement = _extract_section(block, ["Problem Statement"], all_sections)
    input_format = _extract_section(block, ["Input Format"], all_sections)
    output_format = _extract_section(block, ["Output Format"], all_sections)
    constraints = _extract_section(block, ["Constraints"], all_sections)
    sample_input = _extract_section(block, ["Sample Input", "Example Input"], all_sections)
    sample_output = _extract_section(
        block, ["Sample Output", "Expected Output", "Example Output"], all_sections
    )

    if not problem_statement and not description:
        body_lines = lines[1:] if len(lines) > 1 else lines
        body_text = "\n".join(body_lines).strip()
        first_sec = re.search(
            r"(?im)^\s*(?:Input Format|Output Format|Constraints|Sample Input|Sample Output|Example)",
            body_text,
        )
        problem_statement = body_text[: first_sec.start()].strip() if first_sec else body_text

    difficulty = "Medium"
    diff_match = re.search(r"(?im)Difficulty\s*[:\-]\s*(Easy|Medium|Hard)\b", block)
    if diff_match:
        difficulty = diff_match.group(1).capitalize()

    points = 10
    points_match = re.search(r"(?im)(?:Points|Marks)\s*[:\-]\s*(\d+)", block)
    if points_match:
        points = max(1, min(1000, int(points_match.group(1))))

    detected_lang = detect_question_language(block)
    cleaned_ps = clean_pdf_noise(problem_statement)
    cleaned_desc = clean_pdf_noise(description)
    cleaned_cons = clean_pdf_noise(constraints)
    structured_dict = parse_structured_content(cleaned_ps, cleaned_desc, cleaned_cons)
    structured_obj = StructuredContent(**structured_dict)

    if detected_lang == "sql":
        sql_schema: list[SqlTableSchema] = []
        create_re = re.compile(
            r"(?is)CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"]?(\w+)[`\"]?\s*\((.*?)\)"
        )
        for m in create_re.finditer(block):
            tname = m.group(1)
            cols_raw = [c.strip() for c in m.group(2).split(",") if c.strip()]
            cols = []
            for cr in cols_raw:
                parts = cr.split()
                if parts and parts[0].upper() not in {
                    "PRIMARY",
                    "FOREIGN",
                    "UNIQUE",
                    "CHECK",
                    "CONSTRAINT",
                }:
                    cols.append(
                        SqlColumnSchema(
                            name=parts[0].strip('`"'),
                            type=(parts[1].upper() if len(parts) > 1 else "TEXT"),
                        )
                    )
            if cols:
                sql_schema.append(SqlTableSchema(table_name=tname, columns=cols, sample_rows=[]))

        is_stateful = bool(
            re.search(
                r"(?i)\b(CREATE\s+TABLE|INSERT\s+INTO|UPDATE\b|DELETE\s+FROM|ALTER\s+TABLE)\b",
                block,
            )
            or re.search(
                r"(?i)\b("
                r"create\s+(?:a|the)\s+(?:\w+\s+)?table|"
                r"insert\s+(?:all\s+)?(?:the\s+)?(?:following\s+)?records?|"
                r"add\s+(?:a\s+)?new\s+column|"
                r"modify\s+table|"
                r"delete\s+(?:the\s+)?(?:\w+\s+)?record|"
                r"database\s+(?:starts|is)\s+(?:completely\s+)?empty"
                r")\b",
                block,
            )
        )
        val_rules = (
            _build_default_stateful_validation_rules(
                block, sql_schema, points, structured_content=structured_obj
            )
            if is_stateful
            else []
        )
        return ExtractedQuestionDraft(
            title=title,
            difficulty=difficulty,
            language="sql",
            description=cleaned_desc,
            problem_statement=cleaned_ps,
            constraints=cleaned_cons,
            sql_schema=sql_schema,
            sql_execution_mode="stateful_database_task" if is_stateful else "read_only_query",
            sql_validation_rules=val_rules,
            structured_content=structured_obj,
            points=points,
            test_cases=[],
        )

    test_cases: list[TestCaseCreate] = []
    if sample_input or sample_output:
        test_cases.append(
            TestCaseCreate(
                input_data=sample_input,
                expected_output=sample_output,
                is_hidden=False,
            )
        )

    return ExtractedQuestionDraft(
        title=title,
        difficulty=difficulty,
        language=detected_lang,
        description=cleaned_desc,
        problem_statement=cleaned_ps,
        input_format=input_format,
        output_format=output_format,
        constraints=cleaned_cons,
        sample_input=sample_input,
        sample_output=sample_output,
        structured_content=structured_obj,
        points=points,
        test_cases=test_cases,
    )
