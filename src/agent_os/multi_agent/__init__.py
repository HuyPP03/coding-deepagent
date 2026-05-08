"""Multi-agent coordination layer.

Patterns implemented:
- Pattern #7: Coordinator Restriction (coordinator.py)
- Pattern #8: Fork Isolation via Git Worktree (fork.py)
"""

from agent_os.multi_agent.background import BackgroundTaskManager
from agent_os.multi_agent.coordinator import CoordinatorAgent
from agent_os.multi_agent.fork import ForkManager
from agent_os.multi_agent.team_manager import TeamManager
from agent_os.multi_agent.worker import WorkerAgent

__all__ = [
    "CoordinatorAgent",
    "ForkManager",
    "WorkerAgent",
    "BackgroundTaskManager",
    "TeamManager",
]
