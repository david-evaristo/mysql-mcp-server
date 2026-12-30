"""Unit tests for src/mysql_readonly_dba_mcp/cli.py — flags, lazy init, and --check."""
import json
import sys
import types
from unittest.mock import AsyncMock, MagicMock

import pytest

from mysql_readonly_dba_mcp import cli
from mysql_readonly_dba_mcp._version import get_version

_ENV_VARS = (
    "MYSQL_CONNECTION_MODE",
    "MYSQL_HOST",
    "MYSQL_PORT",
    "MYSQL_USER",
    "MYSQL_PASSWORD",
    "MYSQL_DATABASE",
    "MYSQL_SSL_CA",
    "MCP_MAX_ROWS",
    "MCP_POOL_MIN",
    "MCP_POOL_MAX",
    "MCP_CONNECT_TIMEOUT",
    "MCP_QUERY_TIMEOUT",
    "MCP_RATE_LIMIT",
    "MCP_TRANSPORT",
    "MCP_HOST",
    "PORT",
)


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    """Ensure tests never leak host env vars or pick up the repository .env file."""
    for key in _ENV_VARS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)


def _install_fake_init(monkeypatch) -> MagicMock:
    """Install a fake initialization module with a mock FastMCP singleton."""
    fake_mcp = MagicMock()
    fake_mod = types.ModuleType("mysql_readonly_dba_mcp.initialization")
    fake_mod.mcp = fake_mcp  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "mysql_readonly_dba_mcp.initialization", fake_mod)
    return fake_mcp


class TestCliMetadataFlags:
    """--help and --version must work without any MYSQL_* env vars."""

    def test_help_succeeds_without_env(self, capsys):
        with pytest.raises(SystemExit) as exc:
            cli.main(["--help"])
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "--transport" in out
        assert "--check" in out
        assert "--env-file" in out

    def test_version_succeeds_without_env(self, capsys):
        with pytest.raises(SystemExit) as exc:
            cli.main(["--version"])
        assert exc.value.code == 0
        out = capsys.readouterr().out.strip()
        assert out == f"mysql-readonly-dba-mcp {get_version()}"

    def test_json_without_check_fails(self):
        with pytest.raises(SystemExit) as exc:
            cli.main(["--json"])
        assert exc.value.code == 2

    def test_invalid_port_flag_fails(self):
        with pytest.raises(SystemExit) as exc:
            cli.main(["--transport", "http", "--port", "70000"])
        assert exc.value.code == 2


class TestCliEnvFile:
    """--env-file validates existence and loads variables before running checks or server."""

    def test_missing_env_file_exits_2(self, tmp_path, capsys):
        missing = tmp_path / "does-not-exist.env"
        with pytest.raises(SystemExit) as exc:
            cli.main(["--env-file", str(missing)])
        assert exc.value.code == 2
        assert "Environment file not found" in capsys.readouterr().err

    def test_valid_env_file_loads_vars(self, tmp_path, monkeypatch):
        env_file = tmp_path / "custom.env"
        env_file.write_text("MYSQL_HOST=127.0.0.1\nMYSQL_USER=envuser\nPORT=9123\n", encoding="utf-8")
        fake_mcp = _install_fake_init(monkeypatch)

        cli.main(["--env-file", str(env_file), "--transport", "http"])

        fake_mcp.run.assert_called_once_with(transport="streamable-http", host="127.0.0.1", port=9123)


class TestCliTransports:
    """CLI routes default stdio and HTTP/streamable-http flags cleanly."""

    def test_default_runs_stdio(self, monkeypatch):
        fake_mcp = _install_fake_init(monkeypatch)

        cli.main([])

        fake_mcp.run.assert_called_once_with(transport="stdio")

    def test_http_alias_with_host_and_port(self, monkeypatch):
        fake_mcp = _install_fake_init(monkeypatch)

        cli.main(["--transport", "http", "--host", "0.0.0.0", "--port", "8080"])

        fake_mcp.run.assert_called_once_with(transport="streamable-http", host="0.0.0.0", port=8080)

    def test_streamable_http_uses_env_defaults(self, monkeypatch):
        monkeypatch.setenv("MCP_HOST", "127.0.0.2")
        monkeypatch.setenv("PORT", "8765")
        fake_mcp = _install_fake_init(monkeypatch)

        cli.main(["--transport", "streamable-http"])

        fake_mcp.run.assert_called_once_with(transport="streamable-http", host="127.0.0.2", port=8765)

    def test_streamable_http_fallback_defaults(self, monkeypatch):
        fake_mcp = _install_fake_init(monkeypatch)

        cli.main(["--transport", "streamable-http"])

        fake_mcp.run.assert_called_once_with(transport="streamable-http", host="127.0.0.1", port=8000)

    def test_invalid_port_env_in_http_mode_fails(self, monkeypatch):
        monkeypatch.setenv("PORT", "abc")
        _install_fake_init(monkeypatch)

        with pytest.raises(SystemExit) as exc:
            cli.main(["--transport", "http"])
        assert exc.value.code == 2


class TestCliCheck:
    """--check validates config and runs a read-only probe without leaking secrets."""

    def test_check_missing_host_exits_1(self, capsys):
        with pytest.raises(SystemExit) as exc:
            cli.main(["--check"])
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "status:   FAIL" in out
        assert "MYSQL_HOST" in out

    def test_check_text_success(self, monkeypatch, capsys):
        monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
        monkeypatch.setenv("MYSQL_USER", "db-readonly")

        fake_pool = MagicMock()
        fake_pool.acquire = AsyncMock(return_value=MagicMock())
        fake_pool.close = AsyncMock()
        monkeypatch.setattr("mysql_readonly_dba_mcp.db.lifespan.ConnectionPool", MagicMock(return_value=fake_pool))

        with pytest.raises(SystemExit) as exc:
            cli.main(["--check"])
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "status:   OK" in out
        assert "mode:     teleport" in out
        assert "latency:" in out
        fake_pool.acquire.assert_awaited_once()
        fake_pool.close.assert_awaited_once()

    def test_check_json_direct_success_hides_password(self, monkeypatch, capsys):
        monkeypatch.setenv("MYSQL_CONNECTION_MODE", "direct")
        monkeypatch.setenv("MYSQL_HOST", "db.example.com")
        monkeypatch.setenv("MYSQL_USER", "readonly_user")
        monkeypatch.setenv("MYSQL_PASSWORD", "super_secret_pw_99")
        monkeypatch.setenv("MYSQL_DATABASE", "analytics")

        fake_pool = MagicMock()
        fake_pool.acquire = AsyncMock(return_value=MagicMock())
        fake_pool.close = AsyncMock()
        monkeypatch.setattr("mysql_readonly_dba_mcp.db.lifespan.ConnectionPool", MagicMock(return_value=fake_pool))

        with pytest.raises(SystemExit) as exc:
            cli.main(["--check", "--json"])
        assert exc.value.code == 0
        captured = capsys.readouterr()
        assert "super_secret_pw_99" not in captured.out
        assert "super_secret_pw_99" not in captured.err
        data = json.loads(captured.out)
        assert data["ok"] is True
        assert data["mode"] == "direct"
        assert data["host"] == "db.example.com"
        assert data["port"] == 3306
        assert data["database"] == "analytics"
        assert data["ssl_ca_configured"] is False
        assert data["latency_ms"] >= 0
        fake_pool.close.assert_awaited_once()

    def test_check_json_connection_error_redacts_password_and_closes_pool(self, monkeypatch, capsys):
        monkeypatch.setenv("MYSQL_CONNECTION_MODE", "direct")
        monkeypatch.setenv("MYSQL_HOST", "db.example.com")
        monkeypatch.setenv("MYSQL_USER", "readonly_user")
        monkeypatch.setenv("MYSQL_PASSWORD", "secret_pw_123")

        fake_pool = MagicMock()
        fake_pool.acquire = AsyncMock(side_effect=RuntimeError("Access denied for secret_pw_123"))
        fake_pool.close = AsyncMock()
        monkeypatch.setattr("mysql_readonly_dba_mcp.db.lifespan.ConnectionPool", MagicMock(return_value=fake_pool))

        with pytest.raises(SystemExit) as exc:
            cli.main(["--check", "--json"])
        assert exc.value.code == 1
        captured = capsys.readouterr()
        assert "secret_pw_123" not in captured.out
        assert "secret_pw_123" not in captured.err
        data = json.loads(captured.out)
        assert data["ok"] is False
        assert "[REDACTED]" in data["error"]
        fake_pool.close.assert_awaited_once()
