"""Compaction Manager — auto-compact and microcompact logic.

Handles the mechanical aspects of context compaction:
  - Microcompact: Remove stale tool results at compact boundaries (no LLM)
  - Auto-compact: Trigger LLM summarization when token threshold reached
  - Compact boundary tracking

Pattern #9 component: Layers 2 and 3 of the 5-layer context defense.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class CompactBoundary:
    """Marks a point in the conversation where compaction occurred.

    Messages before this boundary are considered "archived" and are
    replaced by the summary in the boundary message.
    """

    message_index: int
    summary: str
    tokens_archived: int
    turn_count: int


@dataclass
class CompactionTracker:
    """Tracks compaction state across a session."""

    boundaries: list[CompactBoundary] = field(default_factory=list)
    total_tokens_freed: int = 0
    compaction_count: int = 0
    last_compact_at_turn: int = 0
    micro_compactions: int = 0


class CompactionManager:
    """Manages conversation compaction operations.

    Two compaction modes:
      - Microcompact: Mechanical — remove stale tool results before the
        last compact boundary. No LLM call needed. Very cheap.
      - Auto-compact: LLM-powered — summarize entire conversation,
        create compact boundary message. 1 API call cost.
    """

    def __init__(self, max_tool_result_chars: int = 80_000) -> None:
        self._tracker = CompactionTracker()
        self._max_tool_result_chars = max_tool_result_chars

    def microcompact(
        self,
        messages: list[dict[str, Any]],
        turn_count: int,
    ) -> list[dict[str, Any]]:
        """Layer 2: Remove stale tool results before the last compact boundary.

        This is purely mechanical — no LLM needed.

        Strategy:
          1. Find the last COMPACT_BOUNDARY marker in messages
          2. Remove all tool_result messages before that marker
          3. Keep user/assistant messages for context
        """
        last_boundary_idx = -1
        for i in range(len(messages) - 1, -1, -1):
            content = str(messages[i].get("content", ""))
            if messages[i].get("role") == "system" and "[COMPACT" in content:
                last_boundary_idx = i
                break

        if last_boundary_idx < 0:
            return messages

        # Keep boundary message + everything after it
        compacted = messages[last_boundary_idx:]
        removed_count = len(messages) - len(compacted)
        if removed_count > 0:
            self._tracker.micro_compactions += 1
            logger.debug("Microcompact: removed %s messages before boundary", removed_count)

        return compacted

    def create_boundary_message(self, summary: str, turn_count: int) -> dict[str, Any]:
        """Create a compact boundary message with the LLM summary.

        Format:
          [COMPACT BOUNDARY — Turn {turn}]
          {summary}

        Messages before this boundary are archived; the summary preserves
        the essential context for the agent to continue working.
        """
        return {
            "role": "system",
            "content": (
                f"[COMPACT BOUNDARY — Turn {turn_count}]\n\n"
                f"Prior conversation summary:\n{summary}\n\n"
                "Continue from this point. Previous details are archived."
            ),
        }

    def record_compaction(
        self,
        message_index: int,
        summary: str,
        tokens_archived: int,
        turn_count: int,
    ) -> None:
        """Record a compaction event for tracking."""
        self._tracker.boundaries.append(
            CompactBoundary(
                message_index=message_index,
                summary=summary,
                tokens_archived=tokens_archived,
                turn_count=turn_count,
            )
        )
        self._tracker.total_tokens_freed += tokens_archived
        self._tracker.compaction_count += 1
        self._tracker.last_compact_at_turn = turn_count

    def should_compact(self, token_count: int, max_budget: int, threshold: float = 0.85) -> bool:
        """Check if auto-compact should be triggered.

        Returns True when token usage exceeds the threshold of max budget.
        """
        return token_count >= int(max_budget * threshold)

    @property
    def compaction_count(self) -> int:
        return self._tracker.compaction_count

    @property
    def total_tokens_freed(self) -> int:
        return self._tracker.total_tokens_freed

    @property
    def micro_compactions(self) -> int:
        return self._tracker.micro_compactions
