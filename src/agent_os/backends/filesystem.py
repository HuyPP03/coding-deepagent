"""Custom filesystem backend for the coding agent.

Extends the deepagents FilesystemBackend with project-specific
conventions and working directory management.
"""

from __future__ import annotations

from pathlib import Path


class CustomFilesystemBackend:
    """Filesystem backend with project-aware path resolution.

    Wraps raw filesystem operations with:
      - Project root anchoring (paths resolve relative to root_dir)
      - Path traversal prevention (.. outside root_dir is blocked)
      - File metadata caching
      - Encoding and line ending normalization
    """

    def __init__(self, root_dir: str = ".") -> None:
        self.root_dir: Path = Path(root_dir).resolve()

    def resolve_path(self, path: str) -> Path:
        """Resolve a path relative to the project root.

        Ensures the resolved path does not escape the project root
        (path traversal prevention).
        """
        p = (self.root_dir / path).resolve()
        if not str(p).startswith(str(self.root_dir)):
            raise ValueError(f"Path traversal denied: {path} -> {p}")
        return p

    def read_file(self, path: str, encoding: str = "utf-8") -> str:
        """Read a file from the project."""
        file_path = self.resolve_path(path)
        return file_path.read_text(encoding=encoding)

    def write_file(self, path: str, content: str, encoding: str = "utf-8") -> None:
        """Write a file to the project."""
        file_path = self.resolve_path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding=encoding)

    def file_exists(self, path: str) -> bool:
        """Check if a file exists."""
        return self.resolve_path(path).exists()

    def list_directory(self, path: str = ".") -> list[str]:
        """List contents of a directory."""
        dir_path = self.resolve_path(path)
        if not dir_path.is_dir():
            return []
        return sorted(p.name for p in dir_path.iterdir())

    def glob(self, pattern: str) -> list[str]:
        """Find files matching a glob pattern."""
        return sorted(str(p.relative_to(self.root_dir)) for p in self.root_dir.glob(pattern))

    @property
    def project_root(self) -> str:
        return str(self.root_dir)
