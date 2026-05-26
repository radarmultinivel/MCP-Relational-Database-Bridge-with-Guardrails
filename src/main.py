# Desenvolvido por L. A. Leandro Sao Jose dos Campos- SP - 26/05/2026

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from mcp.server import Server
from mcp.server.stdio import stdio_server

from src.tools.schemas import (
    GET_DATABASE_SCHEMA_TOOL,
    EXECUTE_READONLY_QUERY_TOOL,
    handle_get_database_schema,
    handle_execute_readonly_query,
)

app = Server("mcp-relational-db-bridge")


@app.list_tools()
async def list_tools():
    return [GET_DATABASE_SCHEMA_TOOL, EXECUTE_READONLY_QUERY_TOOL]


@app.call_tool()
async def call_tool(name: str, arguments: dict):
    if name == "get_database_schema":
        return await handle_get_database_schema()
    if name == "execute_readonly_query":
        sql_query = arguments.get("sql_query", "")
        return await handle_execute_readonly_query(sql_query)
    raise ValueError(f"Unknown tool: {name}")


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
