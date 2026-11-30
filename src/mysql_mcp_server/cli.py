"""Console entry point — installed as `mysql-mcp-server` (see [project.scripts] in pyproject.toml)."""
from mysql_mcp_server.initialization import mcp
from mysql_mcp_server.logging_config import configure_logging


def main() -> None:
    """Configure logging and run the MCP server over stdio."""
    configure_logging()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
