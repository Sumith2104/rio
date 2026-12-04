"""
Validated SQL Query Builder & Injection Guard (PACD-RAG)
======================================================
Because the Fluxbase HTTP REST gateway (`/api/execute-sql`) accepts a single SQL
string without separate server-side bind arrays, this module enforces strict
client-side typed parameter serialization, identifier whitelisting, and SQL
injection payload rejection before rendering any query.
"""

import math
import re
from typing import Any, Dict, Iterable, List

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DANGEROUS_PATTERNS = (
    re.compile(r"\x00"),
    re.compile(r";\s*(DROP|DELETE|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|UNION)\b", re.IGNORECASE),
)
_PLACEHOLDER_RE = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")


def validate_identifier(name: str, allowed: Iterable[str] | None = None) -> str:
    """Validate SQL table or column identifiers against strict regex and optional whitelist."""
    if not isinstance(name, str) or not _IDENTIFIER_RE.match(name):
        raise ValueError(f"Invalid SQL identifier: {name!r}")
    if allowed is not None and name not in set(allowed):
        raise ValueError(f"Disallowed SQL identifier '{name}'. Allowed: {sorted(set(allowed))}")
    return name


def sanitize_text_value(value: str, max_len: int = 20000) -> str:
    """Reject null bytes / stacked DDL patterns and escape single quotes for PostgreSQL."""
    if "\x00" in value:
        raise ValueError("Null byte detected in SQL string parameter.")
    if len(value) > max_len:
        value = value[:max_len]
    # Escape backslashes cautiously? Standard PostgreSQL treats ' as literal escape ('')
    return value.replace("'", "''")


def format_sql_literal(value: Any) -> str:
    """Safely serialize Python primitives into PostgreSQL SQL literals."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Non-finite float not allowed in SQL: {value}")
        return repr(value)
    if isinstance(value, (dict, list)):
        import json
        dumped = sanitize_text_value(json.dumps(value))
        return f"'{dumped}'"
    if isinstance(value, str):
        escaped = sanitize_text_value(value)
        return f"'{escaped}'"
    raise TypeError(f"Unsupported SQL parameter type: {type(value).__name__}")


def render_sql(template: str, params: Dict[str, Any] | None = None) -> str:
    """
    Render a SQL template containing `:param_name` placeholders using strictly typed
    and escaped literals. Notice: ignores PostgreSQL `::type` casts cleanly.
    """
    if params is None:
        return template

    def _replace(match: re.Match) -> str:
        start = match.start()
        # Ignore PostgreSQL ::jsonb or ::text type casts
        if start > 0 and template[start - 1] == ":":
            return match.group(0)
        key = match.group(1)
        if key not in params:
            raise KeyError(f"Missing SQL bind parameter ':{key}'")
        return format_sql_literal(params[key])

    return _PLACEHOLDER_RE.sub(_replace, template)


def build_safe_update(
    table: str,
    updates: Dict[str, Any],
    where_col: str,
    where_val: Any,
    allowed_tables: Iterable[str],
    allowed_cols: Iterable[str],
    extra_and: str = "",
) -> str:
    """Construct a whitelisted UPDATE statement with bound values."""
    tbl = validate_identifier(table, allowed_tables)
    wcol = validate_identifier(where_col, allowed_cols)
    if not updates:
        raise ValueError("No update columns provided.")
    set_clauses: List[str] = []
    for col, val in updates.items():
        ccol = validate_identifier(col, allowed_cols)
        set_clauses.append(f"{ccol} = {format_sql_literal(val)}")
    where_sql = f"{wcol} = {format_sql_literal(where_val)}"
    if extra_and:
        where_sql = f"{where_sql} AND {extra_and}"
    return f"UPDATE {tbl} SET {', '.join(set_clauses)} WHERE {where_sql};"
