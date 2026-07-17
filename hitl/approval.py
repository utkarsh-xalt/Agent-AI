"""Human-In-The-Loop (HITL) approval workflows for sensitive agent tools.

This module provides decider callbacks, CLI prompt handlers, and execution
wrappers to pause runs on sensitive tools, request human approvals, and resume.
"""

import asyncio
from typing import Any, Callable, List, Optional, Union
from agents import Agent, Runner, RunResult, RunState
from agents.items import TResponseInputItem
from agents.run_context import RunContextWrapper
from utils.logging import get_logger
from config import settings

logger = get_logger("hitl.approval")


def should_require_approval(
    run_context: RunContextWrapper[Any],
    tool_parameters: dict[str, Any],
    call_id: str,
) -> bool:
    """Dynamic decider callable for function tools.

    Determines if a tool call requires human review based on global settings.

    Args:
        run_context: The execution context wrapper.
        tool_parameters: Arguments passed by the LLM to the tool.
        call_id: The unique identifier of the tool call.

    Returns:
        bool: True if approval is required.
    """
    if not settings.hitl_enabled:
        return False

    # Retrieve the executing tool's name
    # The run_context wrapper provides access to the current tool's name or metadata
    tool_name = getattr(run_context, "tool_name", None)
    if not tool_name and hasattr(run_context, "current_span"):
        # Fallback to check span metadata if available
        span = run_context.current_span
        if span and hasattr(span, "name"):
            tool_name = span.name

    if not tool_name:
        # Default behavior: if tool name cannot be resolved, check if any sensitive tools match
        # or require approval by default.
        return False

    return tool_name in settings.hitl_sensitive_tools


def cli_approve_interruptions(run_state: RunState) -> bool:
    """Interacts with the user via CLI stdout/stdin to approve or reject paused tools.

    Args:
        run_state: The current RunState containing pending interruptions.

    Returns:
        bool: True if all interruptions were successfully resolved (approved/rejected).
              False if the user aborted the process.
    """
    interruptions = run_state.get_interruptions()
    if not interruptions:
        return True

    print("\n" + "=" * 60)
    print("\033[33m⚠️  HUMAN-IN-THE-LOOP APPROVAL REQUIRED\033[0m")
    print("=" * 60)
    print(f"The agent has requested execution of {len(interruptions)} sensitive tool(s):\n")

    for idx, item in enumerate(interruptions, start=1):
        tool_name = item.name or item.qualified_name or "Unknown Tool"
        print(f"[{idx}] Tool: \033[36m{tool_name}\033[0m")
        print(f"    Arguments: {item.arguments}")
        print("-" * 60)

        approved = False
        while True:
            response = input("Action: Approve execution? [y]es / [n]o / [a]bort: ").strip().lower()
            if response in ("y", "yes"):
                run_state.approve(item)
                print(f"Status: \033[32mApproved\033[0m tool '{tool_name}'\n")
                approved = True
                break
            elif response in ("n", "no"):
                rejection_msg = input("Provide reason for rejection (optional): ").strip()
                run_state.reject(
                    item,
                    rejection_message=rejection_msg if rejection_msg else "User rejected the tool call."
                )
                print(f"Status: \033[31mRejected\033[0m tool '{tool_name}'\n")
                approved = True
                break
            elif response in ("a", "abort"):
                print("\033[31mExecution aborted by user.\033[0m\n")
                return False
            else:
                print("Invalid option. Please enter 'y', 'n', or 'a'.")

    print("=" * 60 + "\n")
    return True


async def run_agent_with_hitl(
    starting_agent: Agent[Any],
    input_val: Union[str, List[TResponseInputItem], RunState[Any]],
    *,
    context: Optional[Any] = None,
    max_turns: Optional[int] = 10,
    hooks: Optional[Any] = None,
    run_config: Optional[Any] = None,
    previous_response_id: Optional[str] = None,
    auto_previous_response_id: bool = False,
    conversation_id: Optional[str] = None,
    session: Optional[Any] = None,
    approve_callback: Callable[[RunState], bool] = cli_approve_interruptions,
) -> RunResult:
    """Wraps agent execution with an interactive approval interruption resolution loop.

    Args:
        starting_agent: The initial agent to run.
        input_val: Prompt string, list of history items, or current RunState.
        context: Context object passed to the run loop.
        max_turns: Limit on agent loops before returning.
        hooks: RunHooks listener instance.
        run_config: Execution config parameters.
        previous_response_id: Link back response ID.
        auto_previous_response_id: Automatically link back previous turn.
        conversation_id: Unique chat identifier.
        session: Active storage session.
        approve_callback: Action handler that resolves run state interruptions.

    Returns:
        RunResult: The final agent execution result.
    """
    logger.info("Executing run loop (HITL wrapper enabled)...")

    # If session is provided, clear conflicting conversation parameters
    conv_id = None if session is not None else conversation_id
    prev_resp_id = None if session is not None else previous_response_id
    auto_prev_resp = False if session is not None else auto_previous_response_id

    # Initial execution run
    result = await Runner.run(
        starting_agent=starting_agent,
        input=input_val,
        context=context,
        max_turns=max_turns,
        hooks=hooks,
        run_config=run_config,
        previous_response_id=prev_resp_id,
        auto_previous_response_id=auto_prev_resp,
        conversation_id=conv_id,
        session=session,
    )

    state = result.to_state()
    interruptions = state.get_interruptions()

    # Loop resolving interruptions and resuming execution
    while interruptions:
        logger.info(f"Agent execution paused. {len(interruptions)} tool(s) awaiting approval.")
        
        # Run blocking CLI or dynamic callback in a separate thread if needed
        # (input() blocks, so running via asyncio in a thread keeps loop alive)
        resolved = await asyncio.to_thread(approve_callback, state)
        if not resolved:
            logger.warning("HITL approval aborted by user. Returning current result.")
            return result

        logger.info("Resuming run with updated approval states...")
        result = await Runner.run(
            starting_agent=starting_agent,
            input=state,
            context=context,
            max_turns=max_turns,
            hooks=hooks,
            run_config=run_config,
            previous_response_id=prev_resp_id,
            auto_previous_response_id=auto_prev_resp,
            conversation_id=conv_id,
            session=session,
        )

        state = result.to_state()
        interruptions = state.get_interruptions()

    logger.info("Run loop completed successfully.")
    return result
