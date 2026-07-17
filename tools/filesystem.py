"""Filesystem tools with security guardrails for path traversal prevention.

Exposes safe directory listing, file reading, writing, and deletion operations
restricted to allowed project workspace root paths.
"""

import os
from pathlib import Path
from typing import List
from config import settings
from tools.base import framework_tool
from utils.logging import get_logger

logger = get_logger("tools.filesystem")


def validate_safe_path(target_path: str) -> Path:
    """Validates that a path resides within allowed filesystem roots.

    Prevents directory traversal attacks (e.g. '../../etc/passwd').

    Args:
        target_path: The file or directory path string to validate.

    Returns:
        Path: The absolute resolved Path object if safe.

    Raises:
        PermissionError: If the target path is outside the allowed directories.
    """
    resolved_target = Path(target_path).resolve()
    allowed_roots = settings.get_allowed_roots()

    for root in allowed_roots:
        resolved_root = Path(root).resolve()
        # Check if the resolved target path is either the root itself or sits under the root
        if resolved_root == resolved_target or resolved_root in resolved_target.parents:
            return resolved_target

    raise PermissionError(
        f"Access Denied: Path '{target_path}' lies outside allowed root directories."
    )


@framework_tool(name_override="list_directory")
async def list_directory(directory: str = ".") -> str:
    """Lists all files and subdirectories inside a directory.

    Args:
        directory: The folder path to inspect (defaults to '.').

    Returns:
        str: A formatted text block of files and folders inside the path.
    """
    try:
        safe_dir = validate_safe_path(directory)
        if not safe_dir.is_dir():
            return f"Error: Path '{directory}' is not a directory."

        entries = os.listdir(safe_dir)
        if not entries:
            return f"Directory '{directory}' is empty."

        lines = [f"Contents of directory '{directory}':"]
        for entry in sorted(entries):
            full_path = safe_dir / entry
            suffix = "/" if full_path.is_dir() else ""
            lines.append(f" - {entry}{suffix}")
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Error listing directory '{directory}': {e}", exc_info=True)
        return f"Error: {str(e)}"


@framework_tool(name_override="read_file")
async def read_file(file_path: str) -> str:
    """Reads the entire text contents of a file.

    Args:
        file_path: The file path to read from.

    Returns:
        str: The raw text content of the file.
    """
    try:
        safe_file = validate_safe_path(file_path)
        if not safe_file.is_file():
            return f"Error: File '{file_path}' does not exist or is not a file."

        content = safe_file.read_text(encoding="utf-8")
        return content
    except Exception as e:
        logger.error(f"Error reading file '{file_path}': {e}", exc_info=True)
        return f"Error: {str(e)}"


@framework_tool(name_override="write_file")
async def write_file(file_path: str, content: str) -> str:
    """Creates or overwrites a file with the specified content.

    Args:
        file_path: The file path to write to.
        content: The text content to put in the file.

    Returns:
        str: Status message showing success.
    """
    try:
        safe_file = validate_safe_path(file_path)
        # Create parent directories if they don't exist under the allowed root
        safe_file.parent.mkdir(parents=True, exist_ok=True)
        safe_file.write_text(content, encoding="utf-8")
        logger.info(f"File written successfully: {safe_file}")
        return f"Successfully wrote to file '{file_path}'."
    except Exception as e:
        logger.error(f"Error writing file '{file_path}': {e}", exc_info=True)
        return f"Error: {str(e)}"


@framework_tool(name_override="delete_file")
async def delete_file(file_path: str) -> str:
    """Deletes a file from the workspace.

    This is a sensitive tool that will trigger a Human-In-The-Loop approval.

    Args:
        file_path: The file path to delete.

    Returns:
        str: Status message showing success.
    """
    try:
        safe_file = validate_safe_path(file_path)
        if not safe_file.is_file():
            return f"Error: File '{file_path}' does not exist or is not a file."

        safe_file.unlink()
        logger.warning(f"File deleted: {safe_file}")
        return f"Successfully deleted file '{file_path}'."
    except Exception as e:
        logger.error(f"Error deleting file '{file_path}': {e}", exc_info=True)
        return f"Error: {str(e)}"
