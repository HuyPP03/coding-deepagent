"""Built-in hooks for the Agentic OS.

Provides a set of default hooks that are loaded on startup:
  - Tool logging hook
  - Permission logging hook
  - Session metrics hook
  - Token budget monitoring hook
"""

from __future__ import annotations

import logging
import time
from typing import Any

from agent_os.hooks.base import Hook, HookEvent, HookRegistry

logger = logging.getLogger(__name__)


def _tool_logging_hook(context: dict[str, Any]) -> None:
    """Log every tool call and result."""
    tool_name = context.get("tool_name", "unknown")
    args = context.get("tool_args", {})
    logger.debug("Tool call: %s(%s)", tool_name, args)


def _permission_logging_hook(context: dict[str, Any]) -> None:
    """Log permission decisions."""
    command = context.get("command", "")
    allowed = context.get("allowed", False)
    reason = context.get("reason", "")
    if not allowed:
        logger.warning("Permission denied: %s — %s", command, reason)
    else:
        logger.debug("Permission granted: %s — %s", command, reason)


def _session_start_hook(context: dict[str, Any]) -> None:
    """Record session start time."""
    context["session_start_time"] = time.time()
    logger.info("Session started")


def _session_end_hook(context: dict[str, Any]) -> None:
    """Record session metrics."""
    start = context.get("session_start_time")
    if start:
        duration = time.time() - start
        logger.info("Session ended — duration: %.1fs", duration)


def _token_budget_hook(context: dict[str, Any]) -> None:
    """Monitor token budget and warn when approaching limit."""
    used = context.get("token_count", 0)
    budget = context.get("max_budget", 180_000)
    if budget > 0 and used / budget > 0.85:
        logger.warning("Token budget: %s/%s (%.1f%%)", used, budget, used / budget * 100)


def _tool_error_hook(context: dict[str, Any]) -> None:
    """Log tool errors."""
    tool_name = context.get("tool_name", "unknown")
    error = context.get("error", "unknown error")
    logger.error("Tool error: %s — %s", tool_name, error)


def register_builtin_hooks(registry: HookRegistry) -> HookRegistry:
    """Register all built-in hooks onto the given registry.

    Returns the registry for chaining.
    """
    hooks = [
        Hook(name="builtin.tool_logging", event=HookEvent.BEFORE_TOOL_CALL, callback=_tool_logging_hook, priority=500),
        Hook(name="builtin.tool_error", event=HookEvent.ON_TOOL_ERROR, callback=_tool_error_hook, priority=100),
        Hook(
            name="builtin.permission_logging",
            event=HookEvent.AFTER_PERMISSION_CHECK,
            callback=_permission_logging_hook,
            priority=500,
        ),
        Hook(
            name="builtin.session_start", event=HookEvent.ON_SESSION_START, callback=_session_start_hook, priority=100
        ),
        Hook(name="builtin.session_end", event=HookEvent.ON_SESSION_END, callback=_session_end_hook, priority=100),
        Hook(name="builtin.token_budget", event=HookEvent.BEFORE_COMPACT, callback=_token_budget_hook, priority=200),
    ]
    registry.register_many(hooks)
    return registry
