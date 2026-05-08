"""Shell Rule Engine — Pattern Matching for Allow/Deny Rules (Pipeline 6, Layer 3).

Matches shell commands against user-defined allow and deny rules.
Supports exact match, prefix match, and glob pattern matching.

From Claude Code's shellRuleMatching.ts: rules can be exact commands,
prefix patterns, or wildcard patterns.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass


@dataclass
class ShellRule:
    """A single allow or deny rule for shell commands."""

    action: str  # "allow" or "deny"
    pattern: str
    pattern_type: str = "exact"  # exact, prefix, glob, regex
    description: str = ""

    def matches(self, command: str) -> bool:
        """Check if a command matches this rule."""
        normalized = command.strip()

        if self.pattern_type == "exact":
            return normalized == self.pattern

        elif self.pattern_type == "prefix":
            return normalized.startswith(self.pattern)

        elif self.pattern_type == "glob":
            return fnmatch.fnmatch(normalized, self.pattern)

        elif self.pattern_type == "regex":
            try:
                return bool(re.fullmatch(self.pattern, normalized))
            except re.error:
                return False

        return False


@dataclass
class RuleMatch:
    """Result of matching a command against rules."""

    matched: bool = False
    action: str = "allow"  # "allow" or "deny"
    rule: ShellRule | None = None
    reason: str = ""


class RuleEngine:
    """Shell rule matching engine.

    Rules are prioritized:
      1. Deny rules are checked first (safety-first)
      2. Exact matches take precedence over glob patterns
      3. User-defined rules override built-in ones
    """

    def __init__(self) -> None:
        self._builtin_deny_rules: list[ShellRule] = []
        self._load_builtin_rules()

    def _load_builtin_rules(self) -> None:
        """Load built-in safety rules."""
        self._builtin_deny_rules = [
            ShellRule(
                action="deny", pattern="rm -rf /*", pattern_type="glob", description="Block recursive root delete"
            ),
            ShellRule(action="deny", pattern="rm -rf /", pattern_type="prefix", description="Block root deletion"),
            ShellRule(
                action="deny", pattern="chmod 777 /*", pattern_type="glob", description="Block world-writable on root"
            ),
            ShellRule(
                action="deny",
                pattern="git push --force origin main",
                pattern_type="exact",
                description="Block force push to main",
            ),
            ShellRule(
                action="deny",
                pattern="git push --force origin master",
                pattern_type="exact",
                description="Block force push to master",
            ),
            ShellRule(
                action="deny",
                pattern="docker rm -f *",
                pattern_type="glob",
                description="Block force remove all containers",
            ),
        ]

    def parse_rules(self, rules_list: list[dict[str, str]]) -> list[ShellRule]:
        """Parse user-defined rules from dict format.

        Expects: [{"allow": "npm test"}, {"deny": "rm *"}]
        """
        parsed: list[ShellRule] = []
        for rule_dict in rules_list:
            for action, pattern in rule_dict.items():
                if action in ("allow", "deny"):
                    rule = ShellRule(action=action, pattern=pattern)
                    # Auto-detect pattern type
                    if "*" in pattern or "?" in pattern:
                        rule.pattern_type = "glob"
                    elif pattern.endswith("*"):
                        rule.pattern_type = "prefix"
                        rule.pattern = pattern.rstrip("*")
                    else:
                        rule.pattern_type = "exact"
                    parsed.append(rule)
        return parsed

    def matches_deny(self, command: str, user_rules: list[dict[str, str]]) -> bool:
        """Check if a command matches any deny rule.

        Returns True if the command should be denied.
        """
        user_parsed = self.parse_rules(user_rules)

        # Check built-in deny rules first
        for rule in self._builtin_deny_rules:
            if rule.matches(command):
                return True

        # Then check user deny rules
        for rule in user_parsed:
            if rule.action == "deny" and rule.matches(command):
                return True

        return False

    def matches_allow(self, command: str, user_rules: list[dict[str, str]]) -> bool:
        """Check if a command matches any allow rule.

        Returns True if the command is explicitly allowed.
        """
        user_parsed = self.parse_rules(user_rules)

        for rule in user_parsed:
            if rule.action == "allow" and rule.matches(command):
                return True

        return False

    def find_matching_rule(self, command: str, user_rules: list[dict[str, str]]) -> RuleMatch:
        """Find the first matching rule for a command.

        Returns RuleMatch with the action and rule.
        """
        user_parsed = self.parse_rules(user_rules)

        # Check deny first (safety-first)
        for rule in self._builtin_deny_rules + user_parsed:
            if rule.action == "deny" and rule.matches(command):
                return RuleMatch(matched=True, action="deny", rule=rule, reason=f"Matched deny rule: {rule.pattern}")

        # Check allow
        for rule in user_parsed:
            if rule.action == "allow" and rule.matches(command):
                return RuleMatch(matched=True, action="allow", rule=rule, reason=f"Matched allow rule: {rule.pattern}")

        return RuleMatch()
