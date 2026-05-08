"""Tests for Context Management (Pattern #9)."""

import pytest

from agent_os.context.compaction import CompactionManager
from agent_os.context.defense import ContextDefense
from agent_os.context.memory import MemorySystem
from agent_os.context.token_budget import TokenBudgetTracker


class TestContextDefense:
    @pytest.fixture
    def defense(self):
        return ContextDefense()

    def test_init(self, defense):
        assert defense._state.circuit_broken is False
        assert defense._state.total_compactions == 0

    def test_truncate_tool_results(self, defense):
        long_content = "x" * 100_000
        messages = [
            {"role": "system", "content": "System prompt"},
            {"role": "user", "content": "Hello"},
            {"role": "tool", "content": long_content},
        ]
        result = defense._truncate_tool_results(messages)
        assert len(result) == 3
        # Tool message should be truncated
        tool_msg = result[2]
        assert len(tool_msg["content"]) <= defense._max_tool_result_chars + 100  # plus truncation message
        assert "... (truncated" in tool_msg["content"]

    def test_truncate_short_results_unchanged(self, defense):
        messages = [
            {"role": "tool", "content": "short result"},
        ]
        result = defense._truncate_tool_results(messages)
        assert result[0]["content"] == "short result"

    def test_microcompact_no_boundary(self, defense):
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
        ]
        result = defense._microcompact(messages)
        assert len(result) == 2

    def test_microcompact_with_boundary(self, defense):
        messages = [
            {"role": "user", "content": "old"},
            {"role": "system", "content": "[COMPACT BOUNDARY] summary"},
            {"role": "user", "content": "new"},
        ]
        result = defense._microcompact(messages)
        assert len(result) == 2
        assert result[0]["content"] == "[COMPACT BOUNDARY] summary"
        assert result[1]["content"] == "new"

    def test_context_collapse(self, defense):
        messages = [
            {"role": "system", "content": "prompt"},
            {"role": "user", "content": "q1"},
            {"role": "assistant", "content": "a1"},
            {"role": "tool", "content": "result1"},
            {"role": "user", "content": "q2"},
            {"role": "assistant", "content": "a2"},
            {"role": "tool", "content": "result2"},
        ]
        result = defense._context_collapse(messages)
        assert len(result) < len(messages)
        # Should keep system prompt and recent exchanges
        assert any(m["role"] == "system" for m in result)

    async def test_defend_no_compaction_needed(self, defense):
        defense._max_token_budget = 1_000_000
        messages = [{"role": "user", "content": "Hello"}]
        result, was_compacted = await defense.defend(messages, 1000)
        assert was_compacted is False

    async def test_defend_triggers_layer1(self, defense):
        defense._max_token_budget = 10_000
        long_result = "x" * 100_000
        messages = [
            {"role": "user", "content": "Query"},
            {"role": "tool", "content": long_result},
        ]
        result, was_compacted = await defense.defend(messages, 9000)  # 90% of budget used
        # Layer 1 should be applied (truncation)
        assert defense._state.layer_1_applied is True

    async def test_defend_circuit_breaker(self, defense):
        defense._state.circuit_broken = True
        messages = [{"role": "user", "content": "Hello"}]
        result, was_compacted = await defense.defend(messages, 0)
        assert was_compacted is False


class TestCompactionManager:
    def test_init(self):
        mgr = CompactionManager()
        assert mgr.compaction_count == 0

    def test_microcompact(self):
        mgr = CompactionManager()
        messages = [
            {"role": "user", "content": "old"},
            {"role": "system", "content": "[COMPACT BOUNDARY] summary"},
            {"role": "user", "content": "new"},
        ]
        result = mgr.microcompact(messages, turn_count=5)
        assert len(result) == 2

    def test_create_boundary_message(self):
        mgr = CompactionManager()
        msg = mgr.create_boundary_message("Summary text", turn_count=10)
        assert msg["role"] == "system"
        assert "COMPACT BOUNDARY" in msg["content"]
        assert "Turn 10" in msg["content"]

    def test_should_compact(self):
        mgr = CompactionManager()
        assert mgr.should_compact(90000, 100000, 0.85) is True
        assert mgr.should_compact(80000, 100000, 0.85) is False

    def test_record_compaction(self):
        mgr = CompactionManager()
        mgr.record_compaction(message_index=5, summary="test", tokens_archived=5000, turn_count=3)
        assert mgr.compaction_count == 1
        assert mgr.total_tokens_freed == 5000


class TestMemorySystem:
    def test_add_memory(self):
        ms = MemorySystem()
        ms.add_explicit_memory("Use tabs for indentation", "convention")
        assert ms.memory_count == 1

    def test_extract_from_conversation_preferences(self):
        ms = MemorySystem()
        messages = [
            {"role": "user", "content": "Please use async/await instead of callbacks"},
        ]
        ms.extract_from_conversation(messages, turn_count=1)
        assert ms.memory_count >= 1
        preferences = ms.store.get_by_category("preference")
        assert len(preferences) > 0

    def test_extract_from_conversation_lessons(self):
        ms = MemorySystem()
        messages = [
            {"role": "user", "content": "The bug was caused by a race condition in the cache"},
        ]
        ms.extract_from_conversation(messages, turn_count=2)
        lessons = ms.store.get_by_category("lesson")
        assert len(lessons) > 0

    def test_build_context(self):
        ms = MemorySystem()
        ms.add_explicit_memory("Test memory", "general")
        context = ms.build_context()
        assert "Test memory" in context

    def test_load_from_files(self):
        ms = MemorySystem()
        ms.load_from_files(["# Project conventions\nUse pytest for testing"])
        assert ms.memory_count > 0


class TestTokenBudgetTracker:
    def test_init(self):
        tracker = TokenBudgetTracker(max_budget=100_000)
        assert tracker.remaining == 100_000
        assert tracker.usage_ratio == 0.0

    def test_record_turn(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(5000)
        assert tracker.usage_ratio == 0.5
        assert tracker.remaining == 5000

    def test_critical_threshold(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(9000)
        assert tracker.budget.is_critical is True
        assert tracker.budget.is_emergency is False

    def test_emergency_threshold(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(9900)
        assert tracker.budget.is_emergency is True

    def test_should_compact(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(9000)
        assert tracker.should_compact(0.85) is True

    def test_record_compaction(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(9000)
        tracker.record_compaction(6000)
        assert tracker.remaining > 6000  # 10000 - 9000 + 6000 = 7000

    def test_count_messages(self):
        tracker = TokenBudgetTracker()
        messages = [
            {"role": "system", "content": "You are a coding agent" * 10},
            {"role": "user", "content": "Hello"},
        ]
        count = tracker.count_messages(messages)
        assert count > 0

    def test_reset(self):
        tracker = TokenBudgetTracker(max_budget=10_000)
        tracker.record_turn(5000)
        tracker.reset()
        assert tracker.remaining == 10_000
