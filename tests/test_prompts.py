"""Tests for mysql_readonly_dba_mcp.prompts.mysql."""
from fastmcp import FastMCP

from mysql_readonly_dba_mcp.prompts.mysql import register_prompts


def _build_prompt_registry():
    """Register prompts on a FastMCP instance and return {name: fn}."""
    server = FastMCP("test-prompts")
    register_prompts(server)
    return server._local_provider._components  # type: ignore[attr-defined]


class TestPrompts:
    def test_prompts_are_registered(self):
        server = FastMCP("test-prompts")
        register_prompts(server)
        # Verify registration succeeded without error and prompts exist
        prompts = [
            key for key in server._local_provider._components if key.startswith("prompt:")  # type: ignore[attr-defined]
        ]
        assert "prompt:explore_database@" in prompts
        assert "prompt:write_safe_query@" in prompts
