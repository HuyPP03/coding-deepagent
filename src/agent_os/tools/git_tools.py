"""Git tools — version control operations.

Provides git operations for the agent: status, diff, commit, branch
management, and worktree operations (Pattern #8: Fork Isolation).

Concurrency:
  - git_status, git_diff, git_log: SAFE (read-only)
  - git_commit, git_branch, git_checkout: EXCLUSIVE (mutate repo state)
  - git_worktree: EXCLUSIVE (creates new workspaces)
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from agent_os.tools.base import tool

logger = logging.getLogger(__name__)


async def _run_git(args: list[str], cwd: str = ".") -> tuple[int, str, str]:
    """Run a git command and return (returncode, stdout, stderr)."""
    try:
        process = await asyncio.create_subprocess_exec(
            "git",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(Path(cwd).resolve()),
        )
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=60,
        )
        return (
            process.returncode or 0,
            stdout.decode("utf-8", errors="replace").strip(),
            stderr.decode("utf-8", errors="replace").strip(),
        )
    except FileNotFoundError:
        return -1, "", "git command not found"
    except TimeoutError:
        return -1, "", "Git command timed out"


@tool(name="git_status", concurrency_safe=True)
async def git_status(path: str = ".") -> str:
    """Show the working tree status.

    Args:
        path: Path to the git repository. Default: current directory.
    """
    code, stdout, stderr = await _run_git(["status", "--short"], cwd=path)
    if code != 0:
        return f"Error: {stderr}"
    return stdout or "(clean working tree)"


@tool(name="git_diff", concurrency_safe=True)
async def git_diff(path: str = ".", staged: bool = False) -> str:
    """Show changes between commits, commit and working tree, etc.

    Args:
        path: Path to the git repository.
        staged: If True, show staged changes. Default: unstaged changes.
    """
    args = ["diff"]
    if staged:
        args.append("--staged")
    code, stdout, stderr = await _run_git(args, cwd=path)
    if code != 0:
        return f"Error: {stderr}"
    return stdout or "(no changes)"


@tool(name="git_log", concurrency_safe=True)
async def git_log(path: str = ".", count: int = 10) -> str:
    """Show commit logs.

    Args:
        path: Path to the git repository.
        count: Number of recent commits to show. Default: 10.
    """
    args = ["log", f"-{count}", "--oneline", "--decorate"]
    code, stdout, stderr = await _run_git(args, cwd=path)
    if code != 0:
        return f"Error: {stderr}"
    return stdout or "(no commits)"


@tool(name="git_commit", concurrency_safe=False)
async def git_commit(message: str, path: str = ".", files: str = "") -> str:
    """Record changes to the repository.

    Args:
        message: Commit message.
        path: Path to the git repository.
        files: Space-separated files to add. Empty means add all changes.

    Returns:
        Commit hash and summary, or error.
    """
    cwd = str(Path(path).resolve())

    # Stage files
    if files:
        add_args = ["add"] + files.split()
    else:
        add_args = ["add", "-A"]
    code, _, stderr = await _run_git(add_args, cwd=cwd)
    if code != 0:
        return f"Error staging files: {stderr}"

    # Commit
    code, stdout, stderr = await _run_git(["commit", "-m", message], cwd=cwd)
    if code != 0:
        return f"Error committing: {stderr}"
    return stdout


@tool(name="git_branch", concurrency_safe=True)
async def git_branch(path: str = ".") -> str:
    """List branches in the repository.

    Args:
        path: Path to the git repository.
    """
    code, stdout, stderr = await _run_git(["branch", "-a"], cwd=path)
    if code != 0:
        return f"Error: {stderr}"
    return stdout


@tool(name="git_worktree_add", concurrency_safe=False)
async def git_worktree_add(branch: str, path: str = ".", worktree_path: str = "") -> str:
    """Create a new git worktree on a new branch (Pattern #8: Fork Isolation).

    Args:
        branch: Name for the new branch.
        path: Path to the main git repository.
        worktree_path: Path for the new worktree. Auto-generated if empty.
    """
    cwd = str(Path(path).resolve())

    if not worktree_path:
        import uuid

        worktree_path = str(Path(cwd).parent / f".worktrees/{branch}-{uuid.uuid4().hex[:8]}")

    code, stdout, stderr = await _run_git(
        ["worktree", "add", "-b", branch, worktree_path],
        cwd=cwd,
    )
    if code != 0:
        return f"Error creating worktree: {stderr}"
    return f"Worktree created at {worktree_path} on branch '{branch}'"


@tool(name="git_worktree_remove", concurrency_safe=False)
async def git_worktree_remove(worktree_path: str, path: str = ".") -> str:
    """Remove a git worktree and its branch.

    Args:
        worktree_path: Path to the worktree to remove.
        path: Path to the main git repository.
    """
    cwd = str(Path(path).resolve())

    code, stdout, stderr = await _run_git(
        ["worktree", "remove", worktree_path, "--force"],
        cwd=cwd,
    )
    if code != 0:
        return f"Error removing worktree: {stderr}"
    return f"Worktree at {worktree_path} removed"
