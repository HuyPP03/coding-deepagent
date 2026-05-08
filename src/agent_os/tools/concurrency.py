"""Concurrency-Safe Partitioning (Pattern #4).

Implements the tool call partitioning algorithm from Claude Code's
toolOrchestration.ts:91-120.

Algorithm:
  1. Each tool declares is_concurrency_safe(input) per-invocation
  2. Default is exclusive (False) — safe-by-default
  3. Greedy grouping: consecutive SAFE tools are batched together
  4. EXCLUSIVE tools break batches and run serially

Result: an ordered list of batches, where each batch is [SAFE, SAFE, ...]
or [EXCLUSIVE]. Concurrent batches can run in parallel within themselves.
Serial batches run one at a time, in order.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent_os.tools.base import AgentTool


@dataclass
class ToolCall:
    """A single tool invocation request from the LLM."""

    name: str
    args: dict[str, Any] = field(default_factory=dict)
    tool_call_id: str = ""


@dataclass
class PartitionBatch:
    """A batch of tool calls that can be executed together.

    - If is_concurrent=True: all tools in the batch run in parallel
    - If is_concurrent=False: the single tool runs serially
    """

    calls: list[ToolCall]
    is_concurrent: bool

    @property
    def size(self) -> int:
        return len(self.calls)


class ConcurrencyPartitioner:
    """Partitions tool calls into concurrent and serial batches.

    Usage:
        partitioner = ConcurrencyPartitioner(tools=[tool1, tool2, ...])
        batches = partitioner.partition(tool_calls)
        for batch in batches:
            if batch.is_concurrent:
                results = await asyncio.gather(*[execute(c) for c in batch.calls])
            else:
                results = [await execute(batch.calls[0])]
    """

    def __init__(self, tools: list[AgentTool], max_concurrent: int = 10) -> None:
        self._tools = {t.name: t for t in tools}
        self._max_concurrent = max_concurrent

    def partition(self, calls: list[ToolCall]) -> list[PartitionBatch]:
        """Greedy partition: group consecutive SAFE calls, drop EXCLUSIVE calls.

        Returns ordered list of batches. Execution order matters
        because of context modifier dependencies (Pattern #6).
        """
        batches: list[PartitionBatch] = []
        current_safe_batch: list[ToolCall] = []

        for call in calls:
            tool = self._tools.get(call.name)
            is_safe = tool is not None and tool.is_concurrency_safe(call.args)

            if is_safe:
                current_safe_batch.append(call)
                # Cap concurrent batch size
                if len(current_safe_batch) >= self._max_concurrent:
                    batches.append(PartitionBatch(calls=list(current_safe_batch), is_concurrent=True))
                    current_safe_batch = []
            else:
                # Flush pending safe batch first
                if current_safe_batch:
                    batches.append(PartitionBatch(calls=list(current_safe_batch), is_concurrent=True))
                    current_safe_batch = []
                # Then add the exclusive call
                batches.append(PartitionBatch(calls=[call], is_concurrent=False))

        # Flush remaining safe batch
        if current_safe_batch:
            batches.append(PartitionBatch(calls=list(current_safe_batch), is_concurrent=True))

        return batches

    def register_tool(self, tool: AgentTool) -> None:
        """Register a tool for partitioning decisions."""
        self._tools[tool.name] = tool
