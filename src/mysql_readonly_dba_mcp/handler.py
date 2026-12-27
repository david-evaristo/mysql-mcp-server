"""
Shared tool/resource error-handling helper.

run_tool centralizes the try/except policy so every tool and resource
delegates to a single place instead of repeating the same 3-branch block.
"""
import contextlib
import inspect
import logging
from collections.abc import Awaitable

from fastmcp.exceptions import ToolError

from mysql_readonly_dba_mcp.db.exceptions import DatabaseError, QueryTimeoutError
from mysql_readonly_dba_mcp.rate_limiter import RateLimiter

_rate_limiter: RateLimiter | None = None


def configure_rate_limiter(limiter: RateLimiter | None) -> None:
    """Configure the global rate limiter instance (or disable it with None)."""
    global _rate_limiter
    _rate_limiter = limiter


def reset_rate_limiter() -> None:
    """Reset the global rate limiter to disabled state."""
    global _rate_limiter
    _rate_limiter = None


async def run_tool[T](
    name: str,
    coro: Awaitable[T],
    logger: logging.Logger,
    *,
    error_cls: type[Exception] = ToolError,
) -> T:
    """Execute a repository coroutine with standard error handling.

    - ValueError        → logged as warning, raised as ``error_cls``.
    - QueryTimeoutError → logged as warning, raised as ``error_cls``.
    - DatabaseError     → logged as error, raised as ``error_cls`` with a generic message.
    """
    if _rate_limiter is not None:
        try:
            await _rate_limiter.check()
        except RuntimeError as exc:
            if inspect.isawaitable(coro):
                with contextlib.suppress(AttributeError):
                    coro.close()  # type: ignore[attr-defined,union-attr]
            raise error_cls(str(exc)) from exc
    try:
        return await coro
    except ValueError as exc:
        logger.warning("%s blocked: %s", name, exc)
        raise error_cls(str(exc)) from exc
    except QueryTimeoutError as exc:
        logger.warning("%s timed out: %s", name, exc)
        raise error_cls(str(exc)) from exc
    except DatabaseError as exc:
        logger.error("%s failed (DB): %s", name, exc)
        raise error_cls("Error accessing the database. Please try again.") from exc
