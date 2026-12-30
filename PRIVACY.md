# Privacy Policy — `mysql-readonly-dba-mcp`

**Effective Date:** 2026-12-30

## Local / Self-Hosted Execution

`mysql-readonly-dba-mcp` is an open-source Model Context Protocol (MCP) server that runs directly in your environment (via `stdio` or a locally bound `streamable-http` server) against MySQL databases you explicitly configure. It collects **zero telemetry, analytics, crash reports, or usage data**, and never transmits your schemas, queries, results, or credentials to the maintainer or any third party.

## Read-Only & Credential Safeguards

- **Strictly read-only sessions:** Every pooled connection executes `SET SESSION TRANSACTION READ ONLY`, and `QueryGuard` validates statements before execution (blocking 27 write/DDL keywords, sanitizing database/table identifiers, and capping returned rows via `MCP_MAX_ROWS`).
- **Environment-only configuration:** Connection parameters and credentials are loaded strictly from environment variables or an explicit `--env-file` path. In **Teleport mode** (default), authentication is delegated to your local Teleport mTLS tunnel with no database password stored in client configuration.
- **Secret masking:** `MYSQL_PASSWORD` is stripped from `DatabaseConfig.__repr__`, logs, exception paths, and CLI `--check` output (including `--json` error messages).

## Network Activity

`mysql-readonly-dba-mcp` performs **no outbound telemetry**. Network traffic occurs only between the server and:

1. The MySQL host/port defined by `MYSQL_HOST` / `MYSQL_PORT` (or your local Teleport Database Access loopback proxy tunnel).
2. The HTTP client connecting to your self-hosted endpoint when running with `--transport http` / `streamable-http`.

Any metadata, execution plans, or sampled rows returned by MCP tools are delivered solely to the MCP client you chose (e.g., Claude Desktop, Claude Code, Cursor, or another LLM host) and are governed by that client's privacy policy.

## Contact

For privacy or security questions, please open an issue at:
https://github.com/david-evaristo/mysql-readonly-dba-mcp/issues
