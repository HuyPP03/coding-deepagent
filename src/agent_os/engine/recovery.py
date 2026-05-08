"""Escalating Recovery (Pattern #3).

Implements graduated recovery from API failures rather than binary
success/fail. The system escalates through recovery levels with a
circuit breaker at each level to prevent death spirals.

Levels (from cheapest to most expensive):
  1. Retry same config (up to 3 times)
  2. Escalate config (increase token budget, adjust params)
  3. Inject recovery message into conversation
  4. Switch to fallback model
  5. Surface error to user

Each level runs only once per iteration. If a level fails, escalate to
the next rather than retrying the same strategy.

Ref: Claude Code query.ts:1188-1242 — escalating recovery with circuit breakers.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import IntEnum
from typing import Any

logger = logging.getLogger(__name__)


class RecoveryLevel(IntEnum):
    """Graduated recovery levels, from cheapest to most expensive."""

    NONE = 0
    RETRY_SAME = 1  # Retry with identical config (up to 3 times)
    ESCALATE_CONFIG = 2  # Increase token budget, reduce temperature
    INJECT_RECOVERY = 3  # Insert recovery message into conversation
    SWITCH_MODEL = 4  # Fall back to a different model
    SURFACE_ERROR = 5  # Give up, surface error to user


@dataclass
class RecoveryState:
    """Tracks recovery attempts to prevent death spirals."""

    current_level: RecoveryLevel = RecoveryLevel.NONE
    retry_count: int = 0
    max_retries_per_level: int = 3
    has_atempted_reactive_compact: bool = False
    escalated_config: bool = False
    recovery_messages_injected: int = 0
    model_switched: bool = False
    circuit_broken: bool = False

    def can_retry(self) -> bool:
        return self.retry_count < self.max_retries_per_level and not self.circuit_broken

    def escalate(self, to_level: RecoveryLevel) -> None:
        self.current_level = to_level
        self.retry_count = 0  # Reset counter for new level

    def break_circuit(self) -> None:
        self.circuit_broken = True
        logger.critical("Recovery circuit breaker tripped — surfacing error")


class RecoveryManager:
    """Manages escalating recovery from API and tool execution failures.

    Usage:
        mgr = RecoveryManager()
        if not await mgr.attempt_recovery(state, error):
            # All recovery levels exhausted — terminate the loop
            pass
    """

    def __init__(self, fallback_model: Any = None) -> None:
        self._state = RecoveryState()
        self._fallback_model = fallback_model

    async def attempt_recovery(
        self,
        loop_state: Any,
        error: Exception,
    ) -> bool:
        """Attempt recovery. Returns True if loop should continue, False to abort.

        Args:
            loop_state: The LoopState from query_loop.py
            error: The exception that triggered recovery
        """
        error_str = str(error)

        # Classify error to pick initial recovery level
        if self._is_token_limit_error(error_str):
            # Token limit — escalate config immediately
            return await self._recover_token_limit(loop_state)
        elif self._is_rate_limit(error_str):
            # Rate limit — retry with backoff
            return await self._recover_rate_limit(loop_state)
        elif self._is_transient_error(error_str):
            # Transient — retry same config
            return await self._recover_retry_same(loop_state)
        else:
            # Unknown — escalate to surface error
            return await self._recover_surface_error(loop_state, error)

    # --- Recovery level 1: Retry same config ---

    async def _recover_retry_same(self, loop_state: Any) -> bool:
        if self._state.current_level > RecoveryLevel.RETRY_SAME:
            return await self._escalate(loop_state)

        if self._state.retry_count >= self._state.max_retries_per_level:
            logger.warning("Max retries exceeded at level RETRY_SAME")
            return await self._escalate(loop_state)

        self._state.retry_count += 1
        wait = min(2.0**self._state.retry_count, 30.0)  # exponential backoff, capped
        logger.info("Retry %s/%s — waiting %.1fs", self._state.retry_count, self._state.max_retries_per_level, wait)
        await asyncio.sleep(wait)
        return True  # Continue loop

    # --- Recovery level 2: Escalate config ---

    async def _recover_token_limit(self, loop_state: Any) -> bool:
        if self._state.escalated_config:
            return await self._escalate(loop_state)

        self._state.escalate(RecoveryLevel.ESCALATE_CONFIG)
        self._state.escalated_config = True
        loop_state.retry_count = 0
        logger.info("Escalating config — reducing context size, increasing budget")
        return True

    async def _recover_rate_limit(self, loop_state: Any) -> bool:
        if self._state.retry_count >= 5:
            return await self._escalate(loop_state)

        self._state.retry_count += 1
        wait = min(5.0 * (2**self._state.retry_count), 60.0)
        logger.info("Rate limit hit — waiting %.1fs", wait)
        await asyncio.sleep(wait)
        return True

    # --- Recovery level 3: Inject recovery message ---

    async def _recover_inject_message(self, loop_state: Any) -> bool:
        if self._state.recovery_messages_injected >= 1:
            return await self._escalate(loop_state)

        recovery_msg = {
            "role": "user",
            "content": (
                "The previous operation encountered an error. "
                "Please try an alternative approach to complete the task. "
                "If you cannot continue, explain what went wrong."
            ),
        }
        loop_state.messages.append(recovery_msg)
        self._state.escalate(RecoveryLevel.INJECT_RECOVERY)
        self._state.recovery_messages_injected += 1
        logger.info("Injected recovery message into conversation")
        return True

    # --- Recovery level 4: Switch model ---

    async def _recover_switch_model(self, loop_state: Any) -> bool:
        if not self._fallback_model or self._state.model_switched:
            return await self._escalate(loop_state)

        loop_state._fallback_active = True
        self._state.escalate(RecoveryLevel.SWITCH_MODEL)
        self._state.model_switched = True
        logger.warning("Switching to fallback model")
        return True

    # --- Recovery level 5: Surface error ---

    async def _recover_surface_error(self, loop_state: Any, error: Exception) -> bool:
        self._state.break_circuit()
        logger.error("Recovery failed — surfacing error: %s", error)
        return False  # Terminate loop

    # --- Internal helpers ---

    async def _escalate(self, loop_state: Any) -> bool:
        """Move to the next recovery level."""
        next_level = RecoveryLevel(min(self._state.current_level + 1, RecoveryLevel.SURFACE_ERROR))

        if next_level == RecoveryLevel.ESCALATE_CONFIG:
            self._state.escalate(RecoveryLevel.ESCALATE_CONFIG)
            self._state.escalated_config = True
            return True
        elif next_level == RecoveryLevel.INJECT_RECOVERY:
            if self._state.recovery_messages_injected >= 1:
                return False
            self._state.escalate(RecoveryLevel.INJECT_RECOVERY)
            self._state.recovery_messages_injected += 1
            loop_state.messages.append(
                {
                    "role": "user",
                    "content": (
                        "The previous operation encountered an error. "
                        "Please try an alternative approach to complete the task. "
                        "If you cannot continue, explain what went wrong."
                    ),
                }
            )
            logger.info("Injected recovery message into conversation")
            return True
        elif next_level == RecoveryLevel.SWITCH_MODEL:
            if not self._fallback_model or self._state.model_switched:
                return False
            loop_state._fallback_active = True
            self._state.escalate(RecoveryLevel.SWITCH_MODEL)
            self._state.model_switched = True
            logger.warning("Switching to fallback model")
            return True
        else:
            # SURFACE_ERROR — give up
            self._state.break_circuit()
            return False

    def _is_token_limit_error(self, error_str: str) -> bool:
        return any(
            kw in error_str.lower() for kw in ("token", "max_tokens", "context_length", "prompt_too_long", "413")
        )

    def _is_rate_limit(self, error_str: str) -> bool:
        return any(kw in error_str.lower() for kw in ("rate_limit", "too many requests", "429"))

    def _is_transient_error(self, error_str: str) -> bool:
        return any(
            kw in error_str.lower() for kw in ("timeout", "connection", "server_error", "5xx", "temporary", "network")
        )
