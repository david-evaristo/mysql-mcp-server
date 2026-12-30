"""Tests for src/mysql_readonly_dba_mcp/initialization.py — FastMCP server metadata and instructions."""
import pytest

_ENV_VARS = (
    "MYSQL_CONNECTION_MODE",
    "MYSQL_HOST",
    "MYSQL_PORT",
    "MYSQL_USER",
    "MYSQL_PASSWORD",
    "MYSQL_DATABASE",
    "MYSQL_SSL_CA",
    "MCP_RATE_LIMIT",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Isolate initialization tests from host env vars and provide minimal valid config."""
    for key in _ENV_VARS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.setenv("MYSQL_USER", "testuser")


class TestCreateMcp:
    """``_create_mcp`` configures package metadata, icon, and guidance for both modes."""

    def test_server_metadata_and_icon(self):
        from mysql_readonly_dba_mcp._version import get_version
        from mysql_readonly_dba_mcp.initialization import _create_mcp

        server = _create_mcp()

        assert server.name == "mysql-readonly-dba-mcp"
        assert server.version == get_version()
        assert server.website_url == "https://github.com/david-evaristo/mysql-readonly-dba-mcp"
        assert server.icons is not None
        assert len(server.icons) == 1
        icon = server.icons[0]
        assert icon.src.endswith("/docs/assets/logo-96.png")
        assert icon.mime_type == "image/png"
        assert icon.sizes == ["96x96"]

    def test_teleport_mode_instructions_include_all_key_tools(self):
        from mysql_readonly_dba_mcp.initialization import _create_mcp

        server = _create_mcp()

        assert server.instructions is not None
        assert "Teleport" in server.instructions
        for tool_name in (
            "list_databases",
            "list_tables",
            "search_tables",
            "describe_table",
            "get_table_sample",
            "explain_query",
            "execute_query",
        ):
            assert tool_name in server.instructions

    def test_direct_mode_instructions_include_all_key_tools(self, monkeypatch):
        monkeypatch.setenv("MYSQL_CONNECTION_MODE", "direct")
        monkeypatch.setenv("MYSQL_HOST", "db.example.com")
        monkeypatch.setenv("MYSQL_PASSWORD", "secret")
        from mysql_readonly_dba_mcp.initialization import _create_mcp

        server = _create_mcp()

        assert server.instructions is not None
        assert "direct connection to db.example.com:3306" in server.instructions
        for tool_name in (
            "list_databases",
            "list_tables",
            "search_tables",
            "describe_table",
            "get_table_sample",
            "explain_query",
            "execute_query",
        ):
            assert tool_name in server.instructions
