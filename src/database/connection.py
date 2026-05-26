# Desenvolvido por L. A. Leandro Sao Jose dos Campos- SP - 26/05/2026

import os
from typing import Any

import psycopg2
import psycopg2.extras


def get_connection():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Please configure it with your PostgreSQL/Neon DB connection string."
        )
    return psycopg2.connect(database_url)


def execute_query(sql: str) -> list[dict[str, Any]]:
    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        if conn is not None:
            conn.close()
