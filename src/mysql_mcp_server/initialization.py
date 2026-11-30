"""
Singleton for the FastMCP instance.

`mcp` is created at import time (required for the lifespan), but `from_env()`
and tool/resource registration are isolated in `_create_mcp()` to simplify
mocking in tests.
"""
from functools import partial

from dotenv import load_dotenv
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from mysql_mcp_server import handler as _handler
from mysql_mcp_server.config import DatabaseConfig
from mysql_mcp_server.db.lifespan import build_lifespan
from mysql_mcp_server.prompts.mysql import register_prompts
from mysql_mcp_server.rate_limiter import RateLimiter
from mysql_mcp_server.resources.mysql import register_resources
from mysql_mcp_server.tools.mysql import register_tools

load_dotenv()


def _create_mcp() -> FastMCP:
    """
    Instantiate and fully configure the FastMCP server.

    Separated from module-level code so tests can patch ``DatabaseConfig.from_env``
    before the singleton is created, without having to reload the module.
    """
    config = DatabaseConfig.from_env()
    if config.rate_limit > 0:
        _handler.configure_rate_limiter(RateLimiter(limit=config.rate_limit))
    else:
        _handler.configure_rate_limiter(None)
    _COMMON_GUIDANCE = (
        "Use list_databases to see available databases, list_tables to explore "
        "the schema, describe_table to see columns, and execute_query to query data."
    )
    if config.mode == "direct":
        instructions = (
            f"Read-only query server for a MySQL database, accessed via "
            f"direct connection to {config.host}:{config.port}. {_COMMON_GUIDANCE} "
            "If the connection fails, ask the user to verify database host, port, "
            "credentials, and network connectivity."
        )
    else:
        instructions = (
            "Read-only query server for a MySQL cluster, accessed via "
            f"a Teleport proxy running on localhost. {_COMMON_GUIDANCE} "
            "If the connection fails, ask the user to verify that a Teleport Database "
            "Access tunnel ('tsh db login' + 'tsh proxy db --tunnel') is running."
        )

    server = FastMCP(
        name="mysql-mcp-server",
        instructions=instructions,
        lifespan=partial(build_lifespan, config=config),
        mask_error_details=True,
    )
    register_tools(server)
    register_resources(server)
    register_prompts(server)

    @server.custom_route("/health", methods=["GET"])
    async def _health(_request: Request) -> Response:
        return JSONResponse({"status": "ok"})

    return server


mcp = _create_mcp()
