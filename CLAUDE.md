# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Setup
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"
cp .env.example .env  # fill in real credentials

# Run (stdio — Claude Desktop / Cursor)
mysql-readonly-dba-mcp  # or: python -m mysql_readonly_dba_mcp.cli

# Run (HTTP / streamable-http)
mysql-readonly-dba-mcp --transport http --port 8000
# Legacy form still supported: MCP_TRANSPORT=http python -m mysql_readonly_dba_mcp.server

# CLI utilities (no import-time env crash on --help / --version)
mysql-readonly-dba-mcp --help
mysql-readonly-dba-mcp --version
mysql-readonly-dba-mcp --check --json --env-file .env

# Inspect available tools interactively
fastmcp dev src/mysql_readonly_dba_mcp/server.py

# Security & quality checks
ruff check .
mypy src
bandit -r src

# Tests (unit only by default via addopts = "-m 'not integration'" — no DB required)
pytest

# Tests (integration only — requires real MySQL / Teleport)
pytest -m integration

# Single test file
pytest tests/test_query_guard.py

# With coverage
pytest --cov=mysql_readonly_dba_mcp --ignore=tests/integration
```

## Architecture

### Entry points

| File | Purpose |
|---|---|
| `src/mysql_readonly_dba_mcp/_version.py` | Package name and version helpers decoupled from import-time config validation |
| `src/mysql_readonly_dba_mcp/cli.py` | Unified CLI (`--transport`, `--host`, `--port`, `--env-file`, `--check`, `--json`, `--version`) with lazy `initialization` import |
| `src/mysql_readonly_dba_mcp/server.py` | Legacy module runner selecting transport via `MCP_TRANSPORT` env (`stdio` or `http`) |

Both import `mcp` from `src/mysql_readonly_dba_mcp/initialization.py`, which is the FastMCP singleton.

### Layer overview

```
FastMCP tools/resources (src/mysql_readonly_dba_mcp/tools/mysql.py, src/mysql_readonly_dba_mcp/resources/mysql.py)
    └─ run_tool (src/mysql_readonly_dba_mcp/handler.py)  ← unified error handling
        └─ SecureQueryRepository (src/mysql_readonly_dba_mcp/db/secure_repository.py)  ← SQL validation decorator
            └─ QueryRepository / SchemaRepository (src/mysql_readonly_dba_mcp/db/repository.py)  ← aiomysql queries
                └─ ConnectionPool (src/mysql_readonly_dba_mcp/db/lifespan.py)  ← lazy pool, double-checked locking
```

- **`src/mysql_readonly_dba_mcp/initialization.py`** — creates the FastMCP singleton at import time, wires `DatabaseConfig`, lifespan, tools, and resources.
- **`src/mysql_readonly_dba_mcp/db/lifespan.py`** — `ConnectionPool` (lazy `aiomysql` pool), `AppContext` (repository factory), `IAppContext` Protocol (for mocking in tests).
- **`src/mysql_readonly_dba_mcp/db/repository.py`** — `SchemaRepository` (metadata: databases/tables/columns/indexes), `QueryRepository` (query execution + `get_table_sample`), `TableCache` (TTL-based per-DB table name cache, 5 min, max 50 DBs).
- **`src/mysql_readonly_dba_mcp/db/secure_repository.py`** — `SecureQueryRepository` wraps `QueryRepository`. Runs `validate_query` before delegating and validates database/table identifiers against `^[A-Za-z0-9_$]+$`.
- **`src/mysql_readonly_dba_mcp/db/query_guard.py`** — Two validators: `WriteKeywordValidator` (blocks write SQL keywords even inside comments) and `SqlParseValidator` (requires `SELECT` prefix). `add_limit()` injects or caps `LIMIT` at the root query level, preserving subquery limits.
- **`src/mysql_readonly_dba_mcp/config.py`** — `DatabaseConfig` frozen dataclass, read once from env vars. Required: `MYSQL_HOST`, `MYSQL_USER`.
- **`src/mysql_readonly_dba_mcp/handler.py`** — `run_tool()`: `ValueError` → re-raise as-is; `DatabaseError` → raise `RuntimeError` with generic message.

### MCP tools vs resources

Tools (`src/mysql_readonly_dba_mcp/tools/mysql.py`): `list_databases`, `list_tables`, `describe_table`, `execute_query`, `explain_query`, `search_tables`, `get_table_sample`.

Resources (`src/mysql_readonly_dba_mcp/resources/mysql.py`): `schema://databases`, `schema://{database}/tables` — same data as tools but as plain-text MCP resources.

### Testing

- Unit tests (`tests/`) use `make_pool()` / `make_conn()` from `conftest.py` to mock the aiomysql driver without a real connection.
- Integration tests (`tests/integration/`) hit the real cluster. They auto-skip with `pytest.skip()` if the host is unreachable. Run selectively with `-m integration`.

### Key env vars

| Variable | Default | Purpose |
|---|---|---|
| `MYSQL_CONNECTION_MODE` | `teleport` | `teleport` (local tunnel) or `direct` (direct MySQL) |
| `MYSQL_HOST` | — | Database host or local proxy — `127.0.0.1` in teleport mode (required) |
| `MYSQL_PORT` | `54855` (teleport) / `3306` (direct) | MySQL port |
| `MYSQL_USER` | — | Required |
| `MYSQL_PASSWORD` | — | Required when `MYSQL_CONNECTION_MODE=direct` |
| `MYSQL_DATABASE` | — | Optional default database |
| `MYSQL_SSL_CA` | — | Optional CA file path for TLS in direct mode |
| `MCP_MAX_ROWS` | `500` | Hard cap on rows returned |
| `MCP_TRANSPORT` | `http` | `stdio` or `http` |
| `MCP_QUERY_TIMEOUT` | `30` | Seconds before query is cancelled |
| `MCP_CONNECT_TIMEOUT` | `10` | Seconds before connection attempt is aborted |
| `MCP_RATE_LIMIT` | `60` | Max tool calls per minute; `0` = disabled |
| `MCP_POOL_MIN` / `MCP_POOL_MAX` | `2` / `10` | aiomysql pool size |
| `PORT` | `8000` | HTTP listen port |
