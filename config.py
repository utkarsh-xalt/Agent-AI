"""Configuration management for the OpenAI Agents SDK Framework.

This module loads, validates, and exposes configuration settings from the
environment or .env files using Pydantic Settings.
"""

import os
from pathlib import Path
from typing import Any, List, Optional, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Ensure .env is loaded before Pydantic parses settings
load_dotenv()


class Settings(BaseSettings):
    """Global configuration settings for the AI Agents Framework.

    Loads values from environment variables or a .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core OpenAI Settings
    openai_api_key: Optional[str] = Field(
        default=None,
        alias="OPENAI_API_KEY",
        description="OpenAI API authentication key.",
    )
    default_model: str = Field(
        default="gpt-4o-mini",
        alias="DEFAULT_MODEL",
        description="Default LLM model to be used by agents.",
    )

    # Logging and Observability
    log_level: str = Field(
        default="INFO",
        alias="LOG_LEVEL",
        description="Logging severity level (DEBUG, INFO, WARNING, ERROR, CRITICAL).",
    )
    log_format: str = Field(
        default="console",
        alias="LOG_FORMAT",
        description="Structured logging format: 'console' (colorized text) or 'json' (structured JSON).",
    )

    # Human In The Loop (HITL) Approval
    hitl_enabled: bool = Field(
        default=True,
        alias="HITL_ENABLED",
        description="Whether human-in-the-loop approvals are enabled globally.",
    )
    hitl_sensitive_tools: Union[List[str], str] = Field(
        default=["delete_file", "send_email", "process_payment"],
        alias="HITL_SENSITIVE_TOOLS",
        description="Tool names that require human approval before execution.",
    )

    # State & Memory Settings
    session_backend: str = Field(
        default="memory",
        alias="SESSION_BACKEND",
        description="Backend storage for session state: 'memory' or 'sqlite'.",
    )
    sqlite_db_path: str = Field(
        default="sessions.db",
        alias="SQLITE_DB_PATH",
        description="Path to SQLite database file if session_backend is sqlite.",
    )

    # Model Context Protocol (MCP) Configuration
    mcp_filesystem_allowed_roots: Union[List[str], str] = Field(
        default=[],
        alias="MCP_FILESYSTEM_ALLOWED_ROOTS",
        description="Directory paths that the Filesystem MCP server is allowed to access.",
    )
    mcp_weather_api_key: Optional[str] = Field(
        default=None,
        alias="MCP_WEATHER_API_KEY",
        description="API key for weather data provider if using Weather MCP tools.",
    )

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, val: str) -> str:
        """Validate logging severity level."""
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper_val = val.upper()
        if upper_val not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {allowed}")
        return upper_val

    @field_validator("log_format")
    @classmethod
    def validate_log_format(cls, val: str) -> str:
        """Validate log formatting settings."""
        allowed = {"console", "json"}
        lower_val = val.lower()
        if lower_val not in allowed:
            raise ValueError(f"LOG_FORMAT must be one of {allowed}")
        return lower_val

    @field_validator("session_backend")
    @classmethod
    def validate_session_backend(cls, val: str) -> str:
        """Validate session state store backend selection."""
        allowed = {"memory", "sqlite"}
        lower_val = val.lower()
        if lower_val not in allowed:
            raise ValueError(f"SESSION_BACKEND must be one of {allowed}")
        return lower_val

    @field_validator("hitl_sensitive_tools", "mcp_filesystem_allowed_roots", mode="before")
    @classmethod
    def parse_comma_separated_list(cls, val: Any) -> List[str]:
        """Convert a comma-separated string to a list of strings if necessary."""
        if isinstance(val, str):
            return [item.strip() for item in val.split(",") if item.strip()]
        return val

    def get_allowed_roots(self) -> List[Path]:
        """Convert allowed roots strings to absolute Path objects, default to current workspace.

        Returns:
            List[Path]: List of resolved absolute paths allowed for file access.
        """
        if not self.mcp_filesystem_allowed_roots:
            # Default to the workspace directory
            return [Path(os.getcwd()).resolve()]

        paths = []
        for p in self.mcp_filesystem_allowed_roots:
            paths.append(Path(p).resolve())
        return paths


# Export Settings object as a single source of truth configuration instance
settings = Settings()
