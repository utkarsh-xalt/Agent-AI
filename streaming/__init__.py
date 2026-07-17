"""Streaming event processing package.

Exposes asynchronous stream generators and CLI printing helpers.
"""

from streaming.process import process_stream, print_stream_cli

__all__ = ["process_stream", "print_stream_cli"]
