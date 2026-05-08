"""Conditional Skill Activation — Pattern #11.

Skills declare `paths` frontmatter (gitignore-style patterns) in SKILL.md
and are auto-activated only when the agent touches files matching those patterns.

Pattern #11 rationale:
  - Skills can be large (thousands of tokens) — injecting all of them
    would waste context space
  - Instead, activate skills only when relevant files are touched
  - Uses progressive disclosure: description first, full body only when matched
  - Path matching via `ignore` library (gitignore-style patterns)

Activation criteria:
  1. Path matching: file paths match patterns declared in SKILL.md frontmatter
  2. Tool matching: agent uses a tool the skill needs
  3. Keyword matching: user query contains keywords from skill description
"""

from __future__ import annotations

import logging

from agent_os.skills.base import Skill

logger = logging.getLogger(__name__)


class SkillActivator:
    """Determines which skills to activate based on current context.

    Supports three activation modes:
      - By file path: skill declares `paths` frontmatter with gitignore-style patterns
      - By tool usage: skill needs specific tools, activate when agent uses them
      - By user query: user's message matches skill description keywords
    """

    def __init__(self) -> None:
        self._activated: set[str] = set()  # Currently active skill names
        self._activation_count: dict[str, int] = {}  # Track how many times each skill activated

    def activate(
        self,
        skills: list[Skill],
        current_files: list[str] | None = None,
        current_tools: list[str] | None = None,
        user_query: str = "",
    ) -> list[Skill]:
        """Determine which skills should be active given the current context.

        Returns the list of skills that match activation criteria.
        Only returns skills that weren't already activated.
        """
        current_files = current_files or []
        current_tools = current_tools or []
        matched: list[Skill] = []

        for skill in skills:
            if skill.name in self._activated:
                continue

            activated = False
            reason = ""

            # Check path-based activation (Pattern #11)
            if self._matches_paths(skill, current_files):
                activated = True
                reason = f"file paths matched for {skill.name}"

            # Check tool-based activation
            elif self._matches_tools(skill, current_tools):
                activated = True
                reason = f"tools matched for {skill.name}"

            # Check keyword-based activation
            elif user_query and skill.matches_query(user_query):
                activated = True
                reason = f"query matched description for {skill.name}"

            if activated:
                self._activated.add(skill.name)
                self._activation_count[skill.name] = self._activation_count.get(skill.name, 0) + 1
                logger.debug("Skill activated: %s — %s", skill.name, reason)
                matched.append(skill)

        return matched

    def deactivate(self, skill_name: str) -> None:
        """Deactivate a skill (e.g., when agent moves to different files)."""
        self._activated.discard(skill_name)

    def is_active(self, skill_name: str) -> bool:
        """Check if a skill is currently active."""
        return skill_name in self._activated

    def get_active_skills(self, skills: list[Skill]) -> list[Skill]:
        """Get all currently active skills."""
        return [s for s in skills if s.name in self._activated]

    def reset(self) -> None:
        """Reset all active skills."""
        self._activated = set()
        self._activation_count = {}

    def promote_to_skill(self, activation_count: int = 3) -> list[str]:
        """Check for skills that have been activated enough times to promote.

        Pattern #14: TIP → Skill promotion. Skills activated 3+ times
        are candidates for promotion to built-in status.
        """
        return [name for name, count in self._activation_count.items() if count >= activation_count]

    # --- Internal matchers ---

    @staticmethod
    def _matches_paths(skill: Skill, files: list[str]) -> bool:
        """Check if any of the given files match the skill's path patterns.

        Pattern #11: Skills can have a `paths` field in their YAML frontmatter
        with gitignore-style glob patterns. When the agent touches files
        matching these patterns, the skill is auto-activated.
        """
        paths_pattern = skill.metadata.get("paths", [])
        if not paths_pattern:
            return False

        if isinstance(paths_pattern, str):
            paths_pattern = [paths_pattern]

        for file_path in files:
            # Simple suffix matching (production would use `ignore` library)
            for pattern in paths_pattern:
                if pattern.startswith("*."):
                    # Extension match: *.py, *.ts, etc.
                    ext = pattern[1:]  # ".py" from "*.py"
                    if file_path.endswith(ext) or file_path.endswith(ext.lstrip(".")):
                        return True
                elif pattern.endswith("/"):
                    # Directory match: src/, tests/, etc.
                    if pattern.rstrip("/") in file_path:
                        return True
                elif pattern in file_path:
                    # Exact substring match
                    return True

        return False

    @staticmethod
    def _matches_tools(skill: Skill, current_tools: list[str]) -> bool:
        """Check if skill's allowed-tools overlap with currently used tools."""
        if not skill.allowed_tools:
            return False
        return bool(set(skill.allowed_tools) & set(current_tools))
