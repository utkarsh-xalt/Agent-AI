"""Agent orchestration package.

Exposes specialized agent instances, system loaders, and routing linkers.
"""

from agent.core import (
    orchestrator,
    filesystem_agent,
    weather_agent,
    get_all_agents,
)
from agent.handoffs import setup_agent_handoffs

__all__ = [
    "orchestrator",
    "filesystem_agent",
    "weather_agent",
    "get_all_agents",
    "setup_agent_handoffs",
]
