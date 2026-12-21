"""Deterministic parser to reconstruct tables, paragraphs, parts, and instructions from PDF/plain text."""

import re
from typing import Any

_NOISE_LINE_RE = re.compile(
    r"^(?:Page\s+\d+(?:\s+of\s+\d+)?|KODETEST\s+.*Assessment.*|End\s+of\s+Question\s+Paper)\s*$",
    re.IGNORECASE,
)

_SECTION_HEADING_RE = re.compile(
    r"^(Part\s+[A-Z]\b.*|Important\s+Instructions\s*:?|Your\s+Task\s*:?|Tasks?\s*:?|Requirements?\s*:?)\s*$",
    re.IGNORECASE,
)

_SQL_TYPES = {
    "INTEGER",
    "INT",
    "TEXT",
    "REAL",
    "FLOAT",
    "NUMERIC",
    "BOOLEAN",
    "BOOL",
    "BLOB",
    "DATE",
    "DATETIME",
    "VARCHAR",
    "CHAR",
    "DECIMAL",
}

_LIST_ITEM_RE = re.compile(r"^(?:\d+[.)]\s+|[-*•]\s+)")


def clean_pdf_noise(text: str) -> str:
    """Remove PDF page headers, footers, and page numbers without losing question content."""
    cleaned_lines = []
    for line in (text or "").replace("\r\n", "\n").splitlines():
        if _NOISE_LINE_RE.match(line.strip()):
            continue
        cleaned_lines.append(line.rstrip())
    return "\n".join(cleaned_lines).strip()


def _unwrap_prose_lines(lines: list[str]) -> list[str]:
    """
    Merge soft-wrapped PDF lines into clean paragraphs while preserving
    paragraph breaks and numbered/bulleted list items.
    """
    paragraphs: list[str] = []
    buf: list[str] = []

    def _flush():
        if buf:
            paragraphs.append(" ".join(buf).strip())
            buf.clear()

    for raw in lines:
        line = raw.strip()
        if not line:
            _flush()
            continue

        if _LIST_ITEM_RE.match(line):
            _flush()
            buf.append(line)
            continue

        if buf:
            prev = buf[-1]
            # Keep list items separate if current line doesn't look like a continuation
            if _LIST_ITEM_RE.match(prev) and line[0].isupper() and prev.endswith((".", ")", ":")):
                _flush()
                buf.append(line)
            elif prev.endswith((".", "!", "?", ":")) and line[0].isupper() and len(prev) < 60:
                _flush()
                buf.append(line)
            else:
                buf.append(line)
        else:
            buf.append(line)

    _flush()
    return paragraphs


def _is_short_header_token(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 28:
        return False
    if s.endswith((".", "!", "?", ";")) or _LIST_ITEM_RE.match(s):
        return False
    return True


def _extract_tables_from_lines(
    lines: list[str], section_title: str = ""
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Detect pipe-delimited tables and stacked PDF cell tables in a block of lines.
    Returns (extracted_tables, remaining_non_table_lines).
    """
    tables: list[dict[str, Any]] = []
    remaining: list[str] = []
    non_empty = [l.strip() for l in lines if l.strip()]

    i = 0
    n = len(non_empty)
    while i < n:
        line = non_empty[i]

        # 1. Pipe-delimited table
        if line.startswith("|") and "|" in line[1:]:
            pipe_lines = []
            while i < n and non_empty[i].startswith("|"):
                pipe_lines.append(non_empty[i])
                i += 1
            parsed_rows = []
            for pl in pipe_lines:
                cells = [c.strip() for c in pl.strip("|").split("|")]
                if all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                    continue
                parsed_rows.append(cells)
            if len(parsed_rows) >= 2:
                tables.append(
                    {
                        "title": section_title or "Table",
                        "kind": "records",
                        "columns": parsed_rows[0],
                        "rows": parsed_rows[1:],
                    }
                )
            else:
                remaining.extend(pipe_lines)
            continue

        # 2. Stacked 3-column Schema Table: Column / Data type / Constraint
        if (
            i + 5 < n
            and re.match(r"^Column(?:\s+Name)?$", line, re.IGNORECASE)
            and re.match(r"^Data\s*type$", non_empty[i + 1], re.IGNORECASE)
            and re.match(r"^Constraints?$", non_empty[i + 2], re.IGNORECASE)
        ):
            cols = [line, non_empty[i + 1], non_empty[i + 2]]
            i += 3
            rows: list[list[str]] = []
            while i + 2 < n:
                c1, c2, c3 = non_empty[i], non_empty[i + 1], non_empty[i + 2]
                if _SECTION_HEADING_RE.match(c1) or _LIST_ITEM_RE.match(c1):
                    break
                if c2.strip().upper().split("(")[0] not in _SQL_TYPES:
                    break
                rows.append([c1, c2, c3])
                i += 3
            if rows:
                tables.append(
                    {
                        "title": section_title or "Required Table Structure",
                        "kind": "schema",
                        "columns": cols,
                        "rows": rows,
                    }
                )
            else:
                remaining.extend(cols)
            continue

        # 3. Stacked N-column Data Records Table (e.g. student_id, student_name, ..., followed by 101, Arun, ...)
        if _is_short_header_token(line):
            matched_table = None
            for k in range(3, 9):
                if i + k * 3 > n:
                    continue
                headers = non_empty[i : i + k]
                if not all(_is_short_header_token(h) for h in headers):
                    continue
                # Check if headers look like column names (snake_case or short words) and first row starts with an ID/number
                first_cell = non_empty[i + k]
                if not re.match(r"^\d+$", first_cell):
                    continue
                # Verify at least 2 rows where every k-th cell (row start) is numeric
                rows_found: list[list[str]] = []
                j = i + k
                while j + k <= n:
                    row_slice = non_empty[j : j + k]
                    if not re.match(r"^\d+$", row_slice[0]):
                        break
                    if any(_SECTION_HEADING_RE.match(c) or _LIST_ITEM_RE.match(c) for c in row_slice):
                        break
                    rows_found.append(row_slice)
                    j += k
                if len(rows_found) >= 2:
                    matched_table = (headers, rows_found, j)
                    break
            if matched_table:
                headers, rows_found, next_idx = matched_table
                tables.append(
                    {
                        "title": section_title or "Sample Records",
                        "kind": "records",
                        "columns": headers,
                        "rows": rows_found,
                    }
                )
                i = next_idx
                continue

        remaining.append(line)
        i += 1

    return tables, remaining


def parse_structured_content(
    raw_text: str,
    description: str = "",
    constraints: str = "",
) -> dict[str, Any]:
    """
    Convert raw PDF or plain-text question text into structured LeetCode-style sections:
    - overview: list of clean paragraphs
    - tables: list of {title, kind, columns, rows}
    - parts: list of {title, description, items}
    - instructions: list of instruction/constraint strings
    """
    cleaned = clean_pdf_noise(raw_text)
    raw_lines = cleaned.splitlines()

    sections: list[tuple[str, list[str]]] = []
    current_title = "__overview__"
    current_lines: list[str] = []

    for line in raw_lines:
        stripped = line.strip()
        if _SECTION_HEADING_RE.match(stripped):
            sections.append((current_title, current_lines))
            current_title = stripped.rstrip(":")
            current_lines = []
        else:
            current_lines.append(line)
    sections.append((current_title, current_lines))

    overview_paragraphs: list[str] = []
    if description.strip():
        overview_paragraphs.extend(_unwrap_prose_lines(clean_pdf_noise(description).splitlines()))

    tables: list[dict[str, Any]] = []
    parts: list[dict[str, Any]] = []
    instructions: list[str] = []

    for sec_title, sec_lines in sections:
        if sec_title == "__overview__":
            extracted_tbls, rem = _extract_tables_from_lines(sec_lines, "Table")
            tables.extend(extracted_tbls)
            overview_paragraphs.extend(_unwrap_prose_lines(rem))
            continue

        if re.match(r"^(?:Important\s+Instructions|Instructions)\b", sec_title, re.IGNORECASE):
            inst_buf: list[str] = []
            for raw_l in sec_lines:
                s_l = raw_l.strip()
                if not s_l:
                    if inst_buf:
                        instructions.append(" ".join(inst_buf))
                        inst_buf.clear()
                    continue
                inst_buf.append(s_l)
                if s_l.endswith((".", "!", ":")):
                    instructions.append(" ".join(inst_buf))
                    inst_buf.clear()
            if inst_buf:
                instructions.append(" ".join(inst_buf))
            continue

        extracted_tbls, rem = _extract_tables_from_lines(sec_lines, sec_title)
        tables.extend(extracted_tbls)

        prose_and_items = _unwrap_prose_lines(rem)
        part_desc_lines: list[str] = []
        part_items: list[str] = []
        for entry in prose_and_items:
            if _LIST_ITEM_RE.match(entry):
                part_items.append(entry)
            else:
                part_desc_lines.append(entry)

        parts.append(
            {
                "title": sec_title,
                "description": "\n\n".join(part_desc_lines),
                "items": part_items,
            }
        )

    if constraints.strip():
        for cl in clean_pdf_noise(constraints).splitlines():
            s = cl.strip()
            if s:
                instructions.append(s)

    return {
        "overview": overview_paragraphs,
        "tables": tables,
        "parts": parts,
        "instructions": instructions,
    }
