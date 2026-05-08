"""Shell-in-Prompt — Pattern #12.

Skills embed `!`command`` syntax in their SKILL.md markdown body.
Shell commands are executed BEFORE the skill prompt is injected into
the agent's context, and the output replaces the command inline.

Pattern #12 rationale:
  - Skills can provide dynamic context (e.g., git branch, project structure)
  - Shell commands run at skill injection time, not at skill definition time
  - Output is captured and substituted inline in the prompt
  - Enables "Environment-aware prompts" — e.g., "On branch
    `!`git branch --show-current``, do X"

Security: shell commands in skills run with the same permissions as
regular tool invocations. Dangerous patterns are blocked by the
permission pipeline (Pattern #10).
"""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from agent_os.skills.base import Skill

logger = logging.getLogger(__name__)


class ShellInjector:
    """Preprocesses SKILL.md body, executing inline shell commands.

    Finds `!`command`` patterns in the SKILL.md body, executes them,
    and replaces the pattern with the command's stdout output.

    Supported syntax:
      `!`command``              — basic shell command
      `!`shell command``        — alias for `!`command``
      `!`command 2>/dev/null``  — commands with redirects

    Usage:
        injector = ShellInjector()
        processed_body = await injector.inject(skill)
    """

    # Pattern to match `!`...`` inline shell commands
    INLINE_SHELL_PATTERN = re.compile(r"`!`(.+?)``")

    def __init__(self) -> None:
        self._cache: dict[str, str] = {}  # Cache command outputs

    async def inject(self, skill: Skill) -> Skill:
        """Process a skill's body, executing inline shell commands.

        Returns a new Skill with the processed body (original unchanged).
        """
        if not skill.body:
            return skill

        body = skill.body
        matches = self.INLINE_SHELL_PATTERN.findall(body)

        if not matches:
            return skill

        # Execute each command and collect results
        replacements: dict[str, str] = {}
        for command in matches:
            command = command.strip()
            if not command:
                continue

            output = await self._execute_command(command)
            pattern = f"`!`{command}``"
            replacements[pattern] = output

        # Apply replacements in order
        processed_body = body
        for pattern, output in replacements.items():
            processed_body = processed_body.replace(pattern, output, 1)

        # Return a copy with processed body
        return Skill(
            name=skill.name,
            description=skill.description,
            path=skill.path,
            skill_dir=skill.skill_dir,
            license_info=skill.license_info,
            compatibility=skill.compatibility,
            metadata=skill.metadata,
            allowed_tools=skill.allowed_tools,
            body=processed_body,
        )

    async def _execute_command(self, command: str) -> str:
        """Execute a shell command and return its output.

        Results are cached — same command returns cached output.
        """
        cache_key = command.strip()

        if cache_key in self._cache:
            return self._cache[cache_key]

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(Path.cwd()),
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=10,
            )

            output = stdout.decode("utf-8", errors="replace").strip()

            if process.returncode != 0:
                err = stderr.decode("utf-8", errors="replace").strip()
                output = f"(command failed: {err})" if err else "(command failed)"

            self._cache[cache_key] = output
            return output

        except TimeoutError:
            return "(command timed out)"
        except Exception as exc:
            return f"(command error: {exc})"

    def clear_cache(self) -> None:
        """Clear the command output cache."""
        self._cache = {}
