"""Repository accessors backed by the FastMCP lifespan context."""
from fastmcp import Context

from .lifespan import IAppContext
from .repository import SchemaRepository
from .secure_repository import SecureQueryRepository


def _get_app_context(ctx: Context) -> IAppContext:
    """Extract and validate the MCP server lifespan context."""
    req_ctx = ctx.request_context
    if req_ctx is None:
        raise RuntimeError("No request context available.")
    lifespan_ctx = req_ctx.lifespan_context
    if not isinstance(lifespan_ctx, IAppContext):
        raise TypeError(
            f"Lifespan context does not implement IAppContext: "
            f"{type(lifespan_ctx).__name__}. Check the lifespan configuration."
        )
    return lifespan_ctx


async def get_schema_repo(ctx: Context) -> SchemaRepository:
    """Return the SchemaRepository from the current MCP request context."""
    return await _get_app_context(ctx).get_schema_repo()


async def get_query_repo(ctx: Context) -> SecureQueryRepository:
    """Return the SecureQueryRepository from the current MCP request context."""
    return await _get_app_context(ctx).get_query_repo()
