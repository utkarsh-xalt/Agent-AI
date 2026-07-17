"""MCP (Model Context Protocol) Server Manager for OpenAI Agents SDK.

This module initializes local Stdio-based and hosted SSE-based MCP servers
using settings, and manages their connection lifetimes via MCPServerManager.
"""

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict, List, Optional
from agents.mcp import (
    MCPServer,
    MCPServerManager,
    MCPServerSse,
    MCPServerSseParams,
    MCPServerStdio,
    MCPServerStdioParams,
)
from utils.logging import get_logger
from config import settings

logger = get_logger("mcp.manager")


def get_filesystem_server() -> Optional[MCPServerStdio]:
    """Configures a local Stdio-based Filesystem MCP server.

    Allows the agent safe directory operations restricted to configured root paths.

    Returns:
        Optional[MCPServerStdio]: Configured local filesystem server, or None
                                  if allowed roots are not specified.
    """
    allowed_roots = settings.get_allowed_roots()
    if not allowed_roots:
        logger.debug("No allowed roots configured. Filesystem MCP server skipped.")
        return None

    # Convert paths to absolute string paths
    roots_str = [str(path.resolve()) for path in allowed_roots]
    logger.info(f"Configuring Filesystem MCP Server with roots: {roots_str}")

    # Filesystem MCP server is distributed via @modelcontextprotocol/server-filesystem
    # We execute it locally using npx
    params: MCPServerStdioParams = {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem"] + roots_str,
        "env": dict(os.environ),
    }

    return MCPServerStdio(
        params=params,
        name="filesystem-mcp",
        cache_tools_list=True,
        client_session_timeout_seconds=30,
    )


def get_weather_server() -> MCPServerStdio:
    """Configures a local Stdio-based Weather MCP server.

    Returns:
        MCPServerStdio: Configured local weather server instance.
    """
    logger.info("Configuring Weather MCP Server")

    # Standard weather MCP server distributed via @h1deya/mcp-server-weather
    # It communicates over stdio using npx
    params: MCPServerStdioParams = {
        "command": "npx",
        "args": ["-y", "@h1deya/mcp-server-weather"],
        "env": dict(os.environ),
    }

    return MCPServerStdio(
        params=params,
        name="weather-mcp",
        cache_tools_list=True,
        client_session_timeout_seconds=30,
    )


def get_hosted_server(url: str, name: str) -> MCPServerSse:
    """Configures a remote SSE-based hosted MCP server.

    Args:
        url: Remote server URL exposing Model Context Protocol endpoints.
        name: Logical name to identify the hosted server.

    Returns:
        MCPServerSse: Configured remote hosted server instance.
    """
    logger.info(f"Configuring Hosted MCP Server '{name}' at URL: {url}")

    params: MCPServerSseParams = {
        "url": url,
        "headers": {},
    }

    return MCPServerSse(
        params=params,
        name=name,
        cache_tools_list=True,
    )


def build_active_servers() -> List[MCPServer]:
    """Constructs a list of all configured and active MCP server instances.

    Reads from global config settings to determine which servers to prepare.

    Returns:
        List[MCPServer]: List of un-connected MCPServer instances.
    """
    active_servers: List[MCPServer] = []

    # 1. Add Filesystem Server if allowed roots are configured
    fs_server = get_filesystem_server()
    if fs_server:
        active_servers.append(fs_server)

    # 2. Add Weather Server by default
    weather_server = get_weather_server()
    active_servers.append(weather_server)

    return active_servers


@asynccontextmanager
async def mcp_connection_manager(
    servers: List[MCPServer],
    *,
    connect_timeout_seconds: Optional[float] = 15.0,
) -> AsyncIterator[MCPServerManager]:
    """Context manager to securely handle startup and cleanup of multiple MCP servers.

    Args:
        servers: A list of MCPServer configurations.
        connect_timeout_seconds: Maximum time to wait for connection handshakes.

    Yields:
        MCPServerManager: The initialized manager that keeps connections alive.
    """
    if not servers:
        logger.debug("No MCP servers provided. Manager yielding immediately.")
        # Return a dummy context if no servers configured
        dummy_manager = MCPServerManager(
            servers=[],
            connect_timeout_seconds=connect_timeout_seconds,
        )
        yield dummy_manager
        return

    logger.info(f"Starting MCP connection manager for {len(servers)} server(s)...")

    # The SDK provides MCPServerManager which is an async context manager
    async with MCPServerManager(
        servers=servers,
        connect_timeout_seconds=connect_timeout_seconds,
        drop_failed_servers=True,
        strict=False,
    ) as manager:
        logger.info("All MCP servers connected successfully.")
        yield manager
        logger.info("Cleaning up MCP server connections...")

    logger.info("MCP server manager shutdown completed.")
