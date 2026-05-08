"""Tests for Fork Isolation via Git Worktree (Pattern #8)."""

from pathlib import Path

import pytest

from agent_os.multi_agent.fork import ForkInfo, ForkManager


class TestForkInfo:
    def test_create(self):
        info = ForkInfo(
            branch="feature/x",
            worktree_path="/tmp/worktrees/feature/x",
            description="Test feature",
            parent_repo="/home/repo",
            depth=1,
        )
        assert info.branch == "feature/x"
        assert info.depth == 1
        assert info.parent_repo == "/home/repo"


class TestForkManager:
    @pytest.fixture
    def fork_manager(self, tmp_path):
        """Create a ForkManager with a temporary git repo."""
        import subprocess

        repo = tmp_path / "repo"
        repo.mkdir()

        # Init git repo
        subprocess.run(["git", "init"], cwd=str(repo), capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@test.com"], cwd=str(repo), capture_output=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=str(repo), capture_output=True)

        # Create initial commit (needed for worktree)
        (repo / "README.md").write_text("# Test Repo")
        subprocess.run(["git", "add", "README.md"], cwd=str(repo), capture_output=True)
        subprocess.run(["git", "commit", "-m", "initial"], cwd=str(repo), capture_output=True)

        return ForkManager(main_repo_path=str(repo))

    def test_init(self, fork_manager):
        assert fork_manager.active_fork_count == 0
        assert fork_manager.max_fork_depth == 3

    def test_create_fork(self, fork_manager):
        import asyncio

        async def _test():
            path = await fork_manager.create_fork("feature-a", "Test feature")
            assert Path(path).exists()
            assert fork_manager.active_fork_count == 1

        asyncio.run(_test())

    def test_max_fork_depth_exceeded(self, fork_manager):
        import asyncio

        async def _test():
            fork_manager._fork_count = 3  # Simulate hitting max depth
            with pytest.raises(RuntimeError, match="Max fork depth"):
                await fork_manager.create_fork("another")

        asyncio.run(_test())

    def test_cleanup_fork(self, fork_manager):
        import asyncio

        async def _test():
            await fork_manager.create_fork("feature-b")
            assert fork_manager.active_fork_count == 1
            await fork_manager.cleanup_fork("feature-b")
            assert fork_manager.active_fork_count == 0

        asyncio.run(_test())

    def test_is_in_fork_child(self, fork_manager, tmp_path):
        # Not in a fork child by default
        assert fork_manager.is_in_fork_child() is False

    def test_merge_fork_not_found(self, fork_manager):
        import asyncio

        async def _test():
            result = await fork_manager.merge_fork("nonexistent")
            assert result is False

        asyncio.run(_test())

    def test_cleanup_all(self, fork_manager):
        import asyncio

        async def _test():
            await fork_manager.create_fork("a")
            await fork_manager.create_fork("b")
            assert fork_manager.active_fork_count == 2
            await fork_manager.cleanup_all()
            assert fork_manager.active_fork_count == 0

        asyncio.run(_test())

    def test_fork_info_default(self):
        info = ForkInfo(
            branch="test",
            worktree_path="/tmp/test",
            description="",
            parent_repo=".",
            depth=1,
        )
        assert info.description == ""
        assert info.depth == 1
