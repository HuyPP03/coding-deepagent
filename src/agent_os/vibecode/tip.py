"""TIP System — Task Instruction Packs (Vibecode v7).

TIPs are discrete, testable work units assigned to Workers by the Contractor.
After 3+ successful uses, a TIP pattern is promoted to a reusable Skill.

Structure:
  TIP = {
    id: "TIP-001",
    name: "Add user authentication",
    description: "Implement JWT-based login and registration",
    req_id: "RRI-001",        # Links to Requirement
    blueprint_ref: "BP-001",   # Links to Blueprint
    acceptance_criteria: [...],
    files_to_modify: [...],
    tests: [...],
    forbidden: [...],
    concurrency: "SAFE" | "EXCLUSIVE",
  }
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class TIP:
    """Task Instruction Pack — a discrete, testable work unit."""

    tip_id: str = field(default_factory=lambda: f"TIP-{uuid.uuid4().hex[:8].upper()}")
    name: str = ""
    description: str = ""
    req_id: str = ""  # Links to Requirement (RRI)
    blueprint_ref: str = ""  # Links to Blueprint
    acceptance_criteria: list[str] = field(default_factory=list)
    files_to_modify: list[str] = field(default_factory=list)
    test_files: list[str] = field(default_factory=list)
    forbidden_actions: list[str] = field(default_factory=list)
    concurrency: str = "EXCLUSIVE"  # SAFE or EXCLUSIVE
    status: str = "pending"
    assigned_worker: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: str = ""
    use_count: int = 0  # For TIP -> Skill promotion tracking

    def to_worker_prompt(self) -> str:
        """Format the TIP as a prompt for a Worker agent."""
        lines = [
            f"## TIP: {self.name}",
            f"ID: {self.tip_id}",
            f"REQ-ID: {self.req_id}",
            f"Blueprint: {self.blueprint_ref}",
            "",
            "### Description",
            self.description,
            "",
            "### Acceptance Criteria",
        ]
        for i, criteria in enumerate(self.acceptance_criteria, 1):
            lines.append(f"{i}. {criteria}")

        lines.append("")
        lines.append("### Files to Modify")
        for f in self.files_to_modify:
            lines.append(f"- {f}")

        if self.test_files:
            lines.append("")
            lines.append("### Tests")
            for f in self.test_files:
                lines.append(f"- {f}")

        if self.forbidden_actions:
            lines.append("")
            lines.append("### FORBIDDEN Actions")
            for a in self.forbidden_actions:
                lines.append(f"- {a}")

        lines.append("")
        lines.append(f"Concurrency: {self.concurrency}")
        lines.append("")
        lines.append("Report completion with a summary of changes made.")

        return "\n".join(lines)

    def to_skill_frontmatter(self) -> str:
        """Generate SKILL.md frontmatter for TIP -> Skill promotion."""
        return f"""---
name: {self.name.lower().replace(" ", "-")}
description: {self.description}
metadata:
  tip_id: {self.tip_id}
  req_id: {self.req_id}
  use_count: {self.use_count}
allowed-tools: read_file, write_file, edit_file, execute
---
"""

    def is_ready_for_promotion(self, threshold: int = 3) -> bool:
        """Check if this TIP has been used enough times to promote to Skill."""
        return self.use_count >= threshold


class TIPManager:
    """Manages the lifecycle of TIPs: creation, assignment, completion, promotion.

    TIP -> Skill Promotion: When a TIP pattern is used 3+ times successfully,
    it is promoted to a reusable Skill at skills/<tip_name>/SKILL.md.
    """

    def __init__(self, skills_dir: str = "./skills/") -> None:
        self._tips: dict[str, TIP] = {}
        self._tip_usage: dict[str, int] = {}  # Tracks how many times each TIP pattern used
        self._skills_dir = Path(skills_dir)

    def create_tip(
        self,
        name: str,
        description: str,
        req_id: str = "",
        blueprint_ref: str = "",
        acceptance_criteria: list[str] | None = None,
        files_to_modify: list[str] | None = None,
        test_files: list[str] | None = None,
        forbidden_actions: list[str] | None = None,
        concurrency: str = "EXCLUSIVE",
    ) -> TIP:
        """Create a new TIP."""
        tip = TIP(
            name=name,
            description=description,
            req_id=req_id,
            blueprint_ref=blueprint_ref,
            acceptance_criteria=acceptance_criteria or [],
            files_to_modify=files_to_modify or [],
            test_files=test_files or [],
            forbidden_actions=forbidden_actions or [],
            concurrency=concurrency,
        )
        self._tips[tip.tip_id] = tip

        # Track pattern usage for promotion
        pattern_key = self._make_pattern_key(name)
        self._tip_usage[pattern_key] = self._tip_usage.get(pattern_key, 0) + 1
        tip.use_count = self._tip_usage[pattern_key]

        logger.info("Created TIP %s: %s", tip.tip_id, name)
        return tip

    def assign_tip(self, tip_id: str, worker_id: str) -> bool:
        """Assign a TIP to a worker."""
        tip = self._tips.get(tip_id)
        if not tip:
            return False
        tip.assigned_worker = worker_id
        tip.status = "assigned"
        return True

    def complete_tip(self, tip_id: str) -> bool:
        """Mark a TIP as completed."""
        tip = self._tips.get(tip_id)
        if not tip:
            return False
        tip.status = "completed"
        tip.completed_at = datetime.now().isoformat()

        # Check for promotion to Skill
        pattern_key = self._make_pattern_key(tip.name)
        if self._tip_usage.get(pattern_key, 0) >= 3:
            self._promote_to_skill(tip)

        return True

    def get_tip(self, tip_id: str) -> TIP | None:
        return self._tips.get(tip_id)

    def list_tips(self, status: str | None = None) -> list[TIP]:
        tips = list(self._tips.values())
        if status:
            tips = [t for t in tips if t.status == status]
        return tips

    def get_tips_for_req(self, req_id: str) -> list[TIP]:
        """Get all TIPs linked to a requirement ID."""
        return [t for t in self._tips.values() if t.req_id == req_id]

    def _promote_to_skill(self, tip: TIP) -> str | None:
        """Promote a TIP pattern to a reusable Skill (TIP -> Skill promotion).

        Creates a skills/<tip_name>/SKILL.md file with the TIP's instructions.
        """
        skill_name = tip.name.lower().replace(" ", "-").replace("_", "-")
        skill_dir = self._skills_dir / skill_name
        skill_dir.mkdir(parents=True, exist_ok=True)

        skill_content = tip.to_skill_frontmatter()
        skill_content += f"# {tip.name}\n\n"
        skill_content += f"## Overview\n{tip.description}\n\n"
        skill_content += "## When to Use\n"
        skill_content += "Activate this skill when performing this task pattern.\n\n"
        skill_content += "## Instructions\n"
        skill_content += "Follow the TIP acceptance criteria:\n\n"
        for i, criteria in enumerate(tip.acceptance_criteria, 1):
            skill_content += f"{i}. {criteria}\n"

        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(skill_content, encoding="utf-8")

        logger.info("Promoted TIP %s to Skill: %s", tip.tip_id, skill_file)
        return str(skill_file)

    @staticmethod
    def _make_pattern_key(name: str) -> str:
        """Normalize a TIP name into a pattern key for usage tracking."""
        return name.lower().strip().replace(" ", "-").replace("_", "-")

    @property
    def tip_count(self) -> int:
        return len(self._tips)
