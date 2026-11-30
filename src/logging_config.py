"""Centralized logging configuration."""
import logging


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logging format and verbosity."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )


logger = logging.getLogger("mysql-mcp")
