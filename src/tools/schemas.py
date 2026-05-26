# Desenvolvido por L. A. Leandro Sao Jose dos Campos- SP - 26/05/2026

from typing import Any

from mcp.types import Tool, TextContent

from src.database.connection import execute_query
from src.guardrails.ast_validator import validate_and_sanitize_sql

SCHEMA_QUERY = """
SELECT
    table_name,
    column_name,
    data_type,
    is_nullable,
    character_maximum_length
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
"""

GET_DATABASE_SCHEMA_TOOL = Tool(
    name="get_database_schema",
    description=(
        "Retrieves the complete database schema including all tables, "
        "column names, data types, and nullability from the public schema. "
        "Use this tool first to understand the data model before formulating queries."
    ),
    inputSchema={
        "type": "object",
        "properties": {},
    },
)

EXECUTE_READONLY_QUERY_TOOL = Tool(
    name="execute_readonly_query",
    description=(
        "Executes a read-only SQL SELECT query against the database. "
        "The query passes through an AST-based guardrail that enforces: "
        "(1) only SELECT statements are allowed, "
        "(2) no DDL/DML commands (DROP, DELETE, INSERT, UPDATE, ALTER, etc.), "
        "(3) a LIMIT clause is always enforced (default 100 rows). "
        "Use this to extract structured data for analysis."
    ),
    inputSchema={
        "type": "object",
        "properties": {
            "sql_query": {
                "type": "string",
                "description": "The read-only SQL SELECT query to execute",
            },
        },
        "required": ["sql_query"],
    },
)


async def handle_get_database_schema() -> list[TextContent]:
    rows = execute_query(SCHEMA_QUERY)
    schema_lines = []
    current_table = None
    for row in rows:
        table = row["table_name"]
        if table != current_table:
            schema_lines.append(f"\n## {table}")
            current_table = table
        nullable = "NULL" if row["is_nullable"] == "YES" else "NOT NULL"
        col_type = row["data_type"]
        if row.get("character_maximum_length"):
            col_type = f"{col_type}({row['character_maximum_length']})"
        schema_lines.append(f"  - {row['column_name']}: {col_type} ({nullable})")
    text = "\n".join(schema_lines).strip()
    return [TextContent(type="text", text=text)]


async def handle_execute_readonly_query(
    sql_query: str,
) -> list[TextContent]:
    sanitized_sql = validate_and_sanitize_sql(sql_query)
    rows = execute_query(sanitized_sql)
    text = format_results(sanitized_sql, rows)
    return [TextContent(type="text", text=text)]


def format_results(sql: str, rows: list[dict[str, Any]]) -> str:
    if not rows:
        return f"Query executed successfully. No rows returned.\n\nSQL: {sql}"

    headers = list(rows[0].keys())
    col_widths = {
        h: max(len(str(h)), max((len(str(r[h])) for r in rows), default=0))
        for h in headers
    }

    separator = "+".join("-" * (col_widths[h] + 2) for h in headers)
    header_row = "| " + " | ".join(h.ljust(col_widths[h]) for h in headers) + " |"

    lines = [separator, header_row, separator]
    for row in rows:
        values = "| " + " | ".join(
            str(row[h]).ljust(col_widths[h]) for h in headers
        ) + " |"
        lines.append(values)
    lines.append(separator)

    summary = f"\n{len(rows)} row(s) returned."
    return "\n".join(lines) + summary
