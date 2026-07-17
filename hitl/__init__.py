"""Human-In-The-Loop (HITL) approval package.

Exposes tool deciders, console interruption handlers, and run wrappers.
"""

from hitl.approval import (
    should_require_approval,
    cli_approve_interruptions,
    run_agent_with_hitl,
)

__all__ = [
    "should_require_approval",
    "cli_approve_interruptions",
    "run_agent_with_hitl",
]
