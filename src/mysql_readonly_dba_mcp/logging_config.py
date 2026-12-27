"""Centralized logging configuration."""
import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logging format and verbosity on stderr (safe for stdio MCP)."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        stream=sys.stderr,
    )


logger = logging.getLogger("mysql-mcp")
