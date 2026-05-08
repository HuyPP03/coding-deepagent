"""Todo/Planning tool — write_todos for task decomposition.

Maps to the deepagents built-in write_todos tool but with explicit
concurrency declaration and Vibecode TIP pipeline integration.

The agent uses this tool to:
  1. Break down complex tasks into discrete steps
  2. Track progress (pending → in_progress → completed)
  3. Adapt plans as new information emerges
"""

from __future__ import annotations

import json
import logging

from agent_os.tools.base import tool

logger = logging.getLogger(__name__)


@tool(name="write_todos", concurrency_safe=False)
async def write_todos(todos: str, merge: bool = False) -> str:
    """Create and manage a structured task list.

    Use this tool to break down complex coding tasks into discrete steps,
    track progress, and adapt plans as you learn more.

    Args:
        todos: JSON string of todo items. Each item has:
               - id: Unique identifier string
               - content: Description of the task
               - status: One of pending, in_progress, completed, cancelled
        merge: If true, merge with existing todos (update by id).
               If false, replace all todos.

    Returns:
        Formatted summary of the current todo list.
    """
    try:
        items = json.loads(todos)
        if not isinstance(items, list):
            return "Error: todos must be a JSON array of items"

        # Validate and format
        statuses = {"pending": 0, "in_progress": 0, "completed": 0, "cancelled": 0}
        lines = ["## Task List\n"]

        for idx, item in enumerate(items, 1):
            if not isinstance(item, dict):
                return f"Error: Item {idx} is not a valid object"

            item_id = item.get("id", f"task_{idx}")
            content = item.get("content", "(no description)")
            status = item.get("status", "pending")

            if status not in statuses:
                return f"Error: Invalid status '{status}' for item '{item_id}'"

            statuses[status] += 1

            icon = {"pending": "[]", "in_progress": "[~]", "completed": "[x]", "cancelled": "[-]"}.get(status, "[]")
            lines.append(f"- {icon} [{status.upper()}] {content}")

        total = sum(statuses.values())
        lines.append(f"\n*{statuses['completed']}/{total} completed*")

        return "\n".join(lines)

    except json.JSONDecodeError as e:
        return f"Error parsing todos JSON: {e}"
    except Exception as e:
        return f"Error: {e}"
