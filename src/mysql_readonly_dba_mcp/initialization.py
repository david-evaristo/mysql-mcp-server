"""
Singleton for the FastMCP instance.

`mcp` is created at import time (required for the lifespan), but `from_env()`
and tool/resource registration are isolated in `_create_mcp()` to simplify
mocking in tests.
"""
from functools import partial
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version

from dotenv import load_dotenv
from fastmcp import FastMCP
from mcp.types import Icon
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from mysql_readonly_dba_mcp import handler as _handler
from mysql_readonly_dba_mcp.config import DatabaseConfig
from mysql_readonly_dba_mcp.db.lifespan import build_lifespan
from mysql_readonly_dba_mcp.prompts.mysql import register_prompts
from mysql_readonly_dba_mcp.rate_limiter import RateLimiter
from mysql_readonly_dba_mcp.resources.mysql import register_resources
from mysql_readonly_dba_mcp.tools.mysql import register_tools

load_dotenv()

_PACKAGE_NAME = "mysql-readonly-dba-mcp"
_FALLBACK_VERSION = "1.4.0"
_WEBSITE_URL = "https://github.com/david-evaristo/mysql-readonly-dba-mcp"
_ICON_URL = (
    "https://raw.githubusercontent.com/david-evaristo/"
    "mysql-readonly-dba-mcp/main/docs/assets/logo-96.png"
)


def _get_version() -> str:
    try:
        return package_version(_PACKAGE_NAME)
    except PackageNotFoundError:
        return _FALLBACK_VERSION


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
        "Use list_databases to see available databases, list_tables or search_tables "
        "to explore the schema, describe_table to see columns and indexes, "
        "get_table_sample to preview rows, explain_query to inspect EXPLAIN FORMAT=JSON "
        "execution plans, and execute_query to run read-only SELECT queries."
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
        name=_PACKAGE_NAME,
        version=_get_version(),
        website_url=_WEBSITE_URL,
        icons=[
            Icon(
                src=_ICON_URL,
                mime_type="image/png",
                sizes=["96x96"],
            )
        ],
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
