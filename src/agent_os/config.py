"""Configuration system for the Agentic OS.

Loads settings from environment variables via python-dotenv and provides
a unified Settings dataclass used by all other modules.

Pattern #17 (Pure-Python native): All config logic is pure Python, no native deps.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@dataclass
class ModelSettings:
    """LLM model provider configuration."""

    provider: str = "openai"
    model_name: str = "gpt-4o"
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    temperature: float = 0.0
    max_tokens: int = 16384
    max_retries: int = 6
    timeout: int = 120
    streaming: bool = True

    @classmethod
    def from_env(cls) -> ModelSettings:
        return cls(
            model_name=os.getenv("MODEL_NAME", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            temperature=float(os.getenv("MODEL_TEMPERATURE", "0.0")),
            max_tokens=int(os.getenv("MODEL_MAX_TOKENS", "16384")),
            max_retries=int(os.getenv("MODEL_MAX_RETRIES", "6")),
            timeout=int(os.getenv("MODEL_TIMEOUT", "120")),
            streaming=os.getenv("MODEL_STREAMING", "true").lower() != "false",
        )


@dataclass
class SandboxSettings:
    """Sandbox environment configuration for isolated code execution."""

    sandbox_type: str = "local"  # local, modal, daytona, runloop
    root_dir: str = "."
    env_vars: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> SandboxSettings:
        return cls(
            sandbox_type=os.getenv("SANDBOX_TYPE", "local"),
            root_dir=os.getenv("SANDBOX_ROOT_DIR", "."),
        )


@dataclass
class PermissionSettings:
    """Permission control settings."""

    require_approval: bool = True
    approval_mode: str = "default"  # default, plan, accept_edits, bypass
    max_denial_count: int = 3
    max_denial_total: int = 20

    @classmethod
    def from_env(cls) -> PermissionSettings:
        return cls(
            require_approval=os.getenv("REQUIRE_APPROVAL", "true").lower() != "false",
            approval_mode=os.getenv("APPROVAL_MODE", "default"),
            max_denial_count=int(os.getenv("MAX_DENIAL_COUNT", "3")),
            max_denial_total=int(os.getenv("MAX_DENIAL_TOTAL", "20")),
        )


@dataclass
class ContextSettings:
    """Context management settings (Pattern #9)."""

    max_token_budget: int = 180000
    auto_compact_threshold: float = 0.85  # fraction of token budget before auto-compact
    max_tool_result_chars: int = 80000
    compact_summary_reserve: int = 20000  # tokens reserved for summary on compact

    @classmethod
    def from_env(cls) -> ContextSettings:
        return cls(
            max_token_budget=int(os.getenv("MAX_TOKEN_BUDGET", "180000")),
            auto_compact_threshold=float(os.getenv("AUTO_COMPACT_THRESHOLD", "0.85")),
            max_tool_result_chars=int(os.getenv("MAX_TOOL_RESULT_CHARS", "80000")),
            compact_summary_reserve=int(os.getenv("COMPACT_SUMMARY_RESERVE", "20000")),
        )


@dataclass
class LoggingSettings:
    """Logging and tracing settings."""

    level: str = "INFO"
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "coding-deepagent"

    @classmethod
    def from_env(cls) -> LoggingSettings:
        return cls(
            level=os.getenv("LOG_LEVEL", "INFO"),
            langsmith_tracing=os.getenv("LANGSMITH_TRACING", "false").lower() == "true",
            langsmith_api_key=os.getenv("LANGSMITH_API_KEY", ""),
            langsmith_project=os.getenv("LANGSMITH_PROJECT", "coding-deepagent"),
        )


@dataclass
class AgentSettings:
    """Top-level agent configuration."""

    name: str = "coding-deepagent"
    system_prompt: str | None = None
    skills_dir: str = "./skills/"
    memory_files: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> AgentSettings:
        memory_str = os.getenv("MEMORY_FILES", "")
        return cls(
            name=os.getenv("AGENT_NAME", "coding-deepagent"),
            system_prompt=os.getenv("AGENT_SYSTEM_PROMPT"),
            skills_dir=os.getenv("SKILLS_DIR", "./skills/"),
            memory_files=[f.strip() for f in memory_str.split(",") if f.strip()] if memory_str else [],
        )


@dataclass
class Settings:
    """Unified settings for the entire Agentic OS.

    Aggregates all sub-configuration classes. Use get_settings() to obtain
    a cached singleton instance.
    """

    model: ModelSettings = field(default_factory=ModelSettings)
    sandbox: SandboxSettings = field(default_factory=SandboxSettings)
    permissions: PermissionSettings = field(default_factory=PermissionSettings)
    context: ContextSettings = field(default_factory=ContextSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)
    agent: AgentSettings = field(default_factory=AgentSettings)
    debug: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            model=ModelSettings.from_env(),
            sandbox=SandboxSettings.from_env(),
            permissions=PermissionSettings.from_env(),
            context=ContextSettings.from_env(),
            logging=LoggingSettings.from_env(),
            agent=AgentSettings.from_env(),
            debug=os.getenv("DEBUG", "false").lower() == "true",
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton Settings instance loaded from environment.

    Uses lru_cache for singleton semantics — the instance is created once
    on first call and reused for all subsequent calls.
    """
    return Settings.from_env()
