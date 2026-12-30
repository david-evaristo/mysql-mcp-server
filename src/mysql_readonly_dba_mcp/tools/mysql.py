"""
MCP tools — explicitly registered via register_tools(mcp).

Tools delegate all logic to repositories — they do not know about aiomysql.
"""
from collections.abc import Awaitable
from typing import Annotated, Any

from fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from mysql_readonly_dba_mcp import audit
from mysql_readonly_dba_mcp.db import get_query_repo, get_schema_repo
from mysql_readonly_dba_mcp.handler import run_tool
from mysql_readonly_dba_mcp.logging_config import logger

_READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


async def _run_audited_query(
    tool_name: str,
    coro: Awaitable[dict[str, Any]],
    sql: str,
    database: str | None,
) -> dict[str, Any]:
    """Execute a query coroutine through run_tool and record an audit log entry."""
    status = "error"
    try:
        result = await run_tool(tool_name, coro, logger)
        status = "success"
        return result
    finally:
        audit.log_query_event(tool=tool_name, sql=sql, database=database, status=status)


def register_tools(mcp: FastMCP) -> None:
    """Register all tools on the provided MCP server."""

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def list_databases(ctx: Context) -> list[str]:
        """
        List all databases available in the MySQL cluster.
        Use this tool first to discover which databases exist.
        """
        repo = await get_schema_repo(ctx)
        return await run_tool("list_databases", repo.list_databases(), logger)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def list_tables(
        database: Annotated[str, Field(description="Database name (e.g. my_database).")],
        ctx: Context,
    ) -> list[dict[str, Any]]:
        """
        List all tables in a specific database with basic information.

        Args:
            database: Database name (e.g. my_database)
            ctx:      Injected FastMCP request context.
        """
        repo = await get_schema_repo(ctx)
        return await run_tool("list_tables", repo.list_tables(database), logger)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def describe_table(
        database: Annotated[str, Field(description="Database name.")],
        table: Annotated[str, Field(description="Table name.")],
        ctx: Context,
    ) -> dict[str, Any]:
        """
        Return the full structure of a table: columns, types, indexes, and constraints.

        Args:
            database: Database name
            table:    Table name
            ctx:      Injected FastMCP request context.
        """
        repo = await get_schema_repo(ctx)
        return await run_tool("describe_table", repo.describe_table(database, table), logger)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def execute_query(
        sql: Annotated[str, Field(description="SELECT query only. Use `database.table` or set `database`.")],
        ctx: Context,
        database: Annotated[str | None, Field(description="Optional default database for the query.")] = None,
        limit: Annotated[int, Field(description="Maximum rows returned (1 to 500).", ge=1, le=500)] = 100,
    ) -> dict[str, Any]:
        """
        Execute a SELECT query on the MySQL cluster. Read-only access only.

        Args:
            sql:      SQL query — SELECT only. Use `database.table` or set `database`.
            ctx:      Injected FastMCP request context.
            database: (optional) Default database for the query. Can be omitted when using
                      full qualification (e.g. my_database.users).
            limit:    Maximum rows returned (default 100, maximum 500).
        """
        repo = await get_query_repo(ctx)
        return await _run_audited_query(
            "execute_query",
            repo.execute_query(sql, database, limit),
            sql=sql,
            database=database,
        )

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def search_tables(
        pattern: Annotated[str, Field(description="SQL LIKE pattern (e.g. '%user%', 'account_%').")],
        ctx: Context,
        database: Annotated[str | None, Field(description="Optional database to restrict the search.")] = None,
    ) -> list[dict[str, Any]]:
        """
        Search tables by name (supports SQL LIKE pattern: % and _).

        Args:
            pattern:  Search pattern (e.g. '%user%', '%payment%', 'account_%')
            ctx:      Injected FastMCP request context.
            database: (optional) Restricts the search to a specific database.
        """
        repo = await get_schema_repo(ctx)
        return await run_tool("search_tables", repo.search_tables(pattern, database), logger)

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def get_table_sample(
        database: Annotated[str, Field(description="Database name.")],
        table: Annotated[str, Field(description="Table name.")],
        ctx: Context,
        rows: Annotated[int, Field(description="Number of sample rows (1 to 20).", ge=1, le=20)] = 5,
    ) -> dict[str, Any]:
        """
        Return a sample of rows from a table to understand the data format.

        Args:
            database: Database name
            table:    Table name
            ctx:      Injected FastMCP request context.
            rows:     Number of sample rows (default 5, maximum 20)
        """
        repo = await get_query_repo(ctx)
        # Audit display string only; never executed.
        sql_repr = f"SELECT * FROM `{database}`.`{table}` LIMIT {max(1, min(rows, 20))}"  # nosec B608
        return await _run_audited_query(
            "get_table_sample",
            repo.get_table_sample(database, table, rows),
            sql=sql_repr,
            database=database,
        )

    @mcp.tool(annotations=_READ_ONLY_ANNOTATIONS)
    async def explain_query(
        sql: Annotated[str, Field(description="SELECT query to analyze (do not include EXPLAIN prefix).")],
        ctx: Context,
        database: Annotated[str | None, Field(description="Optional default database for the query.")] = None,
    ) -> dict[str, Any]:
        """
        Return the MySQL execution plan (EXPLAIN FORMAT=JSON) for a read-only SELECT query.

        Use this tool before running heavy queries on large tables to inspect index usage,
        estimated rows scanned, and query cost.

        Args:
            sql:      SELECT query only (without the EXPLAIN keyword).
            ctx:      Injected FastMCP request context.
            database: (optional) Default database for the query.
        """
        repo = await get_query_repo(ctx)
        return await _run_audited_query(
            "explain_query",
            repo.explain_query(sql, database),
            sql=sql,
            database=database,
        )
