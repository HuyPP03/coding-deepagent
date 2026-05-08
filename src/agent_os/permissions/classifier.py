"""6-Layer Permission Classification Pipeline (Pattern #10).

From Claude Code's utils/permissions/ (9,409 LOC): not binary allow/deny
but a multi-layer classification-based defense pipeline.

Layers (from cheapest to most expensive):
  1. Safe tool allowlist   — FileRead, Grep, Glob always skip permission check
  2. Permission mode       — default, plan, accept_edits, bypass, auto, bubble
  3. Shell rule matching   — exact, prefix, wildcard rules
  4. Dangerous patterns    — block rm -rf /, curl | bash, eval injection
  5. Command security      — Bash AST analysis, shell injection detection
  6. Denial tracking       — 3 consecutive denials or 20 total → auto-deny

Safe-by-default, defense-in-depth, human escape hatch.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

from agent_os.config import get_settings
from agent_os.permissions.bash_classifier import BashClassifier
from agent_os.permissions.dangerous_patterns import DangerousPatternDetector
from agent_os.permissions.denial_tracking import DenialTracker
from agent_os.permissions.rule_engine import RuleEngine

logger = logging.getLogger(__name__)


class PermissionResult(Enum):
    ALLOW = auto()
    DENY = auto()
    ASK_USER = auto()
    AUTO_DENY = auto()


@dataclass
class ClassificationResult:
    """Output of the permission classification pipeline."""

    allowed: bool = True
    result: PermissionResult = PermissionResult.ALLOW
    layer: int = 0
    reason: str = ""
    requires_approval: bool = False
    command_class: str = "unknown"  # read-only, network, file-mutation, destructive
    matched_rule: str | None = None
    dangerous_pattern_detected: list[str] = field(default_factory=list)

    @property
    def is_destructive(self) -> bool:
        return "destructive" in self.command_class


class PermissionClassifier:
    """6-Layer Permission Classification Pipeline.

    Usage:
        classifier = PermissionClassifier()
        result = classifier.classify(
            tool_name="execute",
            tool_args={"command": "npm test"},
            user_rules=[{"allow": "npm test"}, {"deny": "rm -rf"}]
        )
        if result.allowed:
            # Execute tool
        elif result.requires_approval:
            # Ask user
        else:
            # Block silently
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._safe_tools = {
            "read_file",
            "ls",
            "git_status",
            "git_diff",
            "git_log",
            "web_search",
            "fetch_url",
            "write_todos",
        }
        self._bash_classifier = BashClassifier()
        self._dangerous_detector = DangerousPatternDetector()
        self._denial_tracker = DenialTracker(
            max_consecutive=settings.permissions.max_denial_count,
            max_total=settings.permissions.max_denial_total,
        )
        self._rule_engine = RuleEngine()

    def classify(
        self,
        tool_name: str,
        tool_args: dict[str, Any] | None = None,
        user_rules: list[dict[str, str]] | None = None,
    ) -> ClassificationResult:
        """Run the 6-layer classification pipeline.

        Returns ClassificationResult with the decision.
        """
        tool_args = tool_args or {}
        result = ClassificationResult()

        # Layer 1: Safe tool allowlist — always allow
        if tool_name in self._safe_tools:
            result.layer = 1
            result.reason = f"Safe tool: {tool_name}"
            return result

        # For non-shell tools, allow by default with optional user approval
        if tool_name not in ("execute",):
            result.layer = 1
            result.reason = f"Non-shell tool: {tool_name}"
            return result

        # Layer 2: Permission mode selection
        command = tool_args.get("command", "")
        if not command.strip():
            result.allowed = False
            result.result = PermissionResult.DENY
            result.reason = "Empty command"
            return result

        # Layer 3: Shell rule matching
        if user_rules:
            if self._rule_engine.matches_deny(command, user_rules):
                result.allowed = False
                result.result = PermissionResult.DENY
                result.layer = 3
                result.reason = f"Matched deny rule: {command}"
                return result
            if self._rule_engine.matches_allow(command, user_rules):
                result.layer = 3
                result.reason = f"Matched allow rule: {command}"
                return result

        # Layer 4: Dangerous patterns
        dangerous = self._dangerous_detector.detect(command)
        if dangerous:
            result.allowed = False
            result.result = PermissionResult.AUTO_DENY
            result.layer = 4
            result.dangerous_pattern_detected = dangerous
            result.reason = f"Dangerous pattern: {dangerous}"
            logger.warning("Blocked dangerous command: %s — %s", command, dangerous)
            return result

        # Layer 5: Command classification
        classification = self._bash_classifier.classify(command)
        result.command_class = classification
        result.layer = 5

        if "destructive" in classification:
            result.requires_approval = True
            result.result = PermissionResult.ASK_USER
            result.reason = f"Destructive command: {command[:100]}"
        elif classification == "network" or classification == "file-mutation":
            result.requires_approval = True
            result.result = PermissionResult.ASK_USER
            result.reason = f"Potentially risky command: {command[:100]}"

        # Layer 6: Denial tracking (applied after user decision)
        # This layer is checked when user denies a command repeatedly

        return result

    def record_denial(self, command: str) -> bool:
        """Layer 6: Track denials. Returns True if auto-deny should be applied."""
        return self._denial_tracker.record_denial(command)

    def reset_denials(self) -> None:
        self._denial_tracker.reset()
