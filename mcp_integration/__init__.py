"""MCP (Model Context Protocol) Integration package.

Exposes local stdio, hosted SSE server setups, and connection managers.
"""

from mcp_integration.manager import (
    get_filesystem_server,
    get_weather_server,
    get_hosted_server,
    build_active_servers,
    mcp_connection_manager,
)

__all__ = [
    "get_filesystem_server",
    "get_weather_server",
    "get_hosted_server",
    "build_active_servers",
    "mcp_connection_manager",
]
