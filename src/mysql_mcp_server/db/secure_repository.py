"""
Security decorator over QueryRepository (OCP / DIP).

SecureQueryRepository intercepts all operations and applies validations
before delegating to the real repository. QueryRepository does not need
to know validations exist — it can be tested in full isolation.
"""
from typing import Any

from .query_guard import (
    QueryValidator,
    build_default_validators,
    validate_identifier,
    validate_query,
)
from .repository import QueryRepository


class SecureQueryRepository:
    """
    Wrapper that adds security to QueryRepository.

    Implements the same public interface — can replace QueryRepository
    anywhere without the caller noticing (LSP).
    """

    def __init__(
        self,
        inner: QueryRepository,
        validators: list[QueryValidator] | None = None,
    ) -> None:
        """Store the wrapped repository and optional custom validators."""
        self._inner = inner
        self._validators = validators or build_default_validators()

    async def execute_query(
        self,
        sql: str,
        database: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Validate the SQL statement and optional database identifier before delegating."""
        validate_query(sql, self._validators)
        if database is not None:
            validate_identifier(database)
        return await self._inner.execute_query(sql, database, limit)

    async def get_table_sample(
        self, database: str, table: str, rows: int = 5
    ) -> dict[str, Any]:
        """Validate database and table identifiers before sampling rows."""
        validate_identifier(database)
        validate_identifier(table)
        return await self._inner.get_table_sample(database, table, rows)

    async def explain_query(
        self,
        sql: str,
        database: str | None = None,
    ) -> dict[str, Any]:
        """Validate the SELECT statement and optional database identifier before explaining."""
        validate_query(sql, self._validators)
        if database is not None:
            validate_identifier(database)
        return await self._inner.explain_query(sql, database)
