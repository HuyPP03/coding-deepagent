"""Streaming Tool Execution (Pattern #5).

Executes tools immediately as tool_use blocks arrive from the LLM stream,
rather than waiting for the complete response.

Pattern #5 rationale:
  - Do not wait for the LLM response to finish
  - Start execution as each tool_use block arrives
  - Results are buffered and yielded in order
  - Sibling abort: only critical failures (Bash, FileWrite) cancel siblings,
    independent tools (Read, Grep) failing do not cancel each other

4-state internal machine per tool:
  queued → executing → completed → yielded
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any

from agent_os.tools.base import AgentTool, ToolResult

logger = logging.getLogger(__name__)


class ToolExecutionState(Enum):
    """Internal state machine for a streaming tool execution."""

    QUEUED = auto()  # Tool call received, not yet started
    EXECUTING = auto()  # Tool is running
    COMPLETED = auto()  # Tool finished, result ready
    YIELDED = auto()  # Result has been yielded to consumer
    FAILED = auto()  # Tool execution failed
    ABORTED = auto()  # Sibling abort due to critical failure


@dataclass
class QueuedToolCall:
    """A tool call with its execution state."""

    name: str
    args: dict[str, Any]
    tool_call_id: str = ""
    state: ToolExecutionState = ToolExecutionState.QUEUED
    result: ToolResult | None = None
    error: str | None = None


class StreamingToolExecutor:
    """Executes tools as tool_use blocks arrive from the LLM stream.

    Pattern #5: Start execution immediately, don't wait for full response.
    Buffers results and yields them in the original order.
    """

    def __init__(self, tools: list[AgentTool]) -> None:
        self._tools = {t.name: t for t in tools}
        self._queue: list[QueuedToolCall] = []
        self._critical_tool_names = {"execute", "write_file", "edit_file", "git_commit", "delete_file"}

    def enqueue(self, name: str, args: dict[str, Any], tool_call_id: str = "") -> QueuedToolCall:
        """Add a tool call to the execution queue.

        Called for each tool_use block as it arrives from the stream.
        """
        call = QueuedToolCall(name=name, args=args, tool_call_id=tool_call_id)
        self._queue.append(call)
        return call

    async def execute_all(self) -> list[QueuedToolCall]:
        """Execute all queued tool calls and return results in order.

        Supports sibling abort: if a critical tool fails, remaining
        non-started tools in the same batch are aborted.
        """
        if not self._queue:
            return []

        critical_failed = False

        # Execute tools — in production this would use concurrency
        # partitioning (Pattern #4) to run SAFE tools in parallel
        for call in self._queue:
            if critical_failed:
                call.state = ToolExecutionState.ABORTED
                call.error = "Aborted due to critical tool failure"
                continue

            call.state = ToolExecutionState.EXECUTING
            tool = self._tools.get(call.name)

            if tool is None:
                call.state = ToolExecutionState.FAILED
                call.error = f"Unknown tool: {call.name}"
                logger.warning("Unknown tool called: %s", call.name)
                continue

            try:
                result = await tool.ainvoke(call.args)
                call.result = result
                call.state = ToolExecutionState.COMPLETED

                if not result.success and call.name in self._critical_tool_names:
                    critical_failed = True
                    logger.error("Critical tool %s failed, aborting siblings", call.name)
            except Exception as exc:
                call.state = ToolExecutionState.FAILED
                call.error = str(exc)
                logger.error("Tool %s execution failed: %s", call.name, exc)

                if call.name in self._critical_tool_names:
                    critical_failed = True

        return self._queue

    def get_results(self) -> list[dict[str, Any]]:
        """Get results as message dicts for the conversation.

        Must be called after execute_all().
        """
        results: list[dict[str, Any]] = []
        for call in self._queue:
            if call.result and call.result.success:
                results.append(
                    {
                        "role": "tool",
                        "content": call.result.content,
                        "tool_call_id": call.tool_call_id,
                        "name": call.name,
                    }
                )
            elif call.result and call.result.error:
                results.append(
                    {
                        "role": "tool",
                        "content": f"Error: {call.result.error}",
                        "tool_call_id": call.tool_call_id,
                        "name": call.name,
                    }
                )
            elif call.error:
                results.append(
                    {
                        "role": "tool",
                        "content": f"Error: {call.error}",
                        "tool_call_id": call.tool_call_id,
                        "name": call.name,
                    }
                )
        return results

    def reset(self) -> None:
        """Clear the queue for the next iteration."""
        self._queue = []
