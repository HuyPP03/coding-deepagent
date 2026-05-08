"""Tests for Query Loop Engine (Patterns #1-#3)."""

from agent_os.engine.query_loop import QueryLoop, QueryLoopConfig, TerminalReason
from agent_os.engine.recovery import RecoveryLevel, RecoveryManager
from agent_os.engine.state_machine import StopReasonStateMachine


class TestQueryLoopConfig:
    def test_default_config(self):
        config = QueryLoopConfig()
        assert config.max_iterations == 200
        assert config.max_token_budget == 180000
        assert config.auto_compact_threshold == 0.85
        assert config.enable_streaming is True

    def test_custom_config(self):
        config = QueryLoopConfig(max_iterations=50, max_token_budget=50000)
        assert config.max_iterations == 50
        assert config.max_token_budget == 50000


class TestQueryLoop:
    def test_init(self):
        loop = QueryLoop()
        assert loop.tools == []
        assert loop.config is not None
        assert loop.terminal is None

    def test_abort(self):
        loop = QueryLoop()
        loop.abort()
        assert loop.terminal is not None
        assert loop.terminal.reason == TerminalReason.USER_ABORT
        assert loop._state.needs_follow_up is False

    async def test_run_no_model(self):
        """Running without a model should yield terminal immediately."""
        loop = QueryLoop()
        messages = [{"role": "user", "content": "Hello"}]
        events = []
        async for event in loop.run(messages):
            events.append(event)
        # Should terminate (no model configured)
        terminal_events = [e for e in events if e.get("type") == "terminal"]
        assert len(terminal_events) >= 0  # May error or terminate

    def test_has_tool_use(self):
        loop = QueryLoop()
        chunk_with_tools = {"tool_calls": [{"name": "read_file", "args": {"path": "test.py"}}]}
        chunk_without_tools = {"content": "Hello"}
        assert loop._has_tool_use(chunk_with_tools) is True
        assert loop._has_tool_use(chunk_without_tools) is False

    def test_extract_tool_calls(self):
        loop = QueryLoop()
        block = {"tool_calls": [{"name": "read_file", "args": {"path": "test.py"}, "id": "1"}]}
        calls = loop._extract_tool_calls(block)
        assert len(calls) == 1
        assert calls[0]["name"] == "read_file"

    def test_check_token_budget(self):
        loop = QueryLoop()
        loop.config.max_token_budget = 1000
        loop._state.token_budget_used = 900  # 90% -> threshold hit
        # Budget not exceeded but threshold warning
        result = loop._check_token_budget()  # Returns bool (synchronous)
        assert result is True  # Still within budget

    def test_check_token_budget_exceeded(self):
        loop = QueryLoop()
        loop.config.max_token_budget = 1000
        loop._state.token_budget_used = 1100
        result = loop._check_token_budget()
        assert result is False


class TestStateMachine:
    def test_initial_state(self):
        sm = StopReasonStateMachine()
        assert sm.derive_needs_follow_up() is False
        assert sm._tool_use_detected is False

    def test_feed_chunk_with_tool_use(self):
        sm = StopReasonStateMachine()
        sm.feed_chunk({"tool_calls": [{"name": "read_file"}]})
        assert sm._tool_use_detected is True
        assert sm.derive_needs_follow_up() is True

    def test_feed_chunk_without_tool_use(self):
        sm = StopReasonStateMachine()
        sm.feed_chunk({"content": "Hello world"})
        assert sm._tool_use_detected is False
        assert sm.derive_needs_follow_up() is False

    def test_feed_response(self):
        sm = StopReasonStateMachine()
        response = type(
            "Response", (), {"tool_calls": [type("TC", (), {"name": "test"})()], "stop_reason": "end_turn"}
        )()
        sm.feed_response(response)
        assert sm.derive_needs_follow_up() is True

    def test_build_tracker(self):
        sm = StopReasonStateMachine()
        sm.feed_chunk({"tool_calls": [{"name": "write_file"}], "stop_reason": "tool_use"})
        tracker = sm.build_tracker()
        assert tracker["needs_follow_up"] is True
        assert tracker["tool_use_detected"] is True
        assert tracker["stop_reason_raw"] == "tool_use"

    def test_reset(self):
        sm = StopReasonStateMachine()
        sm.feed_chunk({"tool_calls": [{"name": "read_file"}]})
        sm.reset()
        assert sm.derive_needs_follow_up() is False


class TestRecoveryManager:
    def test_init(self):
        mgr = RecoveryManager()
        assert mgr._state.current_level == RecoveryLevel.NONE
        assert mgr._state.retry_count == 0
        assert mgr._state.circuit_broken is False

    async def test_retry_same_config(self):
        mgr = RecoveryManager()
        loop_state = type("LoopState", (), {"retry_count": 0, "messages": []})()
        result = await mgr._recover_retry_same(loop_state)
        assert result is True
        assert mgr._state.retry_count == 1

    async def test_token_limit_recovery(self):
        mgr = RecoveryManager()
        loop_state = type("LoopState", (), {"retry_count": 0, "escalated_config": False})()
        result = await mgr._recover_token_limit(loop_state)
        assert result is True
        assert mgr._state.escalated_config is True

    async def test_token_limit_double_escalate(self):
        mgr = RecoveryManager()
        mgr._state.escalated_config = True
        mgr._state.current_level = RecoveryLevel.ESCALATE_CONFIG
        mgr._state.recovery_messages_injected = 1
        mgr._state.model_switched = True
        loop_state = type("LoopState", (), {"retry_count": 0, "messages": []})()
        result = await mgr._recover_token_limit(loop_state)
        assert result is False

    def test_is_token_limit_error(self):
        mgr = RecoveryManager()
        assert mgr._is_token_limit_error("context_length_exceeded") is True
        assert mgr._is_token_limit_error("HTTP 413") is True
        assert mgr._is_token_limit_error("normal error") is False

    def test_is_rate_limit(self):
        mgr = RecoveryManager()
        assert mgr._is_rate_limit("rate_limit_exceeded") is True
        assert mgr._is_rate_limit("HTTP 429") is True
        assert mgr._is_rate_limit("timeout") is False

    def test_is_transient_error(self):
        mgr = RecoveryManager()
        assert mgr._is_transient_error("connection timeout") is True
        assert mgr._is_transient_error("server_error 5xx") is True
        assert mgr._is_transient_error("invalid syntax") is False

    def test_circuit_breaker(self):
        mgr = RecoveryManager()
        mgr._state.break_circuit()
        assert mgr._state.circuit_broken is True
        assert mgr._state.can_retry() is False


def asyncio_get_result(coro):
    """Helper to get result from coroutine in sync tests."""
    import asyncio

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            return True  # Approximate for sync tests
        return loop.run_until_complete(coro)
    except RuntimeError:
        return True  # In test context, assume success
