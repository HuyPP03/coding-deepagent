"""Tests for Multi-Agent Coordinator (Pattern #7)."""

import pytest

from agent_os.multi_agent.coordinator import (
    COORDINATOR_TOOLS,
    CoordinatorAgent,
    CoordinatorConfig,
    TeamHandle,
    WorkerHandle,
)


class TestCoordinatorConfig:
    def test_default_config(self):
        config = CoordinatorConfig()
        assert config.name == "coordinator"
        assert "read_file" in config.forbidden_tools
        assert "write_file" in config.forbidden_tools
        assert "execute" in config.forbidden_tools

    def test_allowed_tools_are_coordinator_only(self):
        config = CoordinatorConfig()
        for tool in config.restricted_tool_list:
            assert tool in COORDINATOR_TOOLS

    def test_execution_tools_are_forbidden(self):
        config = CoordinatorConfig()
        for tool in ["read_file", "write_file", "execute", "git_commit"]:
            assert tool in config.forbidden_tools


class TestCoordinatorAgent:
    @pytest.fixture
    def coordinator(self):
        return CoordinatorAgent()

    def test_init(self, coordinator):
        assert coordinator.config.name == "coordinator"
        assert len(coordinator.teams) == 0

    def test_can_use_allowed_tools(self, coordinator):
        for tool in COORDINATOR_TOOLS:
            assert coordinator.can_use_tool(tool) is True

    def test_cannot_use_forbidden_tools(self, coordinator):
        for tool in ["read_file", "write_file", "execute", "git_commit"]:
            assert coordinator.can_use_tool(tool) is False

    def test_create_team(self, coordinator):
        team = coordinator.create_team("backend-team", worker_count=3)
        assert team.name == "backend-team"
        assert team.worker_count == 3
        assert "backend-team" in coordinator.teams

    def test_delete_team(self, coordinator):
        coordinator.create_team("temp-team")
        coordinator.delete_team("temp-team")
        assert "temp-team" not in coordinator.teams

    def test_send_message(self, coordinator):
        msg = coordinator.send_message("worker-1", "Deploy the service")
        assert msg["target"] == "worker-1"
        assert msg["message"] == "Deploy the service"
        assert msg["role"] == "coordinator"
        assert len(coordinator.message_log) == 1

    def test_synthesize_output(self, coordinator):
        coordinator.create_team("team-a")
        output = coordinator.synthesize_output("All tasks completed")
        assert output["type"] == "synthetic_output"
        assert output["content"] == "All tasks completed"
        assert output["teams_used"] == 1

    def test_get_team(self, coordinator):
        coordinator.create_team("frontend")
        team = coordinator.get_team("frontend")
        assert team is not None
        assert team.name == "frontend"

    def test_multiple_teams(self, coordinator):
        coordinator.create_team("backend", worker_count=2)
        coordinator.create_team("frontend", worker_count=1)
        assert len(coordinator.teams) == 2
        assert coordinator.get_team("backend").worker_count == 2

    def test_forbidden_tools_set(self, coordinator):
        assert "execute" in coordinator.forbidden_tools
        assert "write_file" in coordinator.forbidden_tools
        assert "read_file" in coordinator.forbidden_tools
        assert "git_commit" in coordinator.forbidden_tools


class TestTeamHandle:
    def test_create(self):
        team = TeamHandle(name="test-team")
        assert team.name == "test-team"
        assert team.worker_count == 0

    def test_add_workers(self):
        team = TeamHandle(
            name="team",
            workers=[
                WorkerHandle(id="w1"),
                WorkerHandle(id="w2"),
            ],
        )
        assert team.worker_count == 2

    def test_idle_workers(self):
        team = TeamHandle(
            name="team",
            workers=[
                WorkerHandle(id="w1", status="idle"),
                WorkerHandle(id="w2", status="working"),
                WorkerHandle(id="w3", status="idle"),
            ],
        )
        assert len(team.idle_workers) == 2
        assert team.idle_workers[0].id == "w1"
