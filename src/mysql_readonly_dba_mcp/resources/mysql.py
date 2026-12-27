"""
MCP resources — explicitly registered via register_resources(mcp).

Resources delegate to SchemaRepository — no coupling to the driver.
"""
from fastmcp import Context, FastMCP
from fastmcp.exceptions import ResourceError

from mysql_readonly_dba_mcp.db import get_schema_repo
from mysql_readonly_dba_mcp.db.query_guard import validate_identifier
from mysql_readonly_dba_mcp.handler import run_tool
from mysql_readonly_dba_mcp.logging_config import logger


def register_resources(mcp: FastMCP) -> None:
    """Register all resources on the provided MCP server."""

    @mcp.resource("schema://databases", mime_type="text/plain")
    async def resource_databases(ctx: Context) -> str:
        """List all cluster databases as plain text."""
        repo = await get_schema_repo(ctx)
        dbs = await run_tool("resource_databases", repo.list_databases(), logger, error_cls=ResourceError)
        return "Databases available in the MySQL cluster:\n" + "\n".join(f"  - {d}" for d in dbs)

    @mcp.resource("schema://{database}/tables", mime_type="text/plain")
    async def resource_tables(database: str, ctx: Context) -> str:
        """List the tables in a specific database."""
        validate_identifier(database)

        repo = await get_schema_repo(ctx)
        tables = await run_tool("resource_tables", repo.list_tables(database), logger, error_cls=ResourceError)
        lines = [f"Tables in '{database}':\n"]
        for t in tables:
            table_name = t.get("table_name") or "<unknown>"
            size = t.get("size_mb") or 0
            approx = t.get("approx_rows") if t.get("approx_rows") is not None else "?"
            lines.append(f"  - {table_name}  (~{approx} rows, {size} MB)")
        return "\n".join(lines)

    @mcp.resource("schema://{database}/{table}", mime_type="text/plain")
    async def resource_table_details(database: str, table: str, ctx: Context) -> str:
        """Describe columns and indexes of a specific table."""
        validate_identifier(database)
        validate_identifier(table)

        repo = await get_schema_repo(ctx)
        info = await run_tool(
            "resource_table_details",
            repo.describe_table(database, table),
            logger,
            error_cls=ResourceError,
        )
        lines = [f"Table '{database}.{table}' columns:\n"]
        for col in info.get("columns", []):
            name = col.get("COLUMN_NAME", "?")
            col_type = col.get("COLUMN_TYPE", "?")
            nullable = "NULL" if col.get("IS_NULLABLE") == "YES" else "NOT NULL"
            key = f" [{col['COLUMN_KEY']}]" if col.get("COLUMN_KEY") else ""
            lines.append(f"  - {name}: {col_type} {nullable}{key}")
        indexes = info.get("indexes", [])
        if indexes:
            lines.append("\nIndexes:")
            for idx in indexes:
                idx_name = idx.get("INDEX_NAME", "?")
                col_name = idx.get("COLUMN_NAME", "?")
                lines.append(f"  - {idx_name} ({col_name})")
        return "\n".join(lines)
