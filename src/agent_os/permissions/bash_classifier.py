"""Bash Command Classifier (Pipeline 6, Layer 5).

Classifies shell commands by semantics: read-only, network, file-mutation,
destructive. The category determines the permission level required.

From Claude Code's bashClassifier.ts + shellRuleMatching.ts: classification
is based on command name, flags, arguments, and target paths.

Examples:
  - "cat file.txt" → read-only
  - "curl https://api.example.com" → network
  - "npm install" → file-mutation
  - "rm -rf /" → destructive
  - "git push" → network (but may also be file-mutation)
"""

from __future__ import annotations

import re
from typing import ClassVar


class BashClassifier:
    """Classifies shell commands into semantic categories.

    Categories (ordered by risk, lowest first):
      - read-only:   No modifications, safe to run
      - network:     May contact external resources
      - file-mutation: Modifies files locally
      - destructive: Irreversible damage (rm, format, chmod dangerous)
      - unknown:     Cannot classify — treat as destructive
    """

    READ_ONLY_COMMANDS: ClassVar[set[str]] = {
        "cat",
        "head",
        "tail",
        "less",
        "more",
        "ls",
        "dir",
        "wc",
        "grep",
        "rg",
        "find",
        "which",
        "whereis",
        "type",
        "echo",
        "printf",
        "date",
        "pwd",
        "whoami",
        "id",
        "uname",
        "hostname",
        "env",
        "printenv",
        "history",
        "man",
        "help",
        "info",
        "whatis",
        "stat",
        "file",
        "du",
        "df",
        "git status",
        "git log",
        "git diff",
        "git show",
        "git branch",
        "git remote -v",
        "git stash list",
        "git tag",
        "python --version",
        "node --version",
        "npm --version",
        "pip list",
        "pip show",
        "npm list",
        "docker ps",
        "docker images",
        "docker info",
        "ps",
        "top",
        "htop",
        "uptime",
        "gcc --version",
        "make --version",
        "cmake --version",
    }

    NETWORK_COMMANDS: ClassVar[set[str]] = {
        "curl",
        "wget",
        "nc",
        "netcat",
        "telnet",
        "ssh",
        "scp",
        "git clone",
        "git pull",
        "git fetch",
        "git push",
        "git remote",
        "npm install",
        "pip install",
        "pip download",
        "docker pull",
        "docker push",
        "docker login",
        "ping",
        "traceroute",
        "nslookup",
        "dig",
        "rsync",
        "sftp",
        "ftp",
    }

    DESTRUCTIVE_PATTERNS: ClassVar[list[str]] = [
        r"rm\s+(-[^-]*r[^-]*|-rf|--recursive|--force)",  # rm -r, rm -rf, rm --force
        r"kill\s+-9",  # force kill
        r"chmod\s+777",  # world-writable
        r"chmod\s+-R\s+777",  # recursive world-writable
        r">\s*/dev/sd[a-z]",  # write to disk device
        r"mkfs\b",  # make filesystem
        r"dd\s+if=",  # disk duplicate
        r"shutdown",
        r"reboot",
        r"halt",  # system control
        r"format\s+\w:",  # format drive (Windows)
        r"del\s+/[fq]",  # delete with force (Windows)
        r">\s*/etc/",  # write to /etc
        r"sudo\s+.*rm\s",  # sudo rm
        r"git\s+push\s+--force",  # force push
        r"git\s+reset\s+--hard",  # hard reset
    ]

    @classmethod
    def classify(cls, command: str) -> str:
        """Classify a shell command into its semantic category.

        Returns one of: 'read-only', 'network', 'file-mutation',
        'destructive', or 'unknown'.
        """
        cmd_normalized = command.strip().lower()

        # Check pipe-to-shell FIRST (before network commands classify curl as "network")
        if re.search(r"\|\s*(sh|bash|zsh|eval|exec)", cmd_normalized):
            return "destructive"
        if re.search(r"\bcurl\b.*\|\s*(sh|bash)", cmd_normalized):
            return "destructive"

        # Check destructive patterns (highest priority)
        for pattern in cls.DESTRUCTIVE_PATTERNS:
            if re.search(pattern, cmd_normalized):
                return "destructive"

        # Extract base command (first word)
        base_command = command.strip().split()[0].lower() if command.strip() else ""

        # Check if the full command (with subcommand) matches network commands
        for net_cmd in cls.NETWORK_COMMANDS:
            if cmd_normalized.startswith(net_cmd.split()[0]) and " " in net_cmd:
                if net_cmd in cmd_normalized:
                    return "network"

        if base_command in {"curl", "wget", "ssh", "scp", "nc", "telnet", "ping", "rsync", "sftp", "ftp"}:
            # Check for pipe to shell FIRST
            if re.search(r"\|\s*(sh|bash|zsh|eval|exec)", cmd_normalized):
                return "destructive"
            return "network"

        # Check read-only commands
        for ro_cmd in cls.READ_ONLY_COMMANDS:
            if " " in ro_cmd:
                if cmd_normalized.startswith(ro_cmd):
                    return "read-only"
            elif base_command == ro_cmd:
                # Check flags for destructive modifiers
                if cls._has_destructive_flags(command):
                    return "destructive"
                return "read-only"

        # Check for pipe to shell / eval (re-check after file-mutation classification)
        if re.search(r"\|\s*(sh|bash|zsh|eval|exec)", cmd_normalized):
            return "destructive"
        if re.search(r"\bcurl\b.*\|\s*(sh|bash)", cmd_normalized):
            return "destructive"

        # Any command with sudo is elevated
        if base_command == "sudo":
            return "destructive"

        # Commands that modify filesystem
        mutation_commands = {
            "touch",
            "mkdir",
            "rmdir",
            "cp",
            "mv",
            "ln",
            "chmod",
            "chown",
            "tar",
            "zip",
            "unzip",
            "gzip",
            "npm",
            "pip",
            "yarn",
            "pnpm",
            "cargo",
            "git",
            "docker",
            "make",
            "cmake",
            "meson",
            "python",
            "python3",
            "node",
            "ruby",
            "perl",
        }
        if base_command in mutation_commands:
            return "file-mutation"

        # Default: unknown — treat with caution
        return "unknown"

    @staticmethod
    def _has_destructive_flags(command: str) -> bool:
        """Check if a command has flags that make it destructive."""
        destructive_flag_patterns = [
            r"\s+-[^-]*f[^-]*\b",  # -f flag (force)
            r"\s+--force\b",
            r"\s+--delete\b",
            r"\s+--remove\b",
        ]
        for pattern in destructive_flag_patterns:
            if re.search(pattern, command):
                return True
        return False
