# Code Review Guidelines

## Always check

- Every query must go through `SecureQueryRepository` (`src/mysql_mcp_server/db/secure_repository.py`), never `QueryRepository` directly
- New MCP tools must use `run_tool()` from `src/mysql_mcp_server/handler.py` for unified error handling
- Required environment variables (`MYSQL_HOST`, `MYSQL_USER`) must never have hardcoded default values
- No code should bypass `validate_query` from `src/mysql_mcp_server/db/query_guard.py`
- Database and table identifiers must be validated against `^[A-Za-z0-9_$]+$`
- New configuration parameters must be added to the `DatabaseConfig` dataclass in `src/mysql_mcp_server/config.py`
- The FastMCP singleton must be imported from `src/mysql_mcp_server/initialization.py`, never re-instantiated

## Style

- Schema-reading tools belong in `src/mysql_mcp_server/tools/mysql.py`
- MCP resources belong in `src/mysql_mcp_server/resources/mysql.py`
- Unit tests must not use a real database connection — use `make_pool()` / `make_conn()` from `conftest.py`
- Integration tests must use `pytest.mark.integration` and auto-skip if the host is unreachable

## Skip

- `.example`, `.env*`, and `*.lock` files
- Auto-generated files
