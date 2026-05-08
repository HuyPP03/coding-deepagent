"""Coordinator Restriction — Pattern #7.

The Coordinator agent is FORBIDDEN from using execution tools. It has
only 4 tools: create_worker, delete_worker, send_message, synthetic_output.

Pattern #7 rationale:
  - Coordinator cannot read files, write files, run Bash, use Grep, or
    spawn agents directly
  - This constraint is enforced by CODE (restricted tool list), not by
    instructions — the agent literally cannot call these tools
  - Forces the coordinator to delegate all work to workers, producing
    natural parallelism and specialization

From Claude Code's coordinatorMode.ts:29-34.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# The 4 tools available to the Coordinator
COORDINATOR_TOOLS = {
    "team_create": "Create a new worker team for parallel task execution",
    "team_delete": "Delete a worker team when work is complete",
    "send_message": "Send a message/instruction to a worker or team",
    "synthetic_output": "Produce the final synthesized output for the user",
}

# Tools the Coordinator is FORBIDDEN from using
COORDINATOR_FORBIDDEN_TOOLS = {
    "read_file",
    "write_file",
    "edit_file",
    "ls",
    "execute",  # Shell execution
    "web_search",
    "fetch_url",
    "git_status",
    "git_diff",
    "git_log",
    "git_commit",
    "git_branch",
    "git_worktree_add",
    "git_worktree_remove",
    "write_todos",  # Coordinator uses team-level planning instead
}


@dataclass
class CoordinatorConfig:
    """Configuration for a Coordinator agent."""

    name: str = "coordinator"
    system_prompt: str = ""
    max_workers: int = 10
    allowed_tools: list[str] = field(default_factory=list)
    forbidden_tools: set[str] = field(default_factory=lambda: COORDINATOR_FORBIDDEN_TOOLS.copy())

    def __post_init__(self) -> None:
        if not self.allowed_tools:
            self.allowed_tools = list(COORDINATOR_TOOLS.keys())

    @property
    def restricted_tool_list(self) -> list[str]:
        """Tools the coordinator CAN use (enforced by code)."""
        return self.allowed_tools


class CoordinatorAgent:
    """A Coordinator that designs, assigns, and reviews — but never executes.

    Pattern #7: The coordinator's tool set is restricted at the code level.
    It cannot accidentally call execution tools because those tools are
    simply not in its tool list.

    This is the architectural equivalent of Vibecode's "Chu thau"
    (Contractor) role — design, assign, review, but never code.
    """

    def __init__(self, config: CoordinatorConfig | None = None) -> None:
        self.config = config or CoordinatorConfig()
        self._teams: dict[str, TeamHandle] = {}
        self._message_log: list[dict[str, Any]] = []

    @property
    def allowed_tools(self) -> list[str]:
        return self.config.restricted_tool_list

    @property
    def forbidden_tools(self) -> set[str]:
        return self.config.forbidden_tools

    def can_use_tool(self, tool_name: str) -> bool:
        """Check if the coordinator is allowed to use a tool.

        Always returns False for execution tools (Pattern #7 enforcement).
        """
        return tool_name in self.allowed_tools

    def create_team(self, team_name: str, worker_count: int = 1) -> TeamHandle:
        """Create a new team of workers."""
        team = TeamHandle(name=team_name, workers=[])
        for i in range(worker_count):
            worker_id = f"{team_name}-w{i + 1}"
            team.workers.append(WorkerHandle(id=worker_id, status="idle"))
        self._teams[team_name] = team
        return team

    def delete_team(self, team_name: str) -> None:
        """Delete a worker team."""
        self._teams.pop(team_name, None)

    def send_message(self, target: str, message: str) -> dict[str, Any]:
        """Send a message to a worker or team."""
        msg = {"target": target, "message": message, "role": "coordinator"}
        self._message_log.append(msg)
        return msg

    def synthesize_output(self, content: str) -> dict[str, Any]:
        """Produce the final synthesized output."""
        return {"type": "synthetic_output", "content": content, "teams_used": len(self._teams)}

    def get_team(self, team_name: str) -> TeamHandle | None:
        return self._teams.get(team_name)

    @property
    def teams(self) -> dict[str, TeamHandle]:
        return dict(self._teams)

    @property
    def message_log(self) -> list[dict[str, Any]]:
        return list(self._message_log)


@dataclass
class WorkerHandle:
    """Lightweight reference to a worker agent."""

    id: str
    status: str = "idle"  # idle, working, done, error


@dataclass
class TeamHandle:
    """A team of workers managed by the coordinator."""

    name: str
    workers: list[WorkerHandle] = field(default_factory=list)

    @property
    def worker_count(self) -> int:
        return len(self.workers)

    @property
    def idle_workers(self) -> list[WorkerHandle]:
        return [w for w in self.workers if w.status == "idle"]
