"""Agent handoff configurations and directed routing linkers.

This module sets up handoffs between the Orchestrator, FilesystemAgent,
and WeatherAgent, resolving circular dependencies during module loading.
"""

from agents import handoff
from agent.core import orchestrator, filesystem_agent, weather_agent
from utils.logging import get_logger

logger = get_logger("agent.handoffs")


def setup_agent_handoffs() -> None:
    """Configures the directed handoff routes between the multi-agent system.

    Links Orchestrator to specialized agents, and specialized agents back
    to the Orchestrator.
    """
    logger.info("Initializing multi-agent handoff links...")

    # 1. Orchestrator handoff routing destinations
    orchestrator.handoffs = [
        handoff(
            filesystem_agent,
            tool_name_override="transfer_to_filesystem_agent",
            tool_description_override="Transfer the conversation to the FilesystemAgent to perform file read/write/list/delete operations.",
        ),
        handoff(
            weather_agent,
            tool_name_override="transfer_to_weather_agent",
            tool_description_override="Transfer the conversation to the WeatherAgent to check weather conditions, forecasts, and climate information.",
        ),
    ]

    # 2. Specialized agents handoff routing destinations back to Orchestrator
    filesystem_agent.handoffs = [
        handoff(
            orchestrator,
            tool_name_override="transfer_to_orchestrator",
            tool_description_override="Transfer the conversation back to the Orchestrator for general queries or topics unrelated to filesystem work.",
        )
    ]

    weather_agent.handoffs = [
        handoff(
            orchestrator,
            tool_name_override="transfer_to_orchestrator",
            tool_description_override="Transfer the conversation back to the Orchestrator for general queries or topics unrelated to weather forecasts.",
        )
    ]

    logger.info("Multi-agent handoff routing setup complete.")
