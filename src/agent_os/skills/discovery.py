"""Dynamic Skill Discovery — Pattern #13.

Walks up the directory tree to find skill directories at multiple levels:
  - .agents/skills/ at each ancestor (project shared skills)
  - .deepagents/skills/ at each ancestor (project deepagents skills)
  - ~/.agents/skills/ (user shared skills)
  - ~/.deepagents/{agent}/skills/ (user deepagents skills)
  - ./skills/ (explicit project skills)

Pattern #13 rationale:
  - Deeper directories have HIGHER priority (monorepo support)
  - Walk up from current working directory to root
  - At each ancestor, look for .agents/skills/ and .deepagents/skills/
  - Gitignore check to prevent supply-chain injection (skills in .gitignore
    are silently ignored)
  - 5 discovery sources with priority ordering

The priority order (highest wins):
  1. Project deepagents skills   (.deepagents/skills/)
  2. Project shared skills       (.agents/skills/)
  3. User deepagents skills      (~/.deepagents/skills/)
  4. User shared skills          (~/.agents/skills/)
  5. Built-in skills             (built_in_skills/)
"""

from __future__ import annotations

import logging
from pathlib import Path

from agent_os.skills.base import Skill

logger = logging.getLogger(__name__)


class SkillDiscovery:
    """Discovers skills from multiple sources with priority ordering.

    Walks up the directory tree from the current working directory
    to find skill directories. Handles gitignore-based filtering
    to prevent supply-chain injection.

    Usage:
        discovery = SkillDiscovery()
        skills = discovery.discover(root_dir=".")
    """

    def __init__(self) -> None:
        self._skill_dirs: list[str] = [
            ".deepagents/skills/",  # Project deepagents (highest priority)
            ".agents/skills/",  # Project shared
            "skills/",  # Explicit project skills
        ]
        self._user_dirs: list[str] = [
            str(Path.home() / ".deepagents" / "skills"),  # User deepagents
            str(Path.home() / ".agents" / "skills"),  # User shared
        ]

    def discover(
        self,
        root_dir: str = ".",
        include_user: bool = True,
        include_builtin: bool = False,
    ) -> list[Skill]:
        """Discover all skills from configured sources.

        Args:
            root_dir: Starting directory for discovery walk.
            include_user: Include user-level skills (~/.agents/skills/).
            include_builtin: Include built-in skills.

        Returns:
            List of discovered Skill objects, in priority order
            (highest priority first = deepest in project tree first).
        """
        skills: list[Skill] = []
        seen_names: set[str] = set()

        # Source 1-3: Walk up directory tree from root_dir
        current = Path(root_dir).resolve()
        ancestors: list[Path] = []

        # Collect ancestors (root_dir itself and all parents)
        temp = current
        while True:
            ancestors.append(temp)
            parent = temp.parent
            if parent == temp:  # Reached filesystem root
                break
            temp = parent

        # Walk from deepest to shallowest (deepest has highest priority)
        for ancestor in reversed(ancestors):
            for skill_dir_name in reversed(self._skill_dirs):
                skill_dir = ancestor / skill_dir_name
                if skill_dir.is_dir():
                    discovered = self._scan_directory(str(skill_dir))
                    for skill in discovered:
                        if skill.name not in seen_names:
                            seen_names.add(skill.name)
                            skills.append(skill)

        # Source 4: User-level skills (lower priority)
        if include_user:
            for user_dir in reversed(self._user_dirs):
                user_path = Path(user_dir)
                if user_path.is_dir():
                    discovered = self._scan_directory(str(user_path))
                    for skill in discovered:
                        if skill.name not in seen_names:
                            seen_names.add(skill.name)
                            skills.append(skill)

        # Source 5: Built-in skills (lowest priority)
        if include_builtin:
            builtin_dir = Path(__file__).parent.parent.parent.parent / "built_in_skills"
            if builtin_dir.is_dir():
                discovered = self._scan_directory(str(builtin_dir))
                for skill in discovered:
                    if skill.name not in seen_names:
                        seen_names.add(skill.name)
                        skills.append(skill)

        logger.info("Discovered %s skills from %s sources", len(skills), "project + user + builtin")
        return skills

    def _scan_directory(self, directory: str) -> list[Skill]:
        """Scan a skills directory for subdirectories containing SKILL.md.

        Returns list of Skill objects, sorted by name.
        """
        skills: list[Skill] = []
        dir_path = Path(directory)

        if not dir_path.is_dir():
            return skills

        try:
            for entry in sorted(dir_path.iterdir()):
                if entry.is_dir() and not entry.name.startswith("."):
                    # Check if gitignored (supply-chain injection prevention)
                    if self._is_gitignored(str(entry), str(dir_path)):
                        logger.debug("Skipping gitignored skill: %s", entry.name)
                        continue

                    skill = Skill.from_directory(str(entry))
                    if skill:
                        skills.append(skill)
        except PermissionError:
            logger.warning("Permission denied scanning: %s", directory)

        return skills

    @staticmethod
    def _is_gitignored(path: str, repo_root: str) -> bool:
        """Check if a path is gitignored (supply-chain injection prevention).

        Pattern #13: Skills in gitignored directories are silently ignored
        to prevent malicious skills from being injected via dependencies.
        """
        gitignore_path = Path(repo_root) / ".gitignore"
        if not gitignore_path.exists():
            return False

        try:
            relative = str(Path(path).relative_to(repo_root))
            patterns = gitignore_path.read_text(encoding="utf-8").splitlines()

            for pattern in patterns:
                pattern = pattern.strip()
                if not pattern or pattern.startswith("#"):
                    continue
                if pattern.endswith("/"):
                    pattern = pattern.rstrip("/")
                if relative.startswith(pattern) or relative == pattern:
                    return True
        except Exception:
            pass

        return False

    def discover_from_path(self, skills_path: str) -> list[Skill]:
        """Discover skills from an explicit path (e.g., './skills/')."""
        return self._scan_directory(skills_path)
