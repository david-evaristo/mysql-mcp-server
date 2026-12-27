"""Console entry point — installed as `mysql-readonly-dba-mcp` (see [project.scripts] in pyproject.toml)."""
from mysql_readonly_dba_mcp.initialization import mcp
from mysql_readonly_dba_mcp.logging_config import configure_logging


def main() -> None:
    """Configure logging and run the MCP server over stdio."""
    configure_logging()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
