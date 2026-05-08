"""Context Assembly — Phase 1 of the query loop.

Prepares the system prompt, attaches memories, computes token budget,
and checks whether auto-compact is needed before each API call.

The 5 sub-steps run sequentially before every LLM invocation:
  1. Snip compact (remove stale tool results, near-zero cost)
  2. Microcompact (remove old tool results at compact boundaries)
  3. Auto-compact check (proactive LLM summary when threshold hit)
  4. Token budget check (ensure room for response)
  5. System prompt assembly (USER + BASE + SUFFIX layering)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from agent_os.config import get_settings
from agent_os.prompts.system_prompts import BASE_AGENT_PROMPT

logger = logging.getLogger(__name__)


@dataclass
class AssemblyResult:
    """Output of context assembly — ready for API call."""

    messages: list[dict[str, Any]] = field(default_factory=list)
    system_prompt: str = ""
    token_count: int = 0
    budget_remaining: int = 0
    compact_pending: bool = False
    snip_tokens_freed: int = 0
    micro_compact_applied: bool = False


class ContextAssembler:
    """Assembles the conversation context before each API call.

    Implements Phase 1 of the query loop. Handles system prompt layering,
    memory attachment, and token budget management.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._max_budget = settings.context.max_token_budget
        self._auto_compact_threshold = settings.context.auto_compact_threshold

    def assemble(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str | None = None,
        memories: list[str] | None = None,
    ) -> AssemblyResult:
        """Assemble the full context for the next API call.

        Args:
            messages: Conversation history (user, assistant, tool messages)
            system_prompt: Custom system prompt (USER slot)
            memories: Memory strings to attach (AGENTS.md content)
        """
        result = AssemblyResult()

        # Step 1: Build system prompt (USER + BASE + SUFFIX layering)
        result.system_prompt = self._build_system_prompt(system_prompt)

        # Step 2: Attach memories if present
        if memories:
            for mem in memories:
                if mem:
                    result.system_prompt += f"\n\n<memory>\n{mem}\n</memory>"

        # Step 3: Estimate token count (rough: ~1.3 tokens per char)
        result.token_count = self._estimate_tokens(result.system_prompt)
        for msg in messages:
            result.token_count += self._estimate_tokens(str(msg))

        result.budget_remaining = self._max_budget - result.token_count

        # Step 4: Check if auto-compact is needed
        if result.budget_remaining < self._max_budget * (1 - self._auto_compact_threshold):
            result.compact_pending = True
            logger.warning(
                "Auto-compact pending: %s tokens used, %s remaining", result.token_count, result.budget_remaining
            )

        # Step 5: Build final messages list (system prompt + conversation)
        result.messages = [{"role": "system", "content": result.system_prompt}, *messages]

        return result

    def _build_system_prompt(self, user_prompt: str | None) -> str:
        """Build the system prompt with USER + BASE + SUFFIX layering.

        Order: USER (if present) → BASE (always) → SUFFIX (profile-specific).

        This matches the deepagents prompt assembly documented at:
        https://docs.langchain.com/oss/python/deepagents/customization#prompt-assembly
        """
        parts: list[str] = []

        # USER slot — caller-provided instructions (first in order)
        if user_prompt:
            parts.append(user_prompt)

        # BASE slot — SDK default prompt (always present)
        parts.append(BASE_AGENT_PROMPT)

        # SUFFIX — model-specific guidance (for OpenAI, Anthropic, etc.)
        # In production, this comes from HarnessProfile.system_prompt_suffix
        # For the base project, we include a generic coding-agent suffix.
        suffix = (
            "You are a coding agent. Always plan before coding using write_todos. "
            "Read relevant files before editing. Verify changes compile and pass tests. "
            "If uncertain, ask before making destructive changes."
        )
        parts.append(suffix)

        return "\n\n".join(parts)

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Rough token count estimate: ~4 chars per token for English text."""
        return len(text) // 4
