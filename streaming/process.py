"""Streaming event processor for the OpenAI Agents SDK Framework.

Parses raw SDK stream events into decoupled structures suitable for CLI,
WebSockets, or FastAPI outputs, and prints beautifully formatted logs for CLI runs.
"""

from typing import Any, AsyncIterator, Dict, Optional
from openai.types.responses.response_text_delta_event import ResponseTextDeltaEvent
from openai.types.responses.response_reasoning_text_delta_event import ResponseReasoningTextDeltaEvent
from openai.types.responses.response_reasoning_summary_text_delta_event import ResponseReasoningSummaryTextDeltaEvent
from agents import RunResultStreaming
from agents.stream_events import AgentUpdatedStreamEvent, RawResponsesStreamEvent, RunItemStreamEvent
from utils.logging import get_logger

logger = get_logger("streaming.process")


async def process_stream(result_streaming: RunResultStreaming) -> AsyncIterator[Dict[str, Any]]:
    """Asynchronously iterates and processes SDK stream events.

    Parses raw events into a structured framework event format to decouple output
    interfaces (CLI, WebSockets, APIs) from the SDK internals.

    Args:
        result_streaming: The active streaming result from Runner.run_streamed.

    Yields:
        Dict[str, Any]: Structured representation of the event containing:
                        - "event_type": str ('text_delta', 'reasoning_delta', 'tool_call', 'tool_output', 'handoff', 'usage')
                        - "content": Any
                        - "metadata": dict
    """
    total_input_tokens = 0
    total_output_tokens = 0
    total_reasoning_tokens = 0

    async for event in result_streaming.stream_events():
        # 1. Handle Raw Responses (text and reasoning deltas)
        if isinstance(event, RawResponsesStreamEvent):
            data = event.data
            if isinstance(data, ResponseTextDeltaEvent):
                yield {
                    "event_type": "text_delta",
                    "content": data.delta,
                    "metadata": {},
                }
            elif isinstance(data, ResponseReasoningTextDeltaEvent):
                yield {
                    "event_type": "reasoning_delta",
                    "content": data.delta,
                    "metadata": {"type": "full"},
                }
            elif isinstance(data, ResponseReasoningSummaryTextDeltaEvent):
                yield {
                    "event_type": "reasoning_delta",
                    "content": data.delta,
                    "metadata": {"type": "summary"},
                }

        # 2. Handle Agent Lifecycle Events
        elif isinstance(event, RunItemStreamEvent):
            item = event.item
            event_name = event.name

            if event_name == "tool_called" or item.type == "tool_call_item":
                tool_name = getattr(item, "name", "Unknown Tool")
                arguments = getattr(item, "arguments", {})
                yield {
                    "event_type": "tool_call",
                    "content": f"Executing tool: {tool_name}",
                    "metadata": {
                        "tool_name": tool_name,
                        "arguments": arguments,
                    },
                }
            elif event_name == "tool_output" or item.type == "tool_call_output_item":
                tool_name = getattr(item, "name", "Unknown Tool")
                output = getattr(item, "output", "")
                yield {
                    "event_type": "tool_output",
                    "content": f"Tool '{tool_name}' output received.",
                    "metadata": {
                        "tool_name": tool_name,
                        "output": str(output),
                    },
                }
            elif event_name in ("handoff_requested", "handoff_occured"):
                target_agent = getattr(item, "target_agent_name", "Unknown Agent")
                yield {
                    "event_type": "handoff",
                    "content": f"Handoff to agent: {target_agent}",
                    "metadata": {"target_agent": target_agent},
                }

        # 3. Handle Agent Updates
        elif isinstance(event, AgentUpdatedStreamEvent):
            new_agent_name = event.new_agent.name
            yield {
                "event_type": "agent_updated",
                "content": f"Active agent updated to: {new_agent_name}",
                "metadata": {"agent_name": new_agent_name},
            }

    # 4. Extract usage statistics once stream completes
    # RunResultStreaming properties provide access to the completed RunResult
    try:
        run_result = result_streaming
        for resp in getattr(run_result, "raw_responses", []):
            usage = getattr(resp, "usage", None)
            if usage:
                total_input_tokens += getattr(usage, "input_tokens", 0) or 0
                total_output_tokens += getattr(usage, "output_tokens", 0) or 0
                
                # Check for reasoning tokens in details
                details = getattr(usage, "output_tokens_details", None)
                if details and hasattr(details, "reasoning_tokens"):
                    total_reasoning_tokens += getattr(details, "reasoning_tokens", 0) or 0

        yield {
            "event_type": "usage",
            "content": "Usage statistics aggregated.",
            "metadata": {
                "input_tokens": total_input_tokens,
                "output_tokens": total_output_tokens,
                "reasoning_tokens": total_reasoning_tokens,
                "total_tokens": total_input_tokens + total_output_tokens,
            },
        }
    except Exception as e:
        logger.error(f"Failed to extract usage statistics from stream result: {e}")


async def print_stream_cli(result_streaming: RunResultStreaming) -> None:
    """Consumes the stream event processor and prints formatted logs to CLI.

    Args:
        result_streaming: The active streaming result.
    """
    async for event in process_stream(result_streaming):
        event_type = event["event_type"]
        content = event["content"]
        metadata = event["metadata"]

        if event_type == "text_delta":
            print(content, end="", flush=True)

        elif event_type == "reasoning_delta":
            # Display reasoning in light gray / dim mode if supported
            # Never fabricate CoT, only output what model provides
            print(f"\033[90m{content}\033[0m", end="", flush=True)

        elif event_type == "tool_call":
            tool_name = metadata.get("tool_name")
            args = metadata.get("arguments")
            print(f"\n\033[35m[Tool Call]\033[0m Calling \033[36m{tool_name}\033[0m with args: {args}")

        elif event_type == "tool_output":
            tool_name = metadata.get("tool_name")
            output_snippet = metadata.get("output", "")
            # Truncate long tool outputs for CLI display
            if len(output_snippet) > 200:
                output_snippet = output_snippet[:200] + "... (truncated)"
            print(f"\033[35m[Tool Output]\033[0m \033[36m{tool_name}\033[0m -> {output_snippet}")

        elif event_type == "handoff":
            target = metadata.get("target_agent")
            print(f"\n\033[33m[Handoff]\033[0m Delegating task to \033[32m{target}\033[0m...")

        elif event_type == "agent_updated":
            agent_name = metadata.get("agent_name")
            print(f"\033[32m[Agent Context]\033[0m Switched active agent to: \033[1m{agent_name}\033[0m")

        elif event_type == "usage":
            input_t = metadata.get("input_tokens", 0)
            output_t = metadata.get("output_tokens", 0)
            reason_t = metadata.get("reasoning_tokens", 0)
            total_t = metadata.get("total_tokens", 0)

            print("\n" + "-" * 40)
            print("\033[32m📈 USAGE STATISTICS\033[0m")
            print(f"  Input Tokens:      {input_t}")
            print(f"  Output Tokens:     {output_t}")
            if reason_t > 0:
                print(f"  Reasoning Tokens:  {reason_t}")
            print(f"  Total Tokens:      {total_t}")
            print("-" * 40)
