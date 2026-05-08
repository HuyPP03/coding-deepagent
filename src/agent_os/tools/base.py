"""Base tool class with concurrency-safe declaration (Pattern #4).

Every tool must self-declare whether it is safe for concurrent execution
via is_concurrency_safe(input) — safe-by-default (returns False).

Pattern #4 rationale:
  - Default is exclusive (False): safe-by-default, no accidental races
  - Per-invocation decision: tool decides based on actual input, not
    a hardcoded category. E.g., Bash("cat file") is safe, Bash("npm install") is exclusive
  - Categories are not hardcoded — the tool decides at runtime based on input analysis
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class ToolConcurrency(Enum):
    """Concurrency classification for a tool invocation."""

    SAFE = auto()  # Can run in parallel with other SAFE tools
    EXCLUSIVE = auto()  # Must run serially, no parallel siblings


@dataclass
class ToolResult:
    """Standardized result from a tool execution.

    Pattern #6: may carry a context_modifier callback instead of
    mutating global state directly.
    """

    content: str = ""
    error: str | None = None
    file_written: str | None = None
    context_modifier: Callable[[dict[str, Any]], dict[str, Any]] | None = None

    @property
    def success(self) -> bool:
        return self.error is None


class AgentTool:
    """Base class for all agent tools.

    Subclasses must define:
      - name: str — unique tool identifier
      - description: str — what the tool does (for the LLM)
      - parameters: dict — JSON Schema for tool input arguments
      - is_concurrency_safe(input) -> bool — runtime concurrency decision
      - execute(input) -> ToolResult — the tool logic
    """

    name: str = ""
    description: str = ""
    parameters: dict[str, Any] = {}

    def is_concurrency_safe(self, input_data: dict[str, Any]) -> bool:
        """Pattern #4: declare whether this invocation is safe to run in parallel.

        Override in subclasses. Default: EXCLUSIVE (safe-by-default).
        A tool can inspect the actual input to decide:
          - Bash("cat file.txt") → SAFE
          - Bash("rm -rf /") → EXCLUSIVE
        """
        return False

    async def ainvoke(self, input_data: dict[str, Any]) -> ToolResult:
        """Async entry point for tool execution.

        Calls execute() by default. Override for native async tools.
        """
        return await self.execute(input_data)

    async def execute(self, input_data: dict[str, Any]) -> ToolResult:
        """Execute the tool and return a ToolResult.

        Override in subclasses with the actual tool logic.
        """
        raise NotImplementedError(f"Tool '{self.name}' must implement execute()")

    def to_openai_tool_spec(self) -> dict[str, Any]:
        """Convert to OpenAI function calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def __repr__(self) -> str:
        return f"AgentTool(name='{self.name}')"


def tool(
    name: str | None = None,
    description: str | None = None,
    concurrency_safe: bool = False,
) -> Callable:
    """Decorator to create an AgentTool from a function.

    Usage:
        @tool(name="get_weather", concurrency_safe=True)
        def get_weather(city: str) -> str:
            '''Get the weather for a city.'''
            return f"It's always sunny in {city}!"
    """

    def decorator(func: Callable) -> AgentTool:
        sig = inspect.signature(func)
        doc = func.__doc__ or ""
        _name = name or func.__name__
        _description = description or doc.strip().split("\n")[0]

        class FunctionTool(AgentTool):
            tool_name = _name
            tool_description = _description

            # Build JSON Schema from function signature
            tool_parameters = {
                "type": "object",
                "properties": {},
                "required": [],
            }
            for param_name, param in sig.parameters.items():
                param_type = "string"
                if param.annotation is int:
                    param_type = "integer"
                elif param.annotation is float:
                    param_type = "number"
                elif param.annotation is bool:
                    param_type = "boolean"
                tool_parameters["properties"][param_name] = {"type": param_type, "description": ""}
                if param.default is inspect.Parameter.empty:
                    tool_parameters["required"].append(param_name)

            @property
            def name(self) -> str:
                return self.tool_name

            @property
            def description(self) -> str:
                return self.tool_description

            @property
            def parameters(self) -> dict[str, Any]:
                return self.tool_parameters

            def is_concurrency_safe(self, input_data: dict[str, Any]) -> bool:
                return concurrency_safe

            async def execute(self, input_data: dict[str, Any]) -> ToolResult:
                try:
                    if inspect.iscoroutinefunction(func):
                        result = await func(**input_data)
                    else:
                        result = func(**input_data)
                    return ToolResult(content=str(result))
                except Exception as e:
                    return ToolResult(error=str(e))

        return FunctionTool()

    return decorator
