"""Coding tools — filesystem operations (read, write, edit).

Provides the core file manipulation tools that agents use to interact
with the project's source code. These map to the deepagents built-in
filesystem tools but with custom concurrency declarations.

Concurrency:
  - read_file: SAFE (can run in parallel with other reads)
  - write_file: EXCLUSIVE (must run serially)
  - edit_file: EXCLUSIVE (must run serially)
"""

from __future__ import annotations

import difflib
from pathlib import Path

from agent_os.tools.base import tool


@tool(name="read_file", concurrency_safe=True)
async def read_file(path: str, start_line: int = 1, end_line: int = -1) -> str:
    """Read the contents of a file.

    Args:
        path: Path to the file to read (relative to project root or absolute).
        start_line: First line to read (1-indexed). Default: 1.
        end_line: Last line to read (1-indexed). -1 means read to end of file.

    Returns:
        The file contents with line numbers, or an error message.
    """
    try:
        file_path = Path(path).expanduser().resolve()
        if not file_path.exists():
            return f"Error: File not found: {path}"
        if file_path.is_dir():
            return f"Error: '{path}' is a directory, not a file"

        with open(file_path, encoding="utf-8") as f:
            lines = f.readlines()

        if end_line == -1:
            end_line = len(lines)

        # Clamp to valid range
        start_line = max(1, min(start_line, len(lines)))
        end_line = max(start_line, min(end_line, len(lines)))

        selected = lines[start_line - 1 : end_line]
        result_lines = []
        for i, line in enumerate(selected, start=start_line):
            result_lines.append(f"{i:6d}|{line.rstrip()}")

        return "\n".join(result_lines)
    except Exception as e:
        return f"Error reading file: {e}"


@tool(name="write_file", concurrency_safe=False)
async def write_file(path: str, content: str) -> str:
    """Write content to a file, creating it if it doesn't exist.

    Args:
        path: Path to the file to write (relative to project root or absolute).
        content: The content to write to the file.

    Returns:
        Success or error message.
    """
    try:
        file_path = Path(path).expanduser().resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return f"Successfully wrote {len(content)} characters to {path}"
    except Exception as e:
        return f"Error writing file: {e}"


@tool(name="edit_file", concurrency_safe=False)
async def edit_file(path: str, old_string: str, new_string: str) -> str:
    """Perform exact string replacement in an existing file.

    Args:
        path: Path to the file to edit.
        old_string: The exact text to replace (must match uniquely).
        new_string: The replacement text.

    Returns:
        A diff showing the change, or an error if old_string not found
        or matches multiple locations.
    """
    try:
        file_path = Path(path).expanduser().resolve()
        if not file_path.exists():
            return f"Error: File not found: {path}"

        with open(file_path, encoding="utf-8") as f:
            original = f.read()

        count = original.count(old_string)
        if count == 0:
            return f"Error: old_string not found in {path}"
        if count > 1:
            return f"Error: old_string matches {count} locations in {path}. Use more context to make it unique."

        modified = original.replace(old_string, new_string, 1)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(modified)

        # Generate a diff for the user
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            modified.splitlines(keepends=True),
            fromfile=f"a/{path}",
            tofile=f"b/{path}",
        )
        diff_text = "".join(diff)

        return f"Edited {path}:\n\n{diff_text}"
    except Exception as e:
        return f"Error editing file: {e}"


@tool(name="ls", concurrency_safe=True)
async def ls(path: str = ".") -> str:
    """List files and directories in a given path.

    Args:
        path: Directory to list. Default: current working directory.

    Returns:
        Newline-separated list of files and directories.
    """
    try:
        dir_path = Path(path).expanduser().resolve()
        if not dir_path.exists():
            return f"Error: Directory not found: {path}"
        if not dir_path.is_dir():
            return f"Error: '{path}' is not a directory"

        entries = sorted(dir_path.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower()))
        lines = []
        for entry in entries:
            suffix = "/" if entry.is_dir() else ""
            lines.append(f"{entry.name}{suffix}")

        return "\n".join(lines) if lines else "(empty directory)"
    except Exception as e:
        return f"Error listing directory: {e}"
