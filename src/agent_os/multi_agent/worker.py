"""Worker Agent — executes tasks delegated by the Coordinator.

Workers have FULL tool access (unlike the Coordinator which is restricted)
but no authority to design architecture or change the plan.

From Claude Code: workers are "builder" agents with unrestricted tool access.
From Vibecode: workers are "Tho" (Builders) — implement TIPs, no design authority.

Permission mode: 'bubble' — permission requests bubble up to the parent
coordinator; workers cannot self-approve dangerous operations.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

logger = logging.getLogger(__name__)


class WorkerStatus(Enum):
    IDLE = auto()
    WORKING = auto()
    DONE = auto()
    ERROR = auto()


@dataclass
class WorkerTask:
    """A task assigned to a worker agent."""

    task_id: str
    description: str
    tip_id: str | None = None  # Vibecode TIP reference
    context: dict[str, Any] = field(default_factory=dict)
    parent_coordinator_id: str = ""


@dataclass
class WorkerConfig:
    """Configuration for a worker agent."""

    worker_id: str = "worker-1"
    system_prompt: str = ""
    permission_mode: str = "bubble"  # bubble up to coordinator
    max_retries: int = 3
    timeout_seconds: int = 300


class WorkerAgent:
    """A worker that executes tasks with full tool access.

    Unlike the Coordinator (Pattern #7), workers have unrestricted tool
    access. They cannot approve their own dangerous operations — permission
    requests "bubble" up to the coordinator (Pattern #8).

    Corresponds to Vibecode's "Tho" (Worker/Builder) role.
    """

    # Full tool access — no restriction (unlike Coordinator)
    ALL_TOOLS = {
        "read_file",
        "write_file",
        "edit_file",
        "ls",
        "execute",
        "web_search",
        "fetch_url",
        "git_status",
        "git_diff",
        "git_log",
        "git_commit",
        "git_branch",
        "git_worktree_add",
        "git_worktree_remove",
        "write_todos",
        "team_send_result",  # Send result back to coordinator
    }

    def __init__(self, config: WorkerConfig | None = None) -> None:
        self.config = config or WorkerConfig()
        self._status: WorkerStatus = WorkerStatus.IDLE
        self._current_task: WorkerTask | None = None
        self._completed_tasks: list[str] = []
        self._error_count: int = 0

    def assign_task(self, task: WorkerTask) -> None:
        """Receive a task from the Coordinator."""
        self._current_task = task
        self._status = WorkerStatus.WORKING
        logger.info("Worker %s assigned task: %s", self.config.worker_id, task.description)

    def can_use_tool(self, tool_name: str) -> bool:
        """Workers can use ANY tool in ALL_TOOLS (no restriction)."""
        return tool_name in self.ALL_TOOLS

    @property
    def forbidden_tools(self) -> set[str]:
        """Workers have NO forbidden tools — unlike the Coordinator."""
        return set()

    async def execute_task(self) -> dict[str, Any]:
        """Execute the assigned task (placeholder — actual execution via agent loop).

        In production, this launches a sub-agent with the task context.
        """
        if not self._current_task:
            return {"status": "error", "message": "No task assigned"}

        self._status = WorkerStatus.WORKING

        # In production, this would invoke the actual agent loop
        # with the worker's tools and the task context
        result = {
            "status": "completed",
            "task_id": self._current_task.task_id,
            "worker_id": self.config.worker_id,
            "content": f"Task completed: {self._current_task.description}",
        }

        self._completed_tasks.append(self._current_task.task_id)
        self._status = WorkerStatus.DONE
        self._current_task = None
        return result

    def send_result_to_coordinator(self) -> dict[str, Any]:
        """Send the task result back to the coordinator (bubble mode)."""
        if self._status != WorkerStatus.DONE:
            return {"status": "error", "message": "Task not complete"}

        return {
            "type": "worker_result",
            "worker_id": self.config.worker_id,
            "status": self._status.name.lower(),
            "tasks_completed": len(self._completed_tasks),
        }

    def reset(self) -> None:
        """Reset the worker for a new task."""
        self._status = WorkerStatus.IDLE
        self._current_task = None
        self._error_count = 0

    @property
    def status(self) -> WorkerStatus:
        return self._status

    @property
    def worker_id(self) -> str:
        return self.config.worker_id

    @property
    def completed_count(self) -> int:
        return len(self._completed_tasks)
