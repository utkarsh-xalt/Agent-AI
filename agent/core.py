"""Core agent definitions and configurations for the OpenAI Agents SDK Framework.

This module initializes the multi-agent system including the Orchestrator,
FilesystemAgent, and WeatherAgent, linking their tools and MCP configurations.
"""

from typing import List
from agents import Agent
from config import settings
from mcp_integration import get_filesystem_server, get_weather_server
from tools import list_directory, read_file, write_file, delete_file
from utils.logging import get_logger

logger = get_logger("agent.core")


# 1. Initialize Specialized Agents
# Filesystem Agent handles workspace files operations safely
fs_mcp = get_filesystem_server()
filesystem_agent = Agent(
    name="FilesystemAgent",
    instructions=(
        "You are a specialized Filesystem Agent. You help users manage files in their workspace. "
        "You have access to safe Python filesystem tools as well as a Filesystem MCP server. "
        "Perform operations safely. When you complete a file manipulation task, or if the user "
        "asks for something unrelated to files, call the handoff tool to return to the Orchestrator."
    ),
    tools=[list_directory, read_file, write_file, delete_file],
    mcp_servers=[fs_mcp] if fs_mcp else [],
    model=settings.default_model,
)

# Weather Agent handles meteorological queries using local MCP tools
weather_mcp = get_weather_server()
weather_agent = Agent(
    name="WeatherAgent",
    instructions=(
        "You are a specialized Weather Agent. You fetch weather conditions, forecasts, and "
        "climate alerts using your connected Weather MCP server tools. "
        "When you have provided the requested meteorological information, or if the user asks "
        "for something unrelated to the weather, call the handoff tool to return to the Orchestrator."
    ),
    mcp_servers=[weather_mcp] if weather_mcp else [],
    model=settings.default_model,
)

# 2. Initialize Central Orchestrator Agent
# Orchestrator delegates specialized requests and chats with the user directly
orchestrator = Agent(
    name="Orchestrator",
    instructions=(
        "You are the Orchestrator and central router for our multi-agent assistant. "
        "Analyze the user's request: \n"
        "- If they want to read, write, list, delete, or modify files, hand off execution "
        "to the FilesystemAgent.\n"
        "- If they want to check the weather, query temperatures, or check rain forecasts, "
        "hand off execution to the WeatherAgent.\n"
        "- For general chat, programming questions, math, or questions you can solve yourself, "
        "respond directly to the user.\n\n"
        "Be polite, concise, and helpful."
    ),
    model=settings.default_model,
)


def get_all_agents() -> List[Agent]:
    """Retrieves list of all instantiated agents.

    Returns:
        List[Agent]: The list of agents in the framework system.
    """
    return [orchestrator, filesystem_agent, weather_agent]
