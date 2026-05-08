"""Tests for Tool Orchestration (Patterns #4-#6)."""

import pytest

from agent_os.tools.base import AgentTool, ToolResult
from agent_os.tools.concurrency import ConcurrencyPartitioner, ToolCall
from agent_os.tools.context_modifier import ContextModifierChain, ToolContext
from agent_os.tools.streaming_executor import StreamingToolExecutor, ToolExecutionState

# --- Test tools ---


class SafeTool(AgentTool):
    name = "safe_tool"
    description = "A concurrency-safe tool"
    parameters = {"type": "object", "properties": {}}

    def is_concurrency_safe(self, input_data):
        return True

    async def execute(self, input_data):
        return ToolResult(content="safe result")


class ExclusiveTool(AgentTool):
    name = "exclusive_tool"
    description = "An exclusive tool"
    parameters = {"type": "object", "properties": {}}

    def is_concurrency_safe(self, input_data):
        return False

    async def execute(self, input_data):
        return ToolResult(content="exclusive result")


class FailingTool(AgentTool):
    name = "failing_tool"
    description = "A tool that fails"
    parameters = {"type": "object", "properties": {}}

    def is_concurrency_safe(self, input_data):
        return True

    async def execute(self, input_data):
        raise RuntimeError("Simulated failure")


# --- Concurrency Partitioner Tests ---


class TestConcurrencyPartitioner:
    def test_empty_calls(self):
        partitioner = ConcurrencyPartitioner([SafeTool(), ExclusiveTool()])
        batches = partitioner.partition([])
        assert len(batches) == 0

    def test_single_safe_call(self):
        partitioner = ConcurrencyPartitioner([SafeTool(), ExclusiveTool()])
        calls = [ToolCall(name="safe_tool", args={})]
        batches = partitioner.partition(calls)
        assert len(batches) == 1
        assert batches[0].is_concurrent is True
        assert batches[0].size == 1

    def test_single_exclusive_call(self):
        partitioner = ConcurrencyPartitioner([SafeTool(), ExclusiveTool()])
        calls = [ToolCall(name="exclusive_tool", args={})]
        batches = partitioner.partition(calls)
        assert len(batches) == 1
        assert batches[0].is_concurrent is False
        assert batches[0].size == 1

    def test_mixed_calls(self):
        partitioner = ConcurrencyPartitioner([SafeTool(), ExclusiveTool()])
        calls = [
            ToolCall(name="safe_tool", args={}),
            ToolCall(name="safe_tool", args={}),
            ToolCall(name="exclusive_tool", args={}),
            ToolCall(name="safe_tool", args={}),
        ]
        batches = partitioner.partition(calls)
        # Expected: [safe,safe] concurrent, [exclusive] serial, [safe] concurrent
        assert len(batches) == 3
        assert batches[0].is_concurrent is True
        assert batches[0].size == 2
        assert batches[1].is_concurrent is False
        assert batches[2].is_concurrent is True

    def test_max_concurrent_cap(self):
        partitioner = ConcurrencyPartitioner([SafeTool()], max_concurrent=2)
        calls = [
            ToolCall(name="safe_tool", args={}),
            ToolCall(name="safe_tool", args={}),
            ToolCall(name="safe_tool", args={}),
        ]
        batches = partitioner.partition(calls)
        # Should split into 2 concurrent batches due to max_concurrent=2
        assert len(batches) == 2
        assert batches[0].size == 2
        assert batches[1].size == 1

    def test_unknown_tool_treated_exclusive(self):
        partitioner = ConcurrencyPartitioner([SafeTool()])
        calls = [ToolCall(name="unknown_tool", args={})]
        batches = partitioner.partition(calls)
        assert len(batches) == 1
        assert batches[0].is_concurrent is False  # Unknown -> exclusive (safe default)

    def test_register_tool(self):
        partitioner = ConcurrencyPartitioner([])
        partitioner.register_tool(SafeTool())
        calls = [ToolCall(name="safe_tool", args={})]
        batches = partitioner.partition(calls)
        assert batches[0].is_concurrent is True


# --- Streaming Executor Tests ---


class TestStreamingToolExecutor:
    @pytest.fixture
    def executor(self):
        return StreamingToolExecutor([SafeTool(), ExclusiveTool(), FailingTool()])

    def test_enqueue(self, executor):
        call = executor.enqueue("safe_tool", {"arg": "value"}, "call-1")
        assert call.name == "safe_tool"
        assert call.state == ToolExecutionState.QUEUED
        assert call.tool_call_id == "call-1"

    async def test_execute_safe_tool(self, executor):
        executor.enqueue("safe_tool", {}, "1")
        results = await executor.execute_all()
        assert len(results) == 1
        assert results[0].state == ToolExecutionState.COMPLETED
        assert results[0].result.success is True
        assert results[0].result.content == "safe result"

    async def test_execute_exclusive_tool(self, executor):
        executor.enqueue("exclusive_tool", {}, "1")
        results = await executor.execute_all()
        assert results[0].state == ToolExecutionState.COMPLETED

    async def test_execute_unknown_tool(self, executor):
        executor.enqueue("nonexistent", {}, "1")
        results = await executor.execute_all()
        assert results[0].state == ToolExecutionState.FAILED
        assert "Unknown tool" in results[0].error

    async def test_execute_failing_tool(self, executor):
        executor.enqueue("failing_tool", {}, "1")
        results = await executor.execute_all()
        assert results[0].state == ToolExecutionState.FAILED

    def test_get_results(self, executor):
        executor.enqueue("safe_tool", {}, "1")
        # Can't execute in sync context, but get_results with empty queue is safe
        results = executor.get_results()
        assert isinstance(results, list)

    def test_reset(self, executor):
        executor.enqueue("safe_tool", {}, "1")
        executor.reset()
        assert len(executor._queue) == 0


# --- Context Modifier Tests ---


class TestContextModifier:
    def test_initial_context(self):
        ctx = ToolContext()
        assert ctx.working_directory == "."
        assert ctx.current_branch == "main"
        assert ctx.recent_files == []

    def test_copy_with(self):
        ctx = ToolContext()
        new_ctx = ctx.copy_with(working_directory="/tmp")
        assert new_ctx.working_directory == "/tmp"
        assert ctx.working_directory == "."  # Original unchanged

    def test_apply_modifier(self):
        ctx = ToolContext()

        def modifier(d):
            return {
                "working_directory": d["working_directory"],
                "current_branch": "feature-x",
                "recent_files": d["recent_files"],
                "permissions": d["permissions"],
                "custom": d["custom"],
            }

        new_ctx = ctx.apply_modifier(modifier)
        assert new_ctx.current_branch == "feature-x"
        assert ctx.current_branch == "main"

    def test_modifier_chain_add_exclusive(self):
        chain = ContextModifierChain()

        def modifier(d):
            return {**d, "working_directory": "/new"}

        chain.add_modifier(modifier, is_exclusive=True)
        ctx = ToolContext()
        result = chain.apply(ctx)
        assert result.working_directory == "/new"

    def test_modifier_chain_exclude_concurrent(self):
        chain = ContextModifierChain()

        def modifier(d):
            return {**d, "working_directory": "/concurrent"}

        chain.add_modifier(modifier, is_exclusive=False)
        ctx = ToolContext()
        result = chain.apply(ctx)
        assert result.working_directory == "."  # Unchanged (concurrent modifier ignored)

    def test_modifier_chain_clear(self):
        chain = ContextModifierChain()
        chain.add_modifier(lambda d: d, is_exclusive=True)
        chain.clear()
        assert len(chain._modifiers) == 0
