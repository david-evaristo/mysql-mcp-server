"""Console entry point — installed as `mysql-readonly-dba-mcp` (see [project.scripts] in pyproject.toml)."""
import argparse
import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from mysql_readonly_dba_mcp._version import PACKAGE_NAME, get_version
from mysql_readonly_dba_mcp.config import DatabaseConfig
from mysql_readonly_dba_mcp.logging_config import configure_logging


def _parse_port(value: str) -> int:
    """Parse and validate a TCP port number in the range 1..65535."""
    try:
        port = int(value)
    except ValueError as err:
        raise argparse.ArgumentTypeError(f"Invalid port {value!r}. Expected an integer between 1 and 65535.") from err
    if not (1 <= port <= 65535):
        raise argparse.ArgumentTypeError(f"Invalid port {port}. Expected a value between 1 and 65535.")
    return port


def _load_env_file(env_file: str | None) -> None:
    """Load an explicit .env file (overriding current env) or fall back to default dotenv discovery."""
    if env_file is not None:
        if not Path(env_file).is_file():
            raise FileNotFoundError(f"Environment file not found: {env_file}")
        load_dotenv(dotenv_path=env_file, override=True)
    else:
        found = find_dotenv(usecwd=True)
        if found:
            load_dotenv(dotenv_path=found)


def _sanitize_error(exc: Exception, password: str | None) -> str:
    """Format an exception message while redacting any configured password."""
    msg = str(exc) or type(exc).__name__
    if password:
        msg = msg.replace(password, "[REDACTED]")
    return msg


async def _probe_connection(config: DatabaseConfig) -> float:
    """Acquire a read-only pool (runs SET SESSION TRANSACTION READ ONLY + SELECT 1) and close it cleanly."""
    from mysql_readonly_dba_mcp.db.lifespan import ConnectionPool

    pool = ConnectionPool(config=config)
    start = time.perf_counter()
    try:
        await pool.acquire()
        return round((time.perf_counter() - start) * 1000.0, 2)
    finally:
        await pool.close()


def _print_check_text(payload: dict[str, object]) -> None:
    """Render a concise human-readable connectivity check summary."""
    ok = bool(payload.get("ok"))
    status_label = "OK" if ok else "FAIL"
    print(f"status:   {status_label}")
    print(f"version:  {payload.get('version')}")
    if "mode" in payload:
        print(f"mode:     {payload.get('mode')}")
        print(f"target:   {payload.get('host')}:{payload.get('port')}")
        print(f"user:     {payload.get('user')}")
        if payload.get("database") is not None:
            print(f"database: {payload.get('database')}")
        if payload.get("mode") == "direct":
            print(f"ssl_ca:   {'yes' if payload.get('ssl_ca_configured') else 'no'}")
    if ok:
        print(f"latency:  {payload.get('latency_ms')} ms")
    elif "error" in payload:
        print(f"error:    {payload.get('error')}")


def _run_check(*, as_json: bool) -> int:
    """Validate configuration and probe the configured MySQL endpoint in read-only mode."""
    version = get_version()
    try:
        config = DatabaseConfig.from_env()
    except ValueError as exc:
        payload: dict[str, object] = {
            "ok": False,
            "version": version,
            "error": _sanitize_error(exc, os.getenv("MYSQL_PASSWORD")),
        }
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            _print_check_text(payload)
        return 1

    base_payload: dict[str, object] = {
        "version": version,
        "mode": config.mode,
        "host": config.host,
        "port": config.port,
        "user": config.user,
        "database": config.database,
        "ssl_ca_configured": config.ssl_ca is not None,
    }
    try:
        latency_ms = asyncio.run(_probe_connection(config))
    except Exception as exc:
        payload = {
            "ok": False,
            **base_payload,
            "error": _sanitize_error(exc, config.password),
        }
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            _print_check_text(payload)
        return 1

    payload = {
        "ok": True,
        **base_payload,
        "latency_ms": latency_ms,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        _print_check_text(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser without touching environment variables."""
    parser = argparse.ArgumentParser(
        prog=PACKAGE_NAME,
        description="Read-only MySQL DBA MCP server (stdio & streamable-http).",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "http", "streamable-http"),
        default="stdio",
        help="MCP transport protocol (default: stdio). 'http' aliases 'streamable-http'.",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Bind host for HTTP transport (default: MCP_HOST or 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=_parse_port,
        default=None,
        help="Bind port for HTTP transport (default: PORT or 8000).",
    )
    parser.add_argument(
        "--env-file",
        default=None,
        metavar="PATH",
        help="Path to a .env file to load (overrides current environment variables).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate configuration and run a read-only SELECT 1 connectivity probe, then exit.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Format --check output as JSON.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PACKAGE_NAME} {get_version()}",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    """Run CLI checks or start the MCP server with lazy initialization."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.as_json and not args.check:
        parser.error("--json can only be used with --check")

    try:
        _load_env_file(args.env_file)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)

    if args.check:
        configure_logging(logging.WARNING)
        sys.exit(_run_check(as_json=args.as_json))

    configure_logging()
    transport = "streamable-http" if args.transport in ("http", "streamable-http") else "stdio"

    host = "127.0.0.1"
    port = 8000
    if transport == "streamable-http":
        host = args.host or os.getenv("MCP_HOST", "127.0.0.1")
        if args.port is not None:
            port = args.port
        else:
            try:
                port = _parse_port(os.getenv("PORT", "8000"))
            except argparse.ArgumentTypeError as exc:
                parser.error(str(exc))

    # Lazy import keeps --help, --version, and --check independent of import-time env validation.
    from mysql_readonly_dba_mcp.initialization import mcp

    if transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="streamable-http", host=host, port=port)


if __name__ == "__main__":
    main()
