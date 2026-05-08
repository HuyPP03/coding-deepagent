"""Fork Isolation via Git Worktree — Pattern #8.

When agents need to modify code in parallel, each receives its own
Git worktree (separate workspace on a separate branch).

Pattern #8 rationale:
  - Each agent gets its own isolated workspace via git worktree
  - Permission requests "bubble" up to parent (permissionMode: bubble)
  - Anti-recursive guard: is_in_fork_child() prevents exponential fork explosion
  - Optimizes prompt cache sharing: byte-identical API request prefixes
    across fork children
  - Solves file conflict between parallel agents — a problem most
    multi-agent frameworks ignore

From Claude Code's forkSubagent.ts:60-71.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


class ForkManager:
    """Manages Git worktree-based fork isolation for parallel agents.

    Usage:
        fm = ForkManager(main_repo_path="/path/to/repo")
        fork_path = await fm.create_fork("feature-x")
        # Agent works in fork_path ...
        await fm.merge_fork("feature-x", commit_message="...")
        await fm.cleanup_fork("feature-x")
    """

    def __init__(self, main_repo_path: str = ".") -> None:
        self._main_repo = Path(main_repo_path).resolve()
        self._worktrees_dir = self._main_repo.parent / ".worktrees"
        self._active_forks: dict[str, ForkInfo] = {}
        self._original_names: dict[str, str] = {}
        self._fork_count: int = 0
        self._max_fork_depth: int = 3

    async def create_fork(
        self,
        branch_name: str,
        description: str = "",
    ) -> str:
        """Create a new Git worktree fork.

        Args:
            branch_name: Name for the new branch.
            description: Human-readable description of the fork's purpose.

        Returns:
            Path to the new worktree.

        Raises:
            RuntimeError: If max fork depth is exceeded (anti-recursive guard).
        """
        # Anti-recursive guard: prevent exponential fork explosion
        if self._fork_count >= self._max_fork_depth:
            raise RuntimeError(
                f"Max fork depth ({self._max_fork_depth}) exceeded. "
                f"Cannot create nested fork. Merge existing forks first."
            )

        # Ensure unique branch name
        unique_branch = f"fork/{branch_name}-{uuid.uuid4().hex[:8]}"
        worktree_path = self._worktrees_dir / unique_branch

        self._worktrees_dir.mkdir(parents=True, exist_ok=True)

        # Create the worktree
        await self._run_git(
            ["worktree", "add", "-b", unique_branch, str(worktree_path)],
            cwd=str(self._main_repo),
        )

        fork = ForkInfo(
            branch=unique_branch,
            worktree_path=str(worktree_path),
            description=description,
            parent_repo=str(self._main_repo),
            depth=self._fork_count + 1,
        )
        self._active_forks[unique_branch] = fork
        self._original_names[branch_name] = unique_branch
        self._fork_count += 1

        logger.info("Created fork: %s at %s", unique_branch, worktree_path)
        return str(worktree_path)

    async def merge_fork(
        self,
        branch_name: str,
        commit_message: str = "Merge fork changes",
    ) -> bool:
        """Merge a fork back into the main branch.

        Args:
            branch_name: The fork branch to merge.
            commit_message: Commit message for the merge.

        Returns:
            True if merge succeeded, False otherwise.
        """
        fork = self._active_forks.get(branch_name)
        if not fork:
            logger.warning("Fork '%s' not found in active forks", branch_name)
            return False

        try:
            # Switch to main repo and merge
            await self._run_git(
                ["merge", branch_name, "--no-ff", "-m", commit_message],
                cwd=str(self._main_repo),
            )
            logger.info("Merged fork '%s' into main", branch_name)
            return True
        except Exception as exc:
            logger.error("Merge failed for fork '%s': %s", branch_name, exc)
            # Attempt abort
            await self._run_git(["merge", "--abort"], cwd=str(self._main_repo))
            return False

    async def cleanup_fork(self, branch_name: str) -> None:
        """Remove a fork worktree and branch.

        Args:
            branch_name: The original fork name or the unique branch name.
        """
        fork = self._active_forks.pop(branch_name, None)
        if not fork:
            unique = self._original_names.pop(branch_name, None)
            if unique:
                fork = self._active_forks.pop(unique, None)
        if not fork:
            return

        # Remove worktree
        await self._run_git(
            ["worktree", "remove", fork.worktree_path, "--force"],
            cwd=str(self._main_repo),
        )

        self._fork_count = max(0, self._fork_count - 1)
        logger.info("Cleaned up fork: %s", branch_name)

    async def cleanup_all(self) -> None:
        """Clean up all active forks."""
        branches = list(self._active_forks.keys())
        for branch in branches:
            await self.cleanup_fork(branch)

    def is_in_fork_child(self) -> bool:
        """Anti-recursive guard: check if we're already in a fork child.

        Returns True if the current working directory is inside a worktree.
        """
        cwd = Path.cwd().resolve()
        return str(self._worktrees_dir) in str(cwd)

    @property
    def active_fork_count(self) -> int:
        return self._fork_count

    @property
    def max_fork_depth(self) -> int:
        return self._max_fork_depth

    # --- Internal helpers ---

    async def _run_git(self, args: list[str], cwd: str) -> tuple[int, str, str]:
        process = await asyncio.create_subprocess_exec(
            "git",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=60)
        if process.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Git command failed: {' '.join(args)}\n{error_msg}")
        return (
            process.returncode or 0,
            stdout.decode("utf-8", errors="replace").strip(),
            stderr.decode("utf-8", errors="replace").strip(),
        )

    async def _get_current_branch(self) -> str:
        _, stdout, _ = await self._run_git(
            ["rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(self._main_repo),
        )
        return stdout


@dataclass
class ForkInfo:
    """Metadata about an active fork."""

    branch: str
    worktree_path: str
    description: str
    parent_repo: str
    depth: int
