"""Long-term Memory System (Pattern #9 component).

Implements the principle: "Forget conversation, remember lessons."

When the context is compacted, the memory system extracts lasting
knowledge from the conversation and stores it for future sessions.

Memory types:
  - Project knowledge: conventions, architecture decisions, patterns
  - User preferences: coding style, tool preferences, communication style
  - Lessons learned: bugs found, solutions that worked, pitfalls to avoid

Memory is stored in AGENTS.md files (for persistent context) and
in-memory session state (for the current session).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class Memory:
    """A single memory item extracted from conversation."""

    content: str
    category: str = "general"  # project, preference, lesson, convention
    source_turn: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    relevance_score: float = 1.0

    def to_markdown(self) -> str:
        return f"- [{self.category}] {self.content}"


@dataclass
class MemoryStore:
    """In-memory store for session memories."""

    memories: list[Memory] = field(default_factory=list)
    project_conventions: list[str] = field(default_factory=list)
    user_preferences: list[str] = field(default_factory=list)
    lessons_learned: list[str] = field(default_factory=list)

    def add(self, memory: Memory) -> None:
        self.memories.append(memory)

    def get_by_category(self, category: str) -> list[Memory]:
        return [m for m in self.memories if m.category == category]

    def get_relevant(self, query: str, limit: int = 5) -> list[Memory]:
        """Return memories most relevant to a query.

        Simplified: returns most recent memories. In production, use
        embedding-based similarity search.
        """
        return sorted(self.memories, key=lambda m: m.created_at, reverse=True)[:limit]

    def to_prompt_context(self) -> str:
        """Format all memories as prompt-able context."""
        if not self.memories:
            return ""

        lines = ["## Session Memories\n"]
        for cat in ["convention", "preference", "lesson", "project", "general"]:
            cat_memories = self.get_by_category(cat)
            if cat_memories:
                lines.append(f"\n### {cat.title()}\n")
                for m in cat_memories[-10:]:  # Last 10 per category
                    lines.append(m.to_markdown())

        return "\n".join(lines)


class MemorySystem:
    """Manages long-term memory extraction and retrieval.

    When compaction occurs, the system extracts "lessons" from the
    conversation and stores them. On the next session, relevant
    memories are attached to the system prompt.

    Usage:
        mem = MemorySystem()
        mem.extract_from_conversation(messages)
        context = mem.build_context()
    """

    def __init__(self) -> None:
        self._store = MemoryStore()
        self._last_extract_turn: int = 0

    def extract_from_conversation(
        self,
        messages: list[dict[str, Any]],
        turn_count: int,
    ) -> None:
        """Extract durable knowledge from conversation messages.

        Filters for:
          - User corrections/preferences ("please use X instead")
          - Explicit decisions ("we decided to use Y")
          - Successful solutions ("that fixed the bug")
          - Project conventions discovered
        """
        # Only extract from user messages for reliability
        for msg in messages:
            if msg.get("role") != "user":
                continue

            content = str(msg.get("content", ""))

            # Detect preferences
            if any(
                phrase in content.lower() for phrase in ["please use", "always use", "prefer", "don't use", "never use"]
            ):
                self._store.add(
                    Memory(
                        content=content[:500],
                        category="preference",
                        source_turn=turn_count,
                    )
                )

            # Detect conventions
            elif any(phrase in content.lower() for phrase in ["convention", "standard", "pattern", "we always"]):
                self._store.add(
                    Memory(
                        content=content[:500],
                        category="convention",
                        source_turn=turn_count,
                    )
                )

            # Detect lessons
            elif any(
                phrase in content.lower() for phrase in ["lesson", "learned", "next time", "this fixed", "the bug was"]
            ):
                self._store.add(
                    Memory(
                        content=content[:500],
                        category="lesson",
                        source_turn=turn_count,
                    )
                )

        self._last_extract_turn = turn_count

    def build_context(self, limit: int = 10) -> str:
        """Build context string from extracted memories for the next session."""
        return self._store.to_prompt_context()

    def add_explicit_memory(self, content: str, category: str = "general") -> Memory:
        """Add a user-specified memory."""
        memory = Memory(content=content, category=category)
        self._store.add(memory)
        return memory

    def load_from_files(self, agents_md_contents: list[str]) -> None:
        """Load memories from AGENTS.md file contents."""
        for content in agents_md_contents:
            if content.strip():
                self._store.add(
                    Memory(
                        content=content.strip(),
                        category="project",
                    )
                )

    @property
    def store(self) -> MemoryStore:
        return self._store

    @property
    def memory_count(self) -> int:
        return len(self._store.memories)
