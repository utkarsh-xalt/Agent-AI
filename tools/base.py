"""Base tools setup and decorators for the OpenAI Agents SDK.

This module provides framework_tool, which wraps the SDK's function_tool to
automatically apply human-in-the-loop (HITL) approval rules.
"""

from functools import wraps
from typing import Any, Callable, Optional, Union, overload
from agents import function_tool
from agents.tool import FunctionTool, ToolFunction
from hitl.approval import should_require_approval
from utils.logging import get_logger

logger = get_logger("tools.base")


@overload
def framework_tool(func: ToolFunction[Any]) -> FunctionTool:
    ...


@overload
def framework_tool(
    *,
    name_override: Optional[str] = None,
    description_override: Optional[str] = None,
    strict_mode: bool = True,
    needs_approval: Optional[Union[bool, Callable[..., Any]]] = None,
    timeout: Optional[float] = 30.0,
    **kwargs: Any,
) -> Callable[[ToolFunction[Any]], FunctionTool]:
    ...


def framework_tool(
    func: Optional[ToolFunction[Any]] = None,
    *,
    name_override: Optional[str] = None,
    description_override: Optional[str] = None,
    strict_mode: bool = True,
    needs_approval: Optional[Union[bool, Callable[..., Any]]] = None,
    timeout: Optional[float] = 30.0,
    **kwargs: Any,
) -> Union[FunctionTool, Callable[[ToolFunction[Any]], FunctionTool]]:
    """Framework decorator for wrapping python functions as agent tools.

    Automatically integrates the tool with the global human-in-the-loop approval
    workflow (`should_require_approval`) unless a custom approval parameter is provided.

    Args:
        func: The standard python function to register as a tool.
        name_override: Optional name to override function name.
        description_override: Optional description to override docstring.
        strict_mode: Ensure strictly formatted JSON schema output.
        needs_approval: Override boolean or callable checking human approval.
        timeout: Limit execution time in seconds (defaults to 30s).
        **kwargs: Forwarded to SDK function_tool parameters.

    Returns:
        Union[FunctionTool, Callable]: The SDK function tool or a decorator function.
    """
    # If no custom needs_approval rule is passed, default to global rule
    if needs_approval is None:
        needs_approval = should_require_approval

    def decorator(fn: ToolFunction[Any]) -> FunctionTool:
        logger.debug(f"Registering tool: {name_override or fn.__name__}")

        # Construct and call standard function_tool decorator
        ft_decorator = function_tool(
            name_override=name_override,
            description_override=description_override,
            strict_mode=strict_mode,
            needs_approval=needs_approval,
            timeout=timeout,
            **kwargs,
        )
        ft = ft_decorator(fn)
        # Attach raw underlying function for testing and direct programmatic calling
        setattr(ft, "func", fn)
        return ft

    if func is not None:
        return decorator(func)
    return decorator
