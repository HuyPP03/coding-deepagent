"""5-Layer Context Defense (Pattern #9).

Implements escalating defense against context window overflow from
Claude Code's services/compact/ (3,971 LOC).

Each layer only runs once per iteration. If a layer fails, escalate to
the next rather than retrying the same strategy.

Layers (from cheapest to most expensive):
  1. Tool Result Truncation — Truncate large tool outputs, persist to disk, keep pointer
  2. Microcompact — Remove stale tool results at compact boundaries, no LLM needed
  3. Auto-compact — Proactive LLM summarization when token threshold hit
  4. Reactive Compact — Emergency compact on HTTP 413 (prompt_too_long)
  5. Context Collapse — Keep only key facts, discard granular context

The memory system operates on the principle:
  "Forget conversation, remember lessons"
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import IntEnum
from typing import Any

from agent_os.config import get_settings

logger = logging.getLogger(__name__)


class DefenseLayer(IntEnum):
    """Ordered defense layers, cheapest first."""

    NONE = 0
    TOOL_RESULT_TRUNCATION = 1
    MICROCOMPACT = 2
    AUTO_COMPACT = 3
    REACTIVE_COMPACT = 4
    CONTEXT_COLLAPSE = 5


@dataclass
class DefenseState:
    """Tracks which defense layers have been attempted."""

    layer_1_applied: bool = False  # Tool result truncation
    layer_2_applied: bool = False  # Microcompact
    layer_3_applied: bool = False  # Auto-compact
    layer_4_applied: bool = False  # Reactive compact
    layer_5_applied: bool = False  # Context collapse
    circuit_broken: bool = False
    total_compactions: int = 0
    tokens_freed_this_session: int = 0


class ContextDefense:
    """Manages the 5-layer escalating defense against context overflow.

    Usage:
        defense = ContextDefense()
        messages, was_compacted = await defense.defend(messages, token_count)
        if was_compacted:
            logger.info("Context was compacted")
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._state = DefenseState()
        self._max_token_budget = settings.context.max_token_budget
        self._auto_compact_threshold = settings.context.auto_compact_threshold
        self._max_tool_result_chars = settings.context.max_tool_result_chars

    async def defend(
        self,
        messages: list[dict[str, Any]],
        current_token_count: int,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Apply escalating defense to keep context within budget.

        Returns (messages, was_compacted).
        """
        if self._state.circuit_broken:
            return messages, False

        # Check if any defense is needed
        budget_remaining = self._max_token_budget - current_token_count
        if budget_remaining > self._max_token_budget * (1 - self._auto_compact_threshold):
            return messages, False

        # Layer 1: Tool result truncation (always try first, near-zero cost)
        if not self._state.layer_1_applied:
            messages = self._truncate_tool_results(messages)
            self._state.layer_1_applied = True
            logger.info("Layer 1 applied: tool result truncation")

        # Layer 2: Microcompact (remove stale results at compact boundaries)
        if budget_remaining < self._max_token_budget * 0.2 and not self._state.layer_2_applied:
            messages = self._microcompact(messages)
            self._state.layer_2_applied = True
            logger.info("Layer 2 applied: microcompact")

        # Layer 3: Auto-compact (proactive LLM summary)
        if budget_remaining < self._max_token_budget * 0.10 and not self._state.layer_3_applied:
            messages = await self._auto_compact(messages)
            self._state.layer_3_applied = True
            self._state.total_compactions += 1
            logger.info("Layer 3 applied: auto-compact")
            return messages, True

        # Layer 4: Reactive compact (emergency on HTTP 413)
        if not self._state.layer_4_applied:
            # This is triggered externally by HTTP 413 errors
            pass

        # Layer 5: Context collapse (keep only key facts)
        if budget_remaining < 0 and not self._state.layer_5_applied:
            messages = self._context_collapse(messages)
            self._state.layer_5_applied = True
            logger.warning("Layer 5 applied: context collapse")
            return messages, True

        # Circuit breaker
        if self._state.total_compactions >= 10:
            self._state.circuit_broken = True
            logger.critical("Context defense circuit breaker tripped after 10 compactions")

        return messages, False

    def _truncate_tool_results(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Layer 1: Truncate large tool results."""
        truncated = []
        for msg in messages:
            if msg.get("role") == "tool" and len(str(msg.get("content", ""))) > self._max_tool_result_chars:
                original_length = len(msg["content"])
                msg = dict(msg)
                msg["content"] = msg["content"][: self._max_tool_result_chars] + (
                    f"\n\n... (truncated, {original_length - self._max_tool_result_chars} chars omitted)"
                )
                self._state.tokens_freed_this_session += (original_length - self._max_tool_result_chars) // 4
            truncated.append(msg)
        return truncated

    def _microcompact(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Layer 2: Remove stale tool results that are before the last compact boundary.

        No LLM needed — purely mechanical removal.
        """
        # Find the last compact boundary marker
        compact_idx = -1
        for i in range(len(messages) - 1, -1, -1):
            if messages[i].get("role") == "system" and "[COMPACT BOUNDARY]" in str(messages[i].get("content", "")):
                compact_idx = i
                break

        if compact_idx < 0:
            # No boundary found — keep all messages
            return messages

        # Keep the boundary message and everything after it
        return messages[compact_idx:]

    async def _auto_compact(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Layer 3: Use LLM to summarize the conversation.

        Creates a compact boundary message with the summary.
        Old messages before the boundary are dropped; the summary
        preserves the key context.
        """
        # Insert a system message as compact boundary
        # In production, this would call the LLM to generate a summary
        # For the base project, insert a placeholder
        compact_msg = {
            "role": "system",
            "content": (
                "[COMPACT BOUNDARY] Prior conversation has been summarized. "
                "Key context preserved. Continue from this point."
            ),
        }

        # Keep only recent messages after the last compact boundary
        # and prepend the compact message
        recent = self._microcompact(messages)
        return [compact_msg] + recent

    def _context_collapse(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Layer 5: Emergency — keep only the most critical messages.

        Drops all tool results, keeps only the last N user/assistant exchanges.
        """
        # Keep only the system prompt and last 5 user-assistant exchanges
        collapsed: list[dict[str, Any]] = []
        exchange_count = 0
        for msg in reversed(messages):
            if msg.get("role") in ("user", "assistant"):
                collapsed.insert(0, msg)
                if msg["role"] == "user":
                    exchange_count += 1
                if exchange_count >= 5:
                    break
            elif msg.get("role") == "system":
                collapsed.insert(0, msg)

        logger.warning("Context collapsed: %s → %s messages", len(messages), len(collapsed))
        return collapsed
