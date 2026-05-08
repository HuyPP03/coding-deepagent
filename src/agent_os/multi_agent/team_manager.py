"""Team Manager — create, delete, and coordinate teams of agents.

Provides the team management tools used by the Coordinator (Pattern #7)
to orchestrate multiple worker agents. Handles team lifecycle,
message routing, and result collection.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

logger = logging.getLogger(__name__)


class TeamStatus(Enum):
    FORMING = auto()
    ACTIVE = auto()
    COMPLETED = auto()
    DISSOLVED = auto()


@dataclass
class TeamMember:
    """A member of a team."""

    agent_id: str
    role: str = "worker"  # worker, reviewer, specialist
    status: str = "idle"
    assigned_tasks: list[str] = field(default_factory=list)


@dataclass
class Team:
    """A team of agents working on related tasks."""

    team_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = ""
    description: str = ""
    status: TeamStatus = TeamStatus.FORMING
    members: list[TeamMember] = field(default_factory=list)
    messages: list[dict[str, Any]] = field(default_factory=list)
    created_at: str = ""

    def add_member(self, agent_id: str, role: str = "worker") -> TeamMember:
        member = TeamMember(agent_id=agent_id, role=role)
        self.members.append(member)
        return member

    def remove_member(self, agent_id: str) -> bool:
        before = len(self.members)
        self.members = [m for m in self.members if m.agent_id != agent_id]
        return len(self.members) < before

    def get_member(self, agent_id: str) -> TeamMember | None:
        for m in self.members:
            if m.agent_id == agent_id:
                return m
        return None


class TeamManager:
    """Manages the lifecycle of agent teams.

    Provides the implementation behind the Coordinator's
    team_create, team_delete, and send_message tools (Pattern #7).
    """

    def __init__(self) -> None:
        self._teams: dict[str, Team] = {}
        self._message_queue: dict[str, list[dict[str, Any]]] = {}

    def create_team(
        self,
        name: str,
        description: str = "",
        member_ids: list[str] | None = None,
    ) -> Team:
        """Create a new team (implements team_create tool)."""
        team = Team(name=name, description=description)
        if member_ids:
            for mid in member_ids:
                team.add_member(mid)

        team.status = TeamStatus.ACTIVE
        self._teams[team.team_id] = team
        self._message_queue[team.team_id] = []
        logger.info("Team created: %s (%s)", name, team.team_id)
        return team

    def delete_team(self, team_id: str) -> bool:
        """Delete a team (implements team_delete tool)."""
        team = self._teams.pop(team_id, None)
        if team:
            team.status = TeamStatus.DISSOLVED
            self._message_queue.pop(team_id, None)
            logger.info("Team deleted: %s", team_id)
            return True
        return False

    def send_message(
        self,
        team_id: str,
        message: str,
        sender: str = "coordinator",
        target_agent: str | None = None,
    ) -> dict[str, Any] | None:
        """Send a message to a team or specific agent (implements send_message tool).

        Args:
            team_id: Target team.
            message: Message content.
            sender: Who is sending the message.
            target_agent: Specific agent to send to, or None for all.
        """
        if team_id not in self._message_queue:
            logger.warning("Team '%s' not found", team_id)
            return None

        msg = {
            "id": uuid.uuid4().hex[:8],
            "sender": sender,
            "message": message,
            "target_agent": target_agent,
        }
        self._message_queue[team_id].append(msg)
        return msg

    def get_messages(
        self,
        team_id: str,
        agent_id: str | None = None,
        since_index: int = 0,
    ) -> list[dict[str, Any]]:
        """Get messages for a team or specific agent."""
        if team_id not in self._message_queue:
            return []

        messages = self._message_queue[team_id][since_index:]
        if agent_id:
            messages = [m for m in messages if m.get("target_agent") is None or m.get("target_agent") == agent_id]
        return messages

    def get_team(self, team_id: str) -> Team | None:
        return self._teams.get(team_id)

    def list_teams(self, status: TeamStatus | None = None) -> list[Team]:
        teams = list(self._teams.values())
        if status:
            teams = [t for t in teams if t.status == status]
        return teams

    def assign_task_to_member(
        self,
        team_id: str,
        agent_id: str,
        task_id: str,
    ) -> bool:
        """Assign a task to a team member."""
        team = self._teams.get(team_id)
        if not team:
            return False

        member = team.get_member(agent_id)
        if not member:
            return False

        member.assigned_tasks.append(task_id)
        member.status = "working"
        return True

    def complete_member_task(
        self,
        team_id: str,
        agent_id: str,
        task_id: str,
    ) -> bool:
        """Mark a member's task as complete."""
        team = self._teams.get(team_id)
        if not team:
            return False

        member = team.get_member(agent_id)
        if not member:
            return False

        if task_id in member.assigned_tasks:
            member.status = "idle"
            return True
        return False

    @property
    def team_count(self) -> int:
        return len(self._teams)

    @property
    def active_team_count(self) -> int:
        return sum(1 for t in self._teams.values() if t.status == TeamStatus.ACTIVE)
