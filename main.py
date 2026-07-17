"""Bootstrap and CLI / REPL interface for the OpenAI Agents SDK Framework.

This module initializes the configurations, registers handoffs, connects MCP
servers, and starts either interactive chat or single-command executions.
"""

import argparse
import asyncio
import os
import sys
import uuid
from typing import Any, Optional, Union
from agents import Runner, RunResult
from agent import orchestrator, setup_agent_handoffs
from config import settings
from hitl import cli_approve_interruptions
from mcp_integration import build_active_servers, mcp_connection_manager
from state import session_manager
from streaming import print_stream_cli
from utils import setup_logging, get_logger

logger = get_logger("main")


async def run_interaction_streamed(
    agent: Any,
    prompt: Union[str, RunResult],
    session: Any,
    conversation_id: str,
) -> RunResult:
    """Runs a single agent interaction in streaming mode, handling HITL loops.

    Args:
        agent: The active agent to execute.
        prompt: The user prompt string or current run state/result.
        session: Active conversation session.
        conversation_id: Session conversation ID.

    Returns:
        RunResult: The final resolved execution result.
    """
    current_input: Any = prompt
    active_agent = agent

    while True:
        # Execute the streaming loop
        # The runner automatically loads conversation history from the session
        result_stream = Runner.run_streamed(
            starting_agent=active_agent,
            input=current_input,
            session=session,
        )

        # Print tokens, tools, and handoffs in real-time to stdout
        await print_stream_cli(result_stream)

        # Retrieve completed state to inspect for tool interruptions
        state = result_stream.to_state()
        interruptions = state.get_interruptions()

        if not interruptions:
            # No approvals pending: turn completed successfully
            return result_stream

        # Execute human-in-the-loop CLI prompts (blocks until resolved/aborted)
        resolved = cli_approve_interruptions(state)
        if not resolved:
            print("\n\033[31m⚠️ Execution paused. Pending approvals aborted.\033[0m")
            return result_stream

        # Feed the modified state with approvals back as input to resume
        logger.info("Resuming execution with human approvals...")
        current_input = state
        active_agent = result_stream.last_agent


async def repl_loop(agent_instance: Any, session_id: str) -> None:
    """Launches the interactive command-line chat session.

    Args:
        agent_instance: Starting orchestrator agent.
        session_id: Session identifier.
    """
    print("\n" + "=" * 60)
    print("\033[32m🚀 PRODUCTION-GRADE AI AGENTS SDK FRAMEWORK CLI\033[0m")
    print("  Orchestration: Multi-Agent System (Handoffs enabled)")
    print(f"  Session ID:    \033[36m{session_id}\033[0m")
    print(f"  Backend Store: \033[36m{settings.session_backend.upper()}\033[0m")
    print(f"  Default Model: \033[36m{settings.default_model}\033[0m")
    print("-" * 60)
    print("  Type \033[1m'exit'\033[0m or \033[1m'quit'\033[0m to end chat.")
    print("=" * 60 + "\n")

    session = session_manager.get_session(session_id)
    active_servers = build_active_servers()
    current_agent = agent_instance

    # Manage connection scopes of stdio-based and remote MCP servers
    async with mcp_connection_manager(active_servers) as mcp_manager:
        while True:
            try:
                # Ask user for input
                user_input = input("\033[34mUser >\033[0m ").strip()
                if not user_input:
                    continue
                if user_input.lower() in ("exit", "quit"):
                    print("Ending session. Goodbye!")
                    break

                # Stream response
                result = await run_interaction_streamed(
                    agent=current_agent,
                    prompt=user_input,
                    session=session,
                    conversation_id=session_id,
                )

                # Keep track of active agent context (e.g. if model handed off)
                current_agent = result.last_agent

            except (KeyboardInterrupt, EOFError):
                print("\nSession ended. Goodbye!")
                break
            except Exception as e:
                logger.error(f"Execution error: {e}", exc_info=True)
                print(f"\033[31mError during run: {e}\033[0m")


async def run_single_command(agent_instance: Any, prompt: str, session_id: str) -> None:
    """Executes a single user prompt and exits the system.

    Args:
        agent_instance: Starting orchestrator agent.
        prompt: Prompt string.
        session_id: Session identifier.
    """
    session = session_manager.get_session(session_id)
    active_servers = build_active_servers()

    async with mcp_connection_manager(active_servers):
        await run_interaction_streamed(
            agent=agent_instance,
            prompt=prompt,
            session=session,
            conversation_id=session_id,
        )


def main() -> None:
    """Parses command line arguments and bootstraps the framework runs."""
    parser = argparse.ArgumentParser(
        description="Production-Grade OpenAI Agents SDK Framework CLI."
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default=None,
        help="Optional single command to execute. If omitted, starts interactive chat.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Override the default LLM model (e.g., gpt-4o).",
    )
    parser.add_argument(
        "--session-backend",
        choices=["memory", "sqlite"],
        default=None,
        help="Override the default session state store.",
    )
    parser.add_argument(
        "--session-id",
        default=None,
        help="Specify conversation session ID (useful to resume SQLite histories).",
    )
    args = parser.parse_args()

    # Apply command-line configuration overrides
    if args.model:
        settings.default_model = args.model
    if args.session_backend:
        settings.session_backend = args.session_backend

    # Bootstrap configurations
    setup_logging(log_level=settings.log_level, log_format=settings.log_format)
    setup_agent_handoffs()

    # Pre-flight credential checks
    if not os.environ.get("OPENAI_API_KEY"):
        print("\n\033[31m❌ ERROR: OPENAI_API_KEY environment variable is missing.\033[0m")
        print("Please configure your api key in a \033[1m.env\033[0m file:")
        print("  OPENAI_API_KEY=your_key_here\n")
        sys.exit(1)

    # Establish conversation context ID
    session_id = args.session_id if args.session_id else str(uuid.uuid4())

    # Execute target mode
    if args.prompt:
        asyncio.run(
            run_single_command(
                agent_instance=orchestrator,
                prompt=args.prompt,
                session_id=session_id,
            )
        )
    else:
        asyncio.run(repl_loop(agent_instance=orchestrator, session_id=session_id))


if __name__ == "__main__":
    main()
