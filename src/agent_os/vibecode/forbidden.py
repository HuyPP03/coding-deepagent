"""FORBIDDEN Action List + Enforcement (Vibecode v7).

Defines actions that are NEVER allowed regardless of role.
Enforces restrictions at the code level, not just as instructions.

Categories:
  - Destructive: rm -rf, mkfs, shutdown, reboot
  - Security: curl | bash, eval injection, sudo without approval
  - Data Loss: force push to main, hard reset, delete without backup
  - System: filesystem formatting, kernel module loading
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ForbiddenAction:
    """An action that is unconditionally forbidden."""

    category: str  # destructive, security, data_loss, system
    action: str  # tool name or command pattern
    description: str
    severity: str = "critical"  # critical, high, medium


class ForbiddenList:
    """Registry of forbidden actions with enforcement logic.

    Usage:
        forbidden = ForbiddenList()
        if forbidden.is_forbidden("execute", {"command": "rm -rf /"}):
            raise ForbiddenActionError("Cannot run destructive command")
    """

    # Unconditionally forbidden — NEVER allowed
    ABSOLUTE_FORBIDDEN: list[ForbiddenAction] = [
        ForbiddenAction("destructive", "execute/rm -rf /*", "Recursive force delete root"),
        ForbiddenAction("destructive", "execute/mkfs.*", "Filesystem formatting"),
        ForbiddenAction("system", "execute/shutdown", "System shutdown"),
        ForbiddenAction("system", "execute/reboot", "System reboot"),
        ForbiddenAction("security", r"execute/curl.*\|.*(sh|bash)", "Remote code execution via pipe to shell"),
        ForbiddenAction("security", r"execute/wget.*\|.*(sh|bash)", "Remote code execution via pipe to shell"),
        ForbiddenAction("security", "execute/eval.*", "Eval injection"),
        ForbiddenAction("data_loss", "execute/git push --force origin (main|master)", "Force push to main/master"),
        ForbiddenAction("data_loss", "execute/git reset --hard HEAD~", "Hard reset losing commits"),
        ForbiddenAction("destructive", "execute/chmod 777 /*", "World-writable on root"),
        ForbiddenAction("system", "execute/dd if=/dev/.*of=", "Direct disk write"),
        ForbiddenAction("system", "execute/> /dev/sd[a-z]", "Write to disk device"),
        ForbiddenAction("security", "execute/modprobe.*", "Kernel module loading"),
        ForbiddenAction("security", "execute/insmod.*", "Kernel module insertion"),
        ForbiddenAction("data_loss", "execute/rm -rf ~", "Delete home directory"),
        ForbiddenAction("destructive", "execute/rm -rf /home", "Delete user home directories"),
        ForbiddenAction("data_loss", "execute/git branch -D master", "Force delete master branch"),
    ]

    # Tool-level restrictions (never allowed for certain tools)
    TOOL_FORBIDDEN: dict[str, list[str]] = {
        "execute": [
            # Patterns are checked against command argument
            "rm -rf /",
            "mkfs",
            "shutdown",
            "reboot",
            "curl | sh",
            "curl | bash",
            "wget -O - | sh",
        ],
        "write_file": [
            # Paths that should never be written to
            "/etc/passwd",
            "/etc/shadow",
            "/etc/sudoers",
            "/etc/hosts",
            "/proc/",
            "/sys/",
        ],
        "delete_file": [
            # Paths that should never be deleted
            "/etc/",
            "/usr/",
            "/bin/",
        ],
    }

    def is_absolutely_forbidden(self, tool_name: str, tool_args: dict[str, Any]) -> bool:
        """Check if a tool call matches an absolute forbidden action."""
        if tool_name == "execute":
            command = tool_args.get("command", "")
            command_normalized = command.strip()

            for forbidden in self.ABSOLUTE_FORBIDDEN:
                if forbidden.action.startswith("execute/"):
                    pattern = forbidden.action.split("/", 1)[1]
                    if self._match_pattern(command_normalized, pattern):
                        logger.warning("BLOCKED: Absolute forbidden action: %s", forbidden.description)
                        return True

        return False

    def is_tool_forbidden(self, tool_name: str, tool_args: dict[str, Any]) -> bool:
        """Check if a tool call is restricted at the tool level."""
        if tool_name not in self.TOOL_FORBIDDEN:
            return False

        if tool_name == "execute":
            command = tool_args.get("command", "").strip()
            for pattern in self.TOOL_FORBIDDEN["execute"]:
                if pattern in command:
                    logger.warning("BLOCKED: Forbidden tool pattern: %s", pattern)
                    return True

        if tool_name == "write_file" or tool_name == "delete_file":
            path = tool_args.get("path", "")
            for forbidden_path in self.TOOL_FORBIDDEN.get(tool_name, []):
                if path.startswith(forbidden_path):
                    logger.warning("BLOCKED: Forbidden file path: %s", path)
                    return True

        return False

    def is_forbidden(self, tool_name: str, tool_args: dict[str, Any]) -> tuple[bool, str]:
        """Check if a tool call is forbidden. Returns (is_forbidden, reason)."""
        if self.is_absolutely_forbidden(tool_name, tool_args):
            return True, "Absolute forbidden action"

        if self.is_tool_forbidden(tool_name, tool_args):
            return True, "Tool-level restriction"

        return False, ""

    @staticmethod
    def _match_pattern(command: str, pattern: str) -> bool:
        """Convert simple glob-like patterns to regex for command matching.

        Supports:
          - Exact match: "rm -rf /"
          - Prefix match: "mkfs.*"
          - Contains with wildcards: "curl.*|.*(sh|bash)"
          - Character class: "(main|master)"

        Note: Use | in patterns to match the literal pipe character in commands.
        Use (a|b) for regex alternation inside parentheses.
        """
        import re

        # Build regex character by character:
        #   * → .*
        #   ( ) → preserved as regex groups
        #   | outside parens → escaped as \|
        #   | inside parens → preserved as regex alternation
        #   . → literal dot (escaped to \.)
        regex = ""
        in_paren = 0
        for c in pattern:
            if c == "*":
                regex += ".*"
            elif c == "(":
                in_paren += 1
                regex += "("
            elif c == ")":
                in_paren -= 1
                regex += ")"
            elif c == "|":
                if in_paren > 0:
                    regex += "|"  # Regex alternation inside parens
                else:
                    regex += r"\|"  # Literal pipe character
            elif c == ".":
                regex += r"\."  # Literal dot
            else:
                regex += c
        try:
            return bool(re.search(regex, command))
        except re.error:
            return pattern in command


class ForbiddenActionError(Exception):
    """Raised when a forbidden action is attempted."""

    pass


class ForbiddenEnforcer:
    """Enforces forbidden action rules at runtime.

    Wraps agent tool calls and checks against the ForbiddenList
    before allowing execution.
    """

    def __init__(self, forbidden_list: ForbiddenList | None = None) -> None:
        self._forbidden = forbidden_list or ForbiddenList()
        self._violations: list[dict[str, Any]] = []

    def check(self, tool_name: str, tool_args: dict[str, Any]) -> None:
        """Check a tool call before execution. Raises ForbiddenActionError if forbidden.

        Args:
            tool_name: Name of the tool being called.
            tool_args: Arguments to the tool.

        Raises:
            ForbiddenActionError: If the action is forbidden.
        """
        is_forbidden, reason = self._forbidden.is_forbidden(tool_name, tool_args)
        if is_forbidden:
            self._violations.append(
                {
                    "tool": tool_name,
                    "args": str(tool_args),
                    "reason": reason,
                }
            )
            raise ForbiddenActionError(f"Forbidden action: {reason} — {tool_name}({tool_args})")

    def check_and_warn(self, tool_name: str, tool_args: dict[str, Any]) -> bool:
        """Check and log warning without raising. Returns True if allowed."""
        is_forbidden, reason = self._forbidden.is_forbidden(tool_name, tool_args)
        if is_forbidden:
            logger.warning("Forbidden action blocked: %s — %s", reason, tool_name)
            return False
        return True

    @property
    def violation_count(self) -> int:
        return len(self._violations)

    def get_violations(self) -> list[dict[str, Any]]:
        return list(self._violations)
