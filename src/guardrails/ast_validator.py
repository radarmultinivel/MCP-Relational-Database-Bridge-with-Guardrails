# Desenvolvido por L. A. Leandro Sao Jose dos Campos- SP - 26/05/2026

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import Keyword

FORBIDDEN_DML = frozenset({
    'DELETE', 'INSERT', 'UPDATE', 'REPLACE', 'MERGE', 'CALL',
    'EXEC', 'EXECUTE',
})

FORBIDDEN_DDL = frozenset({
    'DROP', 'ALTER', 'TRUNCATE', 'CREATE', 'REVOKE', 'GRANT',
})

DEFAULT_LIMIT = 100


def _iter_tokens(token):
    yield token
    if token.is_group:
        for sub in token.tokens:
            yield from _iter_tokens(sub)


def _contains_forbidden(statement: Statement) -> bool:
    for token in _iter_tokens(statement):
        if token.ttype and token.ttype in Keyword:
            if token.value.upper() in (FORBIDDEN_DML | FORBIDDEN_DDL):
                return True
    return False


def _has_limit(statement: Statement) -> bool:
    for token in _iter_tokens(statement):
        if token.ttype and token.ttype in Keyword and token.value.upper() == 'LIMIT':
            return True
    return False


def validate_and_sanitize_sql(sql: str) -> str:
    if not sql or not sql.strip():
        raise ValueError("Empty or unparseable SQL query")

    parsed = sqlparse.parse(sql)

    if len(parsed) > 1:
        types = [s.get_type() for s in parsed]
        raise ValueError(
            f"Multi-statement queries are not allowed. "
            f"Found {len(parsed)} statements: {types}"
        )

    statement = parsed[0]
    stmt_type = statement.get_type()

    if stmt_type not in ('SELECT', 'UNKNOWN', None):
        raise ValueError(
            f"Only SELECT queries are permitted. "
            f"Detected statement type: '{stmt_type}'"
        )

    if _contains_forbidden(statement):
        raise ValueError(
            "Query contains forbidden DDL/DML operations "
            "(DROP, DELETE, INSERT, UPDATE, ALTER, TRUNCATE, etc.)"
        )

    if not _has_limit(statement):
        sql = sql.rstrip().rstrip(';') + f" LIMIT {DEFAULT_LIMIT}"

    return sql
