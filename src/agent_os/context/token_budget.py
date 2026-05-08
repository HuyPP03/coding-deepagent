"""Token Budget Management.

Tracks and manages the token budget for each agent session.
Ensures the agent stays within the model's context window limits
by monitoring token usage and triggering compaction when needed.

Pattern #9 component: Prerequisite for the 5-layer context defense.
All defense layers use the token budget to decide when to escalate.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class TokenBudget:
    """Tracks token consumption for a single agent session."""

    max_budget: int = 180_000
    used: int = 0
    compaction_count: int = 0
    tokens_freed_by_compaction: int = 0

    @property
    def remaining(self) -> int:
        return max(0, self.max_budget - self.used)

    @property
    def usage_ratio(self) -> float:
        return self.used / self.max_budget if self.max_budget > 0 else 1.0

    @property
    def is_critical(self) -> bool:
        """True when usage exceeds 85% of budget."""
        return self.usage_ratio >= 0.85

    @property
    def is_emergency(self) -> bool:
        """True when usage exceeds 98% of budget."""
        return self.usage_ratio >= 0.98


class TokenBudgetTracker:
    """Manages token budget across a session.

    Provides:
      - Token counting (estimated via char count)
      - Budget threshold alerts (85%, 98%)
      - Compaction integration (freed tokens update remaining)
      - Session statistics
    """

    CHARS_PER_TOKEN = 4  # Rough estimate for English text

    def __init__(self, max_budget: int = 180_000) -> None:
        self._budget = TokenBudget(max_budget=max_budget)
        self._cumulative_tokens_processed: int = 0
        self._token_counts: list[int] = []  # Per-turn tracking

    def count_messages(self, messages: list[dict[str, Any]]) -> int:
        """Count estimated tokens in a list of messages.

        Uses char/4 heuristic — accurate enough for budget tracking.
        """
        total = 0
        for msg in messages:
            total += len(str(msg.get("content", ""))) // self.CHARS_PER_TOKEN
            # Add overhead for message structure (~4 tokens per message)
            total += 4
        return total

    def record_turn(self, token_count: int) -> None:
        """Record token count for the current turn."""
        self._budget.used += token_count
        self._cumulative_tokens_processed += token_count
        self._token_counts.append(token_count)

        if self._budget.is_critical:
            logger.warning(
                "Token budget critical: %s/%s (%.1f%%)",
                self._budget.used,
                self._budget.max_budget,
                self._budget.usage_ratio * 100,
            )

        if self._budget.is_emergency:
            logger.error(
                "Token budget emergency: %s/%s (%.1f%%)",
                self._budget.used,
                self._budget.max_budget,
                self._budget.usage_ratio * 100,
            )

    def record_compaction(self, tokens_freed: int) -> None:
        """Update budget after compaction freed tokens."""
        self._budget.tokens_freed_by_compaction += tokens_freed
        self._budget.compaction_count += 1
        # Compaction creates a compact boundary, reducing used budget
        self._budget.used = max(0, self._budget.used - tokens_freed)

    def should_compact(self, threshold: float = 0.85) -> bool:
        """Check if auto-compact should be triggered."""
        return self._budget.usage_ratio >= threshold

    def should_emergency_compact(self) -> bool:
        """Check if emergency compact is needed."""
        return self._budget.is_emergency

    @property
    def remaining(self) -> int:
        return self._budget.remaining

    @property
    def usage_ratio(self) -> float:
        return self._budget.usage_ratio

    @property
    def budget(self) -> TokenBudget:
        return self._budget

    def reset(self) -> None:
        """Reset for a new session."""
        self._budget = TokenBudget(max_budget=self._budget.max_budget)
        self._cumulative_tokens_processed = 0
        self._token_counts = []
