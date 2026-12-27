"""MCP prompts — explicitly registered via register_prompts(mcp)."""
from fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    """Register all prompts on the provided MCP server."""

    @mcp.prompt
    def explore_database(database: str | None = None) -> str:
        """Guide the assistant through exploring a MySQL database schema."""
        if database:
            return (
                f"Explore the '{database}' database using list_tables(database='{database}'). "
                "For the most relevant tables, call describe_table to inspect columns and indexes, "
                "then use get_table_sample to preview a few rows before writing SELECT queries."
            )
        return (
            "Discover the available databases with list_databases, pick the target database, "
            "and inspect its tables using list_tables and describe_table."
        )

    @mcp.prompt
    def write_safe_query(goal: str, database: str | None = None) -> str:
        """Guide the assistant to build a safe, read-only SELECT query for a goal."""
        scope = f"in database '{database}'" if database else "across the cluster"
        return (
            f"Goal: {goal}\n\n"
            f"1. Inspect the schema {scope} using list_tables / describe_table first.\n"
            "2. Write a single read-only SELECT query with explicit column names and a reasonable LIMIT.\n"
            "3. Run it with execute_query and summarize the results clearly."
        )
