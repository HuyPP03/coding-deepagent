"""Skill dataclass — parse SKILL.md frontmatter and content.

Each skill is defined by a SKILL.md file with YAML frontmatter:
---
name: skill-name
description: What this skill does and when to activate
allowed-tools: tool1, tool2
---

Followed by markdown instructions for the agent.

The Skill dataclass parses and validates this format.
Pattern #11-13: Progressive disclosure is handled by deepagents SDK:
  1. On startup: read frontmatter descriptions of all SKILL.md files
  2. On prompt: agent checks if any description matches the task
  3. On match: agent reads the full SKILL.md file
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Skill:
    """Parsed representation of a SKILL.md file.

    The YAML frontmatter provides metadata for matching and activation.
    The markdown body contains the actual instructions for the agent.
    """

    name: str = ""
    description: str = ""
    path: str = ""  # Path to the SKILL.md file
    skill_dir: str = ""  # Directory containing the skill
    license_info: str = ""
    compatibility: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    allowed_tools: list[str] = field(default_factory=list)
    body: str = ""  # Markdown instructions (without frontmatter)

    def to_prompt(self, include_body: bool = True) -> str:
        """Format the skill for inclusion in the agent's prompt.

        Progressive disclosure: include_body controls whether the
        full SKILL.md body is included or just the description.
        """
        parts = [f"## Skill: {self.name}\n"]
        parts.append(f"Description: {self.description}")

        if self.allowed_tools:
            parts.append(f"Allowed tools: {', '.join(self.allowed_tools)}")

        if include_body and self.body:
            parts.append(f"\n### Instructions\n{self.body}")

        return "\n".join(parts)

    def matches_query(self, query: str) -> bool:
        """Check if the skill's description matches a user query.

        Simple keyword matching for skill activation.
        In production, this would use embedding-based semantic matching.
        """
        query_lower = query.lower()
        desc_lower = self.description.lower()
        name_lower = self.name.lower()

        # Check keywords from name
        name_parts = name_lower.replace("-", " ").split()
        for part in name_parts:
            if part and part in query_lower:
                return True

        # Check description for keyword overlap
        desc_words = set(desc_lower.split())
        query_words = set(query_lower.split())
        overlap = desc_words & query_words
        if len(overlap) >= 2:
            return True

        return False

    @classmethod
    def from_file(cls, file_path: str | Path) -> Skill | None:
        """Parse a SKILL.md file into a Skill object.

        Args:
            file_path: Path to the SKILL.md file.

        Returns:
            Skill object or None if parsing fails.
        """
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            return None

        try:
            content = path.read_text(encoding="utf-8")
            frontmatter, body = cls._parse_frontmatter(content)

            if not frontmatter:
                return None

            return cls(
                name=frontmatter.get("name", path.parent.name),
                description=frontmatter.get("description", ""),
                path=str(path),
                skill_dir=str(path.parent),
                license_info=frontmatter.get("license", ""),
                compatibility=frontmatter.get("compatibility", ""),
                metadata=frontmatter.get("metadata", {}),
                allowed_tools=cls._parse_allowed_tools(frontmatter.get("allowed-tools", "")),
                body=body,
            )
        except Exception:
            return None

    @classmethod
    def from_directory(cls, skill_dir: str | Path) -> Skill | None:
        """Parse a skill from a directory containing SKILL.md."""
        dir_path = Path(skill_dir)
        skill_md = dir_path / "SKILL.md"

        if not skill_md.exists():
            # Try .md extension variants
            for alternative in ["skill.md", "README.md"]:
                alt_path = dir_path / alternative
                if alt_path.exists():
                    skill_md = alt_path
                    break
            else:
                return None

        return cls.from_file(skill_md)

    @staticmethod
    def _parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
        """Parse YAML frontmatter from markdown content.

        Returns (frontmatter_dict, body_without_frontmatter).
        """
        # Match --- ... --- at the start of the file
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
        if not match:
            return {}, content

        try:
            frontmatter = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            return {}, content

        body = content[match.end() :].strip()
        return frontmatter, body

    @staticmethod
    def _parse_allowed_tools(tools_spec: str | list[str]) -> list[str]:
        """Parse allowed-tools from frontmatter.

        Supports comma-separated string or list format.
        """
        if isinstance(tools_spec, list):
            return [t.strip() for t in tools_spec if t.strip()]
        if isinstance(tools_spec, str):
            return [t.strip() for t in tools_spec.split(",") if t.strip()]
        return []
