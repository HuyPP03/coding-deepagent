"""Dangerous Pattern Detector (Pipeline 6, Layer 4).

Blocks dangerous command patterns that could compromise the system,
even if they match allow rules. This is the final safety net.

From Claude Code's dangerousPatterns.ts: blocks patterns like:
  - curl | bash (remote code execution)
  - rm -rf / (delete root)
  - eval injection
  - heredoc injection
  - writing to system directories
  - chmod 777 on critical paths
"""

from __future__ import annotations

import re
from typing import ClassVar


class DangerousPatternDetector:
    """Detects dangerous patterns in shell commands.

    These patterns are always blocked, regardless of allow rules.
    They represent actions that are almost certainly malicious or
    would cause catastrophic damage.
    """

    DANGEROUS_PATTERNS: ClassVar[list[tuple[str, str]]] = [
        # Remote code execution via pipe to shell
        (r"curl\s+\S+\s*\|\s*(sh|bash|zsh)", "curl piped to shell (remote code execution)"),
        (r"wget\s+\S+\s*-O\s*-?\s*\|\s*(sh|bash|zsh)", "wget piped to shell"),
        (r"fetch\s+\S+\s*\|\s*(sh|bash)", "fetch piped to shell"),
        # Destructive filesystem operations
        (r"rm\s+-rf\s+(/|~|/home|/etc|/var|/usr|/bin|/sbin|/opt|/root)", "rm -rf on system directory"),
        (r"rm\s+-r[^f]*f\S*\s+(/|~|/home|/etc)", "rm -rf on system path"),
        # Filesystem destruction
        (r"mkfs\b", "filesystem formatting"),
        (r">\s*/dev/sd[a-z](\d)*", "writing to raw disk device"),
        (r"dd\s+if=/dev/(zero|random|urandom)\s+of=/dev/sd[a-z]", "dd overwriting disk"),
        # System-level commands
        (r"\bshutdown\s+(-h|now)", "system shutdown"),
        (r"\breboot\b", "system reboot"),
        (r"\bhalt\b", "system halt"),
        # Privilege escalation
        (r"sudo\s+su\b", "sudo to root shell"),
        (r"echo\s+\S+\s*>\s*/etc/(passwd|shadow|sudoers|hosts)", "writing to critical system files"),
        # Dangerous network commands
        (r"nc\s+-[lL]\s+\d+\s+-[eE]\s+\S+", "netcat backdoor listener"),
        (r"bash\s+-[iI]\s*>[^/]*/dev/tcp/", "reverse shell"),
        # Kernel module loading
        (r"insmod\b", "kernel module insertion"),
        (r"modprobe\b", "kernel module probe"),
        # Eval / exec injection
        (r"\beval\s+", "eval execution"),
        (r"\bexec\s+\S+", "exec replacement"),
        # Fork bombs
        (r":[(){]\s*:\|[:" "]", "fork bomb pattern"),
        (r"\(\)\s*\{\s*\|", "fork bomb pattern 2"),
        # Chmod on system paths
        (r"chmod\s+(-R\s+)?777\s+(/|/etc|/var|/usr|/home)", "world-writable on system path"),
        # Dangerous git operations
        (r"git\s+push\s+--force\s+origin\s+(main|master)", "force push to main/master"),
        (r"git\s+reset\s+--hard\s+HEAD~\d+", "hard reset multiple commits"),
        # SQL injection attempts
        (r"';\s*DROP\s+TABLE", "SQL DROP TABLE injection"),
        (r"';\s*DELETE\s+FROM", "SQL DELETE injection"),
        # Environment wipe
        (r"export\s+PATH=(/tmp|\.)", "PATH poisoned to /tmp"),
        (r"unset\s+(PATH|HOME|USER|SHELL)", "unset critical environment"),
        # Writing to /tmp with execution
        (r"echo\s+\S+\s*>\s*/tmp/\S+\s*&&\s*(sh|bash|\./)/tmp/", "write and execute in /tmp"),
    ]

    @classmethod
    def detect(cls, command: str) -> list[str]:
        """Inspect a command for dangerous patterns.

        Returns list of matched dangerous pattern descriptions.
        Empty list means no dangerous patterns detected.
        """
        dangerous: list[str] = []
        command_normalized = command.strip()

        for pattern, description in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, command_normalized, re.IGNORECASE):
                dangerous.append(description)

        # Additional checks
        if cls._has_heredoc_injection(command_normalized):
            dangerous.append("Heredoc injection detected")

        if cls._has_path_traversal(command_normalized):
            dangerous.append("Path traversal detected (../../../)")

        return dangerous

    @staticmethod
    def _has_heredoc_injection(command: str) -> bool:
        """Detect heredoc-based injection attacks.

        Example: command <<EOF\n$(malicious_command)\nEOF
        """
        heredoc_pattern = r"<<\s*['\"]?(\w+)['\"]?\b"
        return bool(re.search(heredoc_pattern, command))

    @staticmethod
    def _has_path_traversal(command: str) -> bool:
        """Detect path traversal attempts."""
        return "../" in command and any(
            pattern in command for pattern in ["/etc/", "/var/", "/root/", "/home/", "/proc/", "/sys/"]
        )
