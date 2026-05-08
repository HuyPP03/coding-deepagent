"""Hooks base — 26 lifecycle events across 8 categories (Pattern #14-16).

Provides the plugin infrastructure for extending the agent at runtime.
Hooks are registered by category and event name, then dispatched by
the engine at the appropriate lifecycle points.

Event categories:
  - tool: before_tool_call, after_tool_call, on_tool_error
  - permission: before_permission_check, after_permission_check
  - session: on_session_start, on_session_end
  - agent: before_agent, after_agent, on_agent_error
  - task: on_task_start, on_task_complete, on_task_error
  - context: before_compact, after_compact
  - filesystem: before_file_read, after_file_write
  - ui: on_stream_event, on_user_input
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class HookEvent(Enum):
    """All 26 lifecycle hook events."""

    # Tool events
    BEFORE_TOOL_CALL = "before_tool_call"
    AFTER_TOOL_CALL = "after_tool_call"
    ON_TOOL_ERROR = "on_tool_error"

    # Permission events
    BEFORE_PERMISSION_CHECK = "before_permission_check"
    AFTER_PERMISSION_CHECK = "after_permission_check"

    # Session events
    ON_SESSION_START = "on_session_start"
    ON_SESSION_END = "on_session_end"

    # Agent events
    BEFORE_AGENT = "before_agent"
    AFTER_AGENT = "after_agent"
    ON_AGENT_ERROR = "on_agent_error"

    # Task events
    ON_TASK_START = "on_task_start"
    ON_TASK_COMPLETE = "on_task_complete"
    ON_TASK_ERROR = "on_task_error"

    # Context events
    BEFORE_COMPACT = "before_compact"
    AFTER_COMPACT = "after_compact"

    # Filesystem events
    BEFORE_FILE_READ = "before_file_read"
    AFTER_FILE_WRITE = "after_file_write"

    # UI events
    ON_STREAM_EVENT = "on_stream_event"
    ON_USER_INPUT = "on_user_input"


@dataclass
class Hook:
    """A single hook registration with metadata.

    Hooks can be sync or async functions. Async hooks are awaited,
    sync hooks are called directly. Both receive a dict context.
    """

    name: str
    event: HookEvent
    callback: Callable[..., Any]
    priority: int = 100  # Lower = earlier execution
    enabled: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def __call__(self, context: dict[str, Any]) -> Any:
        if not self.enabled:
            return None
        try:
            return self.callback(context)
        except Exception as exc:
            logger.error("Hook '%s' failed: %s", self.name, exc)
            return None

    async def acall(self, context: dict[str, Any]) -> Any:
        if not self.enabled:
            return None
        try:
            result = self.callback(context)
            if asyncio.iscoroutine(result):
                return await result
            return result
        except Exception as exc:
            logger.error("Hook '%s' failed: %s", self.name, exc)
            return None


class HookRegistry:
    """Manages hook registration and dispatching.

    Hooks are stored per event and dispatched in priority order.
    """

    def __init__(self) -> None:
        self._hooks: dict[HookEvent, list[Hook]] = {event: [] for event in HookEvent}

    def register(self, hook: Hook) -> None:
        self._hooks[hook.event].append(hook)
        self._hooks[hook.event].sort(key=lambda h: h.priority)

    def register_many(self, hooks: list[Hook]) -> None:
        for hook in hooks:
            self.register(hook)

    def unregister(self, name: str, event: HookEvent) -> bool:
        before = len(self._hooks[event])
        self._hooks[event] = [h for h in self._hooks[event] if h.name != name]
        return len(self._hooks[event]) < before

    def get_hooks(self, event: HookEvent) -> list[Hook]:
        return [h for h in self._hooks[event] if h.enabled]

    def dispatch(self, event: HookEvent, context: dict[str, Any] | None = None) -> list[Any]:
        """Synchronously dispatch all hooks for an event."""
        ctx = context or {}
        results = []
        for hook in self.get_hooks(event):
            result = hook(ctx)
            results.append(result)
        return results

    async def adispatch(self, event: HookEvent, context: dict[str, Any] | None = None) -> list[Any]:
        """Asynchronously dispatch all hooks for an event."""
        ctx = context or {}
        results = []
        for hook in self.get_hooks(event):
            result = await hook.acall(ctx)
            results.append(result)
        return results

    def count(self, event: HookEvent | None = None) -> int:
        if event:
            return len(self._hooks[event])
        return sum(len(hooks) for hooks in self._hooks.values())

    def clear(self) -> None:
        for event in HookEvent:
            self._hooks[event] = []
