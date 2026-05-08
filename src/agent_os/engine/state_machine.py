"""Stop-Reason State Machine (Pattern #2).

Derives the needsFollowUp decision from actual content rather than
trusting the LLM API's stop_reason field.

Pattern #2 rationale:
  The code comment from Claude Code query.ts:557-559 states:
  "stop_reason === 'tool_use' is unreliable — it's not always set correctly."

  Instead of relying on metadata, we observe the actual response content:
  if any tool_use block appears in the stream, the loop MUST continue.
  If no tool_use blocks appear, the agent has finished processing.

General principle: derive control-flow decisions from content, not metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class TransitionReason(Enum):
    """Documented reasons why the loop continues to the next turn."""

    NEXT_TURN = auto()  # Normal — tool results ready for next iteration
    REACTIVE_COMPACT_RETRY = auto()  # Retry after emergency compact
    MAX_TOKENS_RECOVERY = auto()  # Retry after hitting output token limit
    MAX_TOKENS_ESCALATE = auto()  # Retry with larger token budget
    COLLAPSE_DRAIN_RETRY = auto()  # Retry after context collapse
    TOKEN_BUDGET_CONTINUATION = auto()  # Auto-continue while budget remains


@dataclass
class LoopState:
    """Immutable-ish state record for each query loop iteration.

    This is a simplified view — the full production state in Claude Code
    includes 20+ fields covering messages, tool contexts, compaction
    tracking, recovery counters, and budget management.
    """

    turn_count: int = 0
    needs_follow_up: bool = True
    transition_reason: str = "initial"
    retry_count: int = 0
    has_atempted_reactive_compact: bool = False
    recovery_attempted: bool = False
    tool_use_detected: bool = False
    assistant_message_received: bool = False

    # Derived fields (Pattern #2)
    stop_reason_raw: str | None = None  # API's stop_reason — unreliable
    needs_follow_up_derived: bool = True  # Our derived decision


class StopReasonStateMachine:
    """Implements Pattern #2: derive loop continuation from content.

    The core insight: the LLM API's stop_reason field is not trustworthy.
    Some providers set it incorrectly, some don't set it at all. Instead,
    we observe the actual streamed content blocks.

    Flow:
      1. Stream chunks arrive from API
      2. Each chunk is inspected for tool_use blocks
      3. If ANY tool_use block is detected → needs_follow_up = True
      4. If NO tool_use blocks in entire response → loop terminates

    This is a "derived flag" pattern: the truth comes from what we observe,
    not from what the API tells us.
    """

    def __init__(self) -> None:
        self._tool_use_detected: bool = False
        self._assistant_text_seen: bool = False
        self._raw_stop_reason: str | None = None

    def feed_chunk(self, chunk: dict[str, Any]) -> None:
        """Process a streaming chunk from the LLM API.

        Called for each chunk during Phase 2 (Stream API Call).
        """
        if self._detect_tool_use(chunk):
            self._tool_use_detected = True

        if self._has_text_content(chunk):
            self._assistant_text_seen = True

        # Capture raw stop_reason for debugging/logging
        self._raw_stop_reason = chunk.get("stop_reason", self._raw_stop_reason)

    def feed_response(self, response: Any) -> None:
        """Process a complete (non-streaming) LLM response.

        Called once after Phase 2 for non-streaming models.
        """
        if self._detect_tool_use(response):
            self._tool_use_detected = True

        if self._has_text_content(response):
            self._assistant_text_seen = True

        self._raw_stop_reason = getattr(response, "stop_reason", None)

    def derive_needs_follow_up(self) -> bool:
        """Return the derived decision (Pattern #2).

        True if the loop should continue (tool calls pending),
        False if the agent is done processing.
        """
        return self._tool_use_detected

    def build_tracker(self) -> dict[str, Any]:
        """Serialize tracking fields for the LoopState.

        Returns a dict that can be unpacked into LoopState.__init__.
        """
        return {
            "needs_follow_up": self._tool_use_detected,
            "needs_follow_up_derived": self._tool_use_detected,
            "stop_reason_raw": self._raw_stop_reason,
            "tool_use_detected": self._tool_use_detected,
        }

    def reset(self) -> None:
        """Reset for the next iteration."""
        self._tool_use_detected = False
        self._assistant_text_seen = False
        self._raw_stop_reason = None

    # --- Internal detectors ---

    def _detect_tool_use(self, chunk_or_msg: Any) -> bool:
        """Check if a chunk/message contains tool_use blocks."""
        if isinstance(chunk_or_msg, dict):
            tool_calls = chunk_or_msg.get("tool_calls", [])
            return bool(tool_calls)
        if hasattr(chunk_or_msg, "tool_calls"):
            return bool(chunk_or_msg.tool_calls)
        return False

    def _has_text_content(self, chunk_or_msg: Any) -> bool:
        """Check if a chunk/message contains text content."""
        if isinstance(chunk_or_msg, dict):
            return bool(chunk_or_msg.get("content"))
        if hasattr(chunk_or_msg, "content"):
            return bool(chunk_or_msg.content)
        return False
