"""Shell execution tool — run commands in sandbox or local environment.

Wraps subprocess execution with safety checks. When a sandbox backend
is configured, commands run in the isolated sandbox. Otherwise, they
run on the host with permission checks (Pipeline 6).

Concurrency:
  - EXCLUSIVE: always — shell commands mutate system state and must
    run serially to avoid race conditions.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from agent_os.config import get_settings
from agent_os.tools.base import AgentTool, ToolResult

logger = logging.getLogger(__name__)


class ShellTool(AgentTool):
    """Execute shell commands with sandbox support.

    Always EXCLUSIVE — never safe for concurrent execution.
    Commands are classified by the Permission pipeline before execution.
    """

    name = "execute"
    description = (
        "Execute a shell command in the working environment. "
        "Use for running tests, builds, git operations, package managers, "
        "and any system tasks. Commands run with a 120-second timeout."
    )
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute.",
            },
            "working_dir": {
                "type": "string",
                "description": "Working directory for the command. Default: project root.",
            },
        },
        "required": ["command"],
    }

    def __init__(self, sandbox=None) -> None:
        super().__init__()
        self._sandbox = sandbox

    def is_concurrency_safe(self, input_data: dict[str, Any]) -> bool:
        """Shell commands are always EXCLUSIVE."""
        return False

    async def execute(self, input_data: dict[str, Any]) -> ToolResult:
        command = input_data.get("command", "")
        working_dir = input_data.get("working_dir", ".")

        if not command.strip():
            return ToolResult(error="Empty command")

        # If sandbox is available, delegate to it
        if self._sandbox:
            return await self._execute_in_sandbox(command, working_dir)

        return await self._execute_local(command, working_dir)

    async def _execute_local(self, command: str, working_dir: str) -> ToolResult:
        """Execute command on the host machine."""
        settings = get_settings()
        timeout = settings.model.timeout

        try:
            cwd = Path(working_dir).resolve()

            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(cwd),
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout,
            )

            output_parts = []
            if stdout:
                output_parts.append(stdout.decode("utf-8", errors="replace").strip())
            if stderr:
                output_parts.append(f"[stderr]\n{stderr.decode('utf-8', errors='replace').strip()}")

            output = "\n".join(output_parts).strip() or "(no output)"

            if process.returncode != 0:
                return ToolResult(
                    content=output,
                    error=f"Command exited with code {process.returncode}",
                )

            return ToolResult(content=output)

        except TimeoutError:
            return ToolResult(error=f"Command timed out after {timeout}s: {command[:100]}")
        except Exception as e:
            return ToolResult(error=f"Command execution failed: {e}")

    async def _execute_in_sandbox(self, command: str, working_dir: str) -> ToolResult:
        """Execute command in a sandbox backend."""
        try:
            result = await self._sandbox.execute(command, cwd=working_dir)
            return ToolResult(content=result)
        except Exception as e:
            return ToolResult(error=f"Sandbox execution failed: {e}")
