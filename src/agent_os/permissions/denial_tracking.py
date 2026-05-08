"""Denial Tracking — Anti Permission-Fatigue (Pipeline 6, Layer 6).

Tracks user denials to prevent "permission fatigue" — the agent asking
the same question repeatedly until the user gets tired and approves.

From Claude Code's denial tracking:
  - 3 consecutive denials for the same pattern → auto-deny future requests
  - 20 total denials in a session → fallback to human-only decisions
  - Pattern matching: similar commands that share the same base command
    and dangerous patterns are grouped together
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DenialRecord:
    """A record of a denied command."""

    command_hash: str
    base_command: str
    category: str  # read-only, network, file-mutation, destructive
    count: int = 1
    consecutives: int = 1
    last_denied_at: int = 0


class DenialTracker:
    """Tracks command denials to prevent permission fatigue.

    Two thresholds:
      - 3 consecutive denials of the same pattern → auto-deny
      - 20 total denials → fallback to human-only decisions
    """

    def __init__(
        self,
        max_consecutive: int = 3,
        max_total: int = 20,
    ) -> None:
        self._max_consecutive = max_consecutive
        self._max_total = max_total
        self._denials: dict[str, DenialRecord] = {}
        self._total_denials: int = 0
        self._last_command: str = ""

    def record_denial(self, command: str) -> bool:
        """Record a user denial. Returns True if auto-deny should be applied.

        Args:
            command: The shell command that was denied.

        Returns:
            True if future requests of this pattern should be auto-denied.
        """
        base_cmd = self._extract_base_command(command)
        pattern_key = self._make_pattern_key(command)

        self._total_denials += 1

        # Check consecutive with last denied command
        is_consecutive = self._last_command == pattern_key
        self._last_command = pattern_key

        if pattern_key not in self._denials:
            self._denials[pattern_key] = DenialRecord(
                command_hash=pattern_key,
                base_command=base_cmd,
                category="unknown",
                consecutives=1,
            )
        else:
            record = self._denials[pattern_key]
            record.count += 1
            if is_consecutive:
                record.consecutives += 1
            else:
                record.consecutives = 1

        record = self._denials[pattern_key]

        # Threshold 1: 3 consecutive denials of same pattern
        if record.consecutives >= self._max_consecutive:
            return True

        # Threshold 2: 20 total denials across session
        if self._total_denials >= self._max_total:
            return True

        return False

    def should_auto_deny(self, command: str) -> bool:
        """Check if a command should be auto-denied based on history.

        Called BEFORE showing permission dialog to user.
        """
        pattern_key = self._make_pattern_key(command)
        if pattern_key in self._denials:
            record = self._denials[pattern_key]
            if record.consecutives >= self._max_consecutive:
                return True

        if self._total_denials >= self._max_total:
            return True

        return False

    def reset(self) -> None:
        """Reset denial tracking for a new session."""
        self._denials = {}
        self._total_denials = 0
        self._last_command = ""

    @property
    def total_denials(self) -> int:
        return self._total_denials

    @property
    def unique_patterns_denied(self) -> int:
        return len(self._denials)

    # --- Internal helpers ---

    @staticmethod
    def _extract_base_command(command: str) -> str:
        """Extract the base command (without arguments)."""
        return command.strip().split()[0].lower() if command.strip() else ""

    @staticmethod
    def _make_pattern_key(command: str) -> str:
        """Create a hashable pattern key that groups similar commands.

        Strips arguments but preserves flags, and hashes similar commands
        to the same key.
        """
        # Normalize: lowercase, strip extra whitespace
        normalized = " ".join(command.strip().lower().split())

        # Group similar commands by base + flags
        # E.g., "rm -rf /tmp/foo" and "rm -rf /tmp/bar" share the same key
        parts = normalized.split()
        if len(parts) <= 1:
            return normalized

        base = parts[0]
        flags = [p for p in parts[1:] if p.startswith("-")]
        key_parts = [base] + sorted(flags)

        return " ".join(key_parts)
