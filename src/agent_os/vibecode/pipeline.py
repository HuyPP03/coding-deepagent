"""Vibecode v7 Pipeline — 8-step pipeline with checkpoint gates.

The pipeline enforces a structured development process with human-checkpoint gates
that require explicit "APPROVED" responses before proceeding to the next step.

8 Steps:
  1. Requirement Intake (RRI) — Gather and formalize requirements
  2. Blueprint Design — Architecture, component breakdown
  3. Task Decomposition — Break blueprint into TIPs with REQ-IDs
  4. Worker Assignment — Assign TIPs to worker agents
  5. Implementation — Workers execute TIPs
  6. Tier 1 QA — Mandatory core checks
  7. Tier 2/3 QA — Edge cases, performance, security
  8. Delivery — Final output to user

6 Checkpoint Gates: After steps 1, 2, 3, 5, 6, 7 — human must reply "APPROVED"
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

logger = logging.getLogger(__name__)


class PipelineStep(Enum):
    """The 8 steps of the Vibecode v7 pipeline."""

    REQUIREMENT_INTAKE = 1
    BLUEPRINT_DESIGN = 2
    TASK_DECOMPOSITION = 3
    WORKER_ASSIGNMENT = 4
    IMPLEMENTATION = 5
    QA_TIER_1 = 6
    QA_TIER_2_3 = 7
    DELIVERY = 8


class StepStatus(Enum):
    PENDING = auto()
    IN_PROGRESS = auto()
    AWAITING_APPROVAL = auto()
    APPROVED = auto()
    REJECTED = auto()
    COMPLETED = auto()
    SKIPPED = auto()


@dataclass
class CheckpointGate:
    """A gate that requires human approval before proceeding.

    The pipeline pauses at this gate until the human replies "APPROVED".
    If they reply "REJECTED", the pipeline rolls back to the indicated step.
    """

    after_step: PipelineStep
    description: str = ""
    approved: bool = False
    rejected_reason: str = ""


@dataclass
class PipelineState:
    """Tracks the current state of the Vibecode pipeline."""

    current_step: PipelineStep = PipelineStep.REQUIREMENT_INTAKE
    step_statuses: dict[PipelineStep, StepStatus] = field(default_factory=dict)
    gates: list[CheckpointGate] = field(default_factory=list)
    artifacts: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_statuses:
            self.step_statuses = dict.fromkeys(PipelineStep, StepStatus.PENDING)
        if not self.gates:
            self.gates = [
                CheckpointGate(after_step=PipelineStep.REQUIREMENT_INTAKE, description="Requirements approved?"),
                CheckpointGate(after_step=PipelineStep.BLUEPRINT_DESIGN, description="Blueprint approved?"),
                CheckpointGate(after_step=PipelineStep.TASK_DECOMPOSITION, description="TIPs and REQ-IDs approved?"),
                CheckpointGate(after_step=PipelineStep.IMPLEMENTATION, description="Implementation verified?"),
                CheckpointGate(after_step=PipelineStep.QA_TIER_1, description="Tier 1 QA passed?"),
                CheckpointGate(after_step=PipelineStep.QA_TIER_2_3, description="Tier 2-3 QA passed?"),
            ]


class VibecodePipeline:
    """Orchestrates the 8-step Vibecode v7 development pipeline.

    Usage:
        pipeline = VibecodePipeline()
        pipeline.start()

        async for event in pipeline.run():
            if event["type"] == "awaiting_approval":
                # Show event to user, get response
                pipeline.approve()  # or pipeline.reject("reason")

        if pipeline.is_complete:
            result = pipeline.deliver()
    """

    # Steps that have checkpoint gates
    GATED_STEPS = {
        PipelineStep.REQUIREMENT_INTAKE,
        PipelineStep.BLUEPRINT_DESIGN,
        PipelineStep.TASK_DECOMPOSITION,
        PipelineStep.IMPLEMENTATION,
        PipelineStep.QA_TIER_1,
        PipelineStep.QA_TIER_2_3,
    }

    def __init__(self) -> None:
        self._state = PipelineState()
        self._step_handlers: dict[PipelineStep, Callable] = {}

    def register_handler(self, step: PipelineStep, handler: Callable) -> None:
        """Register a handler function for a pipeline step."""
        self._step_handlers[step] = handler

    async def run(self):
        """Execute the pipeline, yielding events at each step and gate.

        Yields events: {"type": "step_start"|"step_complete"|"awaiting_approval"|"rejected", ...}
        """
        for step in PipelineStep:
            if self._state.step_statuses[step] in (StepStatus.COMPLETED, StepStatus.SKIPPED):
                continue

            self._state.current_step = step
            self._state.step_statuses[step] = StepStatus.IN_PROGRESS

            yield {"type": "step_start", "step": step.name, "step_number": step.value}

            # Execute step handler if registered
            if step in self._step_handlers:
                try:
                    result = await self._step_handlers[step](self._state)
                    self._state.artifacts[step.name] = result
                except Exception as exc:
                    logger.error("Pipeline step %s failed: %s", step.name, exc)
                    yield {"type": "step_error", "step": step.name, "error": str(exc)}
                    return

            self._state.step_statuses[step] = StepStatus.COMPLETED
            yield {"type": "step_complete", "step": step.name}

            # Checkpoint gate
            if step in self.GATED_STEPS:
                self._state.step_statuses[step] = StepStatus.AWAITING_APPROVAL
                yield {
                    "type": "awaiting_approval",
                    "step": step.name,
                    "description": self._get_gate_description(step),
                }
                return  # Wait for human approval

        return

    def approve(self) -> bool:
        """Approve the current checkpoint gate and continue."""
        current_step = self._state.current_step
        if current_step not in self.GATED_STEPS:
            return False

        self._state.step_statuses[current_step] = StepStatus.APPROVED

        gate = self._get_gate(current_step)
        if gate:
            gate.approved = True

        return True

    def reject(self, reason: str = "", rollback_to: PipelineStep | None = None) -> bool:
        """Reject the current checkpoint gate.

        Args:
            reason: Why the step was rejected.
            rollback_to: Step to roll back to. If None, rolls back to the current step.
        """
        current_step = self._state.current_step
        if current_step not in self.GATED_STEPS:
            return False

        self._state.step_statuses[current_step] = StepStatus.REJECTED

        gate = self._get_gate(current_step)
        if gate:
            gate.approved = False
            gate.rejected_reason = reason

        # Rollback: reset only subsequent steps (after the rejected one) to PENDING
        rollback = rollback_to or current_step
        for step in PipelineStep:
            if step.value > rollback.value:
                self._state.step_statuses[step] = StepStatus.PENDING

        self._state.current_step = rollback
        return True

    def deliver(self) -> dict[str, Any]:
        """Produce the final delivery artifact."""
        self._state.step_statuses[PipelineStep.DELIVERY] = StepStatus.COMPLETED
        return {
            "status": "delivered",
            "artifacts": self._state.artifacts,
            "pipeline_complete": self.is_complete,
        }

    @property
    def is_complete(self) -> bool:
        return all(
            status in (StepStatus.APPROVED, StepStatus.COMPLETED, StepStatus.SKIPPED)
            for status in self._state.step_statuses.values()
        )

    @property
    def current_step(self) -> PipelineStep:
        return self._state.current_step

    @property
    def state(self) -> PipelineState:
        return self._state

    def _get_gate(self, step: PipelineStep) -> CheckpointGate | None:
        for gate in self._state.gates:
            if gate.after_step == step:
                return gate
        return None

    def _get_gate_description(self, step: PipelineStep) -> str:
        gate = self._get_gate(step)
        return gate.description if gate else "Approve?"

    def reset(self) -> None:
        """Reset the pipeline to initial state."""
        self._state = PipelineState()
