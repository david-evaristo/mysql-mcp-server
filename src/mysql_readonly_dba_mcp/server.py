"""Entry point for python -m mysql_readonly_dba_mcp.server — selects transport via env."""
import logging
import os

from mysql_readonly_dba_mcp.config import get_transport
from mysql_readonly_dba_mcp.initialization import mcp
from mysql_readonly_dba_mcp.logging_config import configure_logging

if __name__ == "__main__":
    configure_logging()
    logger = logging.getLogger("mysql-mcp")
    transport = get_transport()
    logger.info("MCP transport: %s", transport)
    if transport == "http":
        host = os.getenv("MCP_HOST", "127.0.0.1")
        port = int(os.getenv("PORT", "8000"))
        mcp.run(transport="streamable-http", host=host, port=port)
    else:
        mcp.run(transport="stdio")
