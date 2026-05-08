"""Context Modifier Chain (Pattern #6).

Implements immutable context transitions: tools return modifier callbacks
instead of directly mutating global state.

Pattern #6 rationale:
  - Tools receive a context snapshot and return a modifier function
  - Modifiers are applied sequentially, ONLY for exclusive (non-concurrent) tools
  - This prevents race conditions: if 3 tools modify context in parallel,
    the order is non-deterministic — so only exclusive tools can modify

This is functional programming at the system architecture level:
immutable context with explicit transition functions.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolContext:
    """Snapshot of the tool execution context at invocation time.

    Immutable: tools read from this but never write to it.
    They return a ContextModifier to produce the next context.
    """

    working_directory: str = "."
    current_branch: str = "main"
    recent_files: list[str] = field(default_factory=list)
    permissions: dict[str, bool] = field(default_factory=dict)
    custom: dict[str, Any] = field(default_factory=dict)

    def apply_modifier(self, modifier: ContextModifier) -> ToolContext:
        """Apply a modifier function and return the new context.

        The original context is NOT mutated — a copy is returned.
        """
        return self.copy_with(**modifier(self.to_dict()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "working_directory": self.working_directory,
            "current_branch": self.current_branch,
            "recent_files": list(self.recent_files),
            "permissions": dict(self.permissions),
            "custom": dict(self.custom),
        }

    def copy_with(self, **overrides: Any) -> ToolContext:
        """Create a new context with the given field overrides."""
        d = self.to_dict()
        d.update(overrides)
        return ToolContext(
            working_directory=d["working_directory"],
            current_branch=d["current_branch"],
            recent_files=d["recent_files"],
            permissions=d["permissions"],
            custom=d["custom"],
        )


# A context modifier is a pure function: dict → dict
ContextModifier = Callable[[dict[str, Any]], dict[str, Any]]


class ContextModifierChain:
    """Manages the sequential application of context modifiers.

    Only modifiers from EXCLUSIVE (non-concurrent) tools are applied.
    Modifiers from concurrent tools are silently discarded — applying
    them would produce non-deterministic results.

    Usage:
        chain = ContextModifierChain()
        chain.add_modifier(modifier_fn, is_exclusive=True)
        new_ctx = chain.apply(ctx)
    """

    def __init__(self) -> None:
        self._modifiers: list[ContextModifier] = []

    def add_modifier(self, modifier: ContextModifier, is_exclusive: bool) -> None:
        """Add a modifier to the chain.

        Args:
            modifier: The pure function that transforms context
            is_exclusive: True if the tool is exclusive (not concurrent).
                          Only exclusive modifiers are applied.
        """
        if is_exclusive:
            self._modifiers.append(modifier)

    def apply(self, context: ToolContext) -> ToolContext:
        """Apply all queued modifiers in order and return the new context.

        Modifiers are applied sequentially: f3(f2(f1(ctx))).
        """
        result = context
        for modifier in self._modifiers:
            result = result.apply_modifier(modifier)
        return result

    def clear(self) -> None:
        """Reset the modifier chain for the next iteration."""
        self._modifiers = []
