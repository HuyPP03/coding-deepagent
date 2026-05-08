"""Query Loop — the heart of the agentic OS (Pattern #1).

Implements an async generator `while True` loop with 4 phases:
  1. Context Assembly — build system prompt, check token budget
  2. Stream API Call — call LLM with streaming
  3. Tool Execution — execute tool calls, apply context modifiers
  4. Stop or Continue — decide next iteration or terminate

Pattern #1: Async Generator as Control Flow
- Pull-based semantics: consumer controls speed via `anext()` / `async for`
- Cancelable: call `aclose()` to abort the loop immediately
- Composable: use `yield*` to delegate to sub-loops
- Each yield pushes a message/event to the consumer (UI layer)

Ref: Claude Code query.ts:219-241 — the original production pattern.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

from agent_os.config import get_settings

logger = logging.getLogger(__name__)


class LoopPhase(Enum):
    """The four phases of each query loop iteration."""

    CONTEXT_ASSEMBLY = auto()
    STREAM_API_CALL = auto()
    TOOL_EXECUTION = auto()
    STOP_OR_CONTINUE = auto()


class TerminalReason(Enum):
    """Why the query loop terminated."""

    COMPLETED = "completed"
    USER_ABORT = "user_abort"
    MAX_TOKENS = "max_tokens"
    COST_THRESHOLD = "cost_threshold"
    MAX_ITERATIONS = "max_iterations"
    ERROR = "error"


@dataclass
class Terminal:
    """Return value when the async generator finishes."""

    reason: TerminalReason
    message: str = ""
    turn_count: int = 0


@dataclass
class LoopState:
    """Mutable state carried across query loop iterations."""

    messages: list[dict[str, Any]] = field(default_factory=list)
    turn_count: int = 0
    needs_follow_up: bool = True
    retry_count: int = 0
    token_budget_used: int = 0
    transition_reason: str = "initial"

    def reset_retry(self) -> None:
        self.retry_count = 0


@dataclass
class QueryLoopConfig:
    """Configuration for the query loop."""

    max_iterations: int = 200
    max_token_budget: int = 180000
    auto_compact_threshold: float = 0.85
    enable_streaming: bool = True

    @classmethod
    def from_settings(cls) -> QueryLoopConfig:
        s = get_settings()
        return cls(
            max_token_budget=s.context.max_token_budget,
            auto_compact_threshold=s.context.auto_compact_threshold,
            enable_streaming=s.model.streaming,
        )


class QueryLoop:
    """Async generator query loop — the central execution engine.

    Usage:
        loop = QueryLoop(model=my_model, tools=[...])
        async for event in loop.run(initial_messages):
            # event is a dict: {"type": "message"|"tool_call"|"status", ...}
            print(event)
        # After loop ends, loop.terminal contains the termination reason
    """

    def __init__(
        self,
        model: Any = None,
        tools: list[Any] | None = None,
        config: QueryLoopConfig | None = None,
    ) -> None:
        self.model = model
        self.tools = tools or []
        self.config = config or QueryLoopConfig.from_settings()
        self.terminal: Terminal | None = None
        self._state: LoopState = LoopState()

    async def run(
        self,
        messages: list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Execute the query loop as an async generator.

        Yields events for each phase: assembly start, streaming chunks,
        tool calls and results, and finally a terminal event.
        """
        self._state = LoopState(messages=list(messages))

        while self._state.turn_count < self.config.max_iterations:
            # === Phase 1: Context Assembly ===
            yield {"type": "phase", "phase": "context_assembly", "turn": self._state.turn_count}

            if not self._check_token_budget():
                break

            # === Phase 2: Stream API Call ===
            yield {"type": "phase", "phase": "stream_api_call", "turn": self._state.turn_count}

            has_tool_calls = False
            tool_blocks: list[dict[str, Any]] = []

            try:
                if self.config.enable_streaming and hasattr(self.model, "astream"):
                    async for chunk in self.model.astream(self._state.messages):
                        yield {"type": "stream_chunk", "data": chunk}
                        # Pattern #2: detect tool_use blocks in stream
                        if self._has_tool_use(chunk):
                            has_tool_calls = True
                            tool_blocks.append(chunk)
                else:
                    response = await self.model.ainvoke(self._state.messages)
                    yield {"type": "message", "data": response}
                    has_tool_calls = self._has_tool_use(response)
                    if has_tool_calls:
                        tool_blocks.append(response)
            except Exception as exc:
                logger.error("API call failed: %s", exc)
                yield {"type": "error", "error": str(exc), "phase": "stream_api_call"}
                # Escalate to recovery (Pattern #3)
                if not await self._attempt_recovery(exc):
                    break
                continue

            self._state.needs_follow_up = has_tool_calls

            # === Phase 3: Tool Execution ===
            if has_tool_calls and tool_blocks:
                yield {"type": "phase", "phase": "tool_execution", "turn": self._state.turn_count}
                try:
                    tool_results = await self._execute_tools(tool_blocks)
                    for result in tool_results:
                        yield {"type": "tool_result", "data": result}

                    # Inject tool results as user messages for the next iteration
                    self._state.messages.extend(tool_results)
                except Exception as exc:
                    logger.error("Tool execution failed: %s", exc)
                    yield {"type": "error", "error": str(exc), "phase": "tool_execution"}

            # === Phase 4: Stop or Continue ===
            # Pattern #2: use derived needs_follow_up, not API stop_reason
            if not self._state.needs_follow_up:
                self.terminal = Terminal(
                    reason=TerminalReason.COMPLETED,
                    message="Task completed",
                    turn_count=self._state.turn_count,
                )
                yield {"type": "terminal", "reason": self.terminal.reason.value}
                return

            self._state.turn_count += 1
            self._state.transition_reason = "next_turn"

        # Max iterations reached
        self.terminal = Terminal(
            reason=TerminalReason.MAX_ITERATIONS,
            message=f"Reached max iterations ({self.config.max_iterations})",
            turn_count=self._state.turn_count,
        )
        yield {"type": "terminal", "reason": self.terminal.reason.value}

    def _check_token_budget(self) -> bool:
        """Check if we have enough token budget for another iteration."""
        if self._state.token_budget_used >= self.config.max_token_budget * self.config.auto_compact_threshold:
            logger.warning(
                "Token budget threshold reached: %s/%s", self._state.token_budget_used, self.config.max_token_budget
            )
            # This would trigger auto-compact (Pattern #9) — handled by context module
        return self._state.token_budget_used < self.config.max_token_budget

    async def _execute_tools(self, tool_blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Execute tool calls and return results as user messages.

        In production, this delegates to Tool Orchestration (Pipeline 3)
        for concurrency partitioning (Pattern #4) and streaming execution (Pattern #5).
        """
        results: list[dict[str, Any]] = []
        for block in tool_blocks:
            for tool_call in self._extract_tool_calls(block):
                for tool in self.tools:
                    if getattr(tool, "name", None) == tool_call.get("name"):
                        try:
                            result = await tool.ainvoke(tool_call.get("args", {}))
                            results.append(
                                {
                                    "role": "tool",
                                    "content": str(result),
                                    "tool_call_id": tool_call.get("id", ""),
                                }
                            )
                        except Exception as exc:
                            results.append(
                                {
                                    "role": "tool",
                                    "content": f"Error: {exc}",
                                    "tool_call_id": tool_call.get("id", ""),
                                }
                            )
        return results

    async def _attempt_recovery(self, error: Exception) -> bool:
        """Pattern #3: Escalating recovery.

        Levels:
          1. Retry same config (up to 3 times)
          2. Switch to fallback model
          3. Surface error to user

        Returns True if recovery succeeded, False if loop should terminate.
        """
        from agent_os.engine.recovery import RecoveryManager

        recovery = RecoveryManager()
        return await recovery.attempt_recovery(self._state, error)

    # --- Helpers ---

    def _has_tool_use(self, chunk: Any) -> bool:
        """Pattern #2: detect tool_use by inspecting actual content."""
        if isinstance(chunk, dict):
            return "tool_calls" in chunk and bool(chunk["tool_calls"])
        if hasattr(chunk, "tool_calls"):
            return bool(chunk.tool_calls)
        return False

    def _extract_tool_calls(self, block: Any) -> list[dict[str, Any]]:
        """Extract tool call dicts from a response block."""
        if isinstance(block, dict):
            return block.get("tool_calls", [])
        if hasattr(block, "tool_calls"):
            return [
                {"name": tc.get("name") or tc.name, "args": tc.get("args") or tc.args, "id": tc.get("id") or tc.id}
                for tc in block.tool_calls
                if tc
            ]
        return []

    def abort(self) -> None:
        """Cancel the loop. Call from consumer (UI layer)."""
        self.terminal = Terminal(reason=TerminalReason.USER_ABORT, message="Aborted by user")
        self._state.needs_follow_up = False
