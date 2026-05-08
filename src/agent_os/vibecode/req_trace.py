"""REQ-ID Traceability Matrix — RRI → Blueprint → TIP → VERIFY.

Implements full traceability from requirement intake to verification.
Every artifact is linked by ID, enabling end-to-end tracking:

RRI (Requirement) → Blueprint (Design) → TIP (Task) → VERIFY (QA Result)

This ensures no requirement is lost and every code change is traceable
to a specific requirement.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Requirement:
    """Requirement Record Item (RRI)."""

    rri_id: str = field(default_factory=lambda: f"RRI-{uuid.uuid4().hex[:8].upper()}")
    title: str = ""
    description: str = ""
    priority: str = "medium"  # high, medium, low
    status: str = "open"  # open, in_progress, resolved, closed
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    resolved_at: str = ""


@dataclass
class Blueprint:
    """Blueprint/Design record linked to a Requirement."""

    bp_id: str = field(default_factory=lambda: f"BP-{uuid.uuid4().hex[:8].upper()}")
    rri_id: str = ""
    title: str = ""
    description: str = ""
    components: list[str] = field(default_factory=list)
    status: str = "draft"


@dataclass
class Verification:
    """QA verification record linked to a TIP."""

    verify_id: str = field(default_factory=lambda: f"VERIFY-{uuid.uuid4().hex[:8].upper()}")
    tip_id: str = ""
    tier: int = 1  # 1, 2, or 3
    passed: bool = False
    notes: str = ""
    checked_by: str = ""
    checked_at: str = ""


@dataclass
class TraceRecord:
    """Full traceability record from RRI through to VERIFY."""

    requirement: Requirement
    blueprint: Blueprint | None = None
    tips: list[str] = field(default_factory=list)  # TIP IDs
    verifications: list[Verification] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        """All steps have been completed."""
        return bool(self.blueprint) and bool(self.tips) and all(v.passed for v in self.verifications)


class ReqIDMatrix:
    """Manages the REQ-ID traceability matrix.

    Tracks every requirement from RRI → Blueprint → TIP → VERIFY.
    """

    def __init__(self) -> None:
        self._requirements: dict[str, Requirement] = {}
        self._blueprints: dict[str, Blueprint] = {}
        self._verifications: dict[str, Verification] = {}
        self._traces: dict[str, TraceRecord] = {}  # RRI_ID -> TraceRecord

    def create_requirement(self, title: str, description: str, priority: str = "medium") -> Requirement:
        """Create a new requirement (RRI)."""
        req = Requirement(title=title, description=description, priority=priority)
        self._requirements[req.rri_id] = req
        self._traces[req.rri_id] = TraceRecord(requirement=req)
        logger.info("Created RRI: %s - %s", req.rri_id, title)
        return req

    def create_blueprint(
        self, rri_id: str, title: str, description: str, components: list[str] | None = None
    ) -> Blueprint | None:
        """Create a blueprint linked to a requirement."""
        if rri_id not in self._requirements:
            logger.warning("RRI %s not found", rri_id)
            return None

        bp = Blueprint(rri_id=rri_id, title=title, description=description, components=components or [])
        self._blueprints[bp.bp_id] = bp

        trace = self._traces.get(rri_id)
        if trace:
            trace.blueprint = bp

        logger.info("Created Blueprint %s for RRI %s", bp.bp_id, rri_id)
        return bp

    def link_tip(self, rri_id: str, tip_id: str) -> bool:
        """Link a TIP to a requirement."""
        if rri_id not in self._traces:
            return False

        self._traces[rri_id].tips.append(tip_id)
        return True

    def record_verification(
        self, tip_id: str, tier: int, passed: bool, notes: str = "", checked_by: str = ""
    ) -> Verification:
        """Record a QA verification result."""
        verify = Verification(
            tip_id=tip_id,
            tier=tier,
            passed=passed,
            notes=notes,
            checked_by=checked_by,
            checked_at=datetime.now().isoformat(),
        )
        self._verifications[verify.verify_id] = verify

        # Find which trace this TIP belongs to and attach
        for trace in self._traces.values():
            if tip_id in trace.tips:
                trace.verifications.append(verify)
                break

        return verify

    def get_trace(self, rri_id: str) -> TraceRecord | None:
        """Get the full trace for a requirement."""
        return self._traces.get(rri_id)

    def get_all_traces(self) -> list[TraceRecord]:
        return list(self._traces.values())

    def get_incomplete_requirements(self) -> list[Requirement]:
        """Get requirements that haven't been fully resolved."""
        return [req for req in self._requirements.values() if req.status != "resolved"]

    def get_missing_verifications(self, rri_id: str) -> list[str]:
        """Get TIPs that haven't been verified for a requirement."""
        trace = self._traces.get(rri_id)
        if not trace:
            return []

        verified_tips = {v.tip_id for v in trace.verifications if v.passed}
        return [tip_id for tip_id in trace.tips if tip_id not in verified_tips]

    def resolve_requirement(self, rri_id: str) -> bool:
        """Mark a requirement as resolved (all TIPs verified)."""
        trace = self._traces.get(rri_id)
        if not trace:
            return False

        if trace.is_complete:
            trace.requirement.status = "resolved"
            trace.requirement.resolved_at = datetime.now().isoformat()
            return True
        return False

    @property
    def requirement_count(self) -> int:
        return len(self._requirements)

    @property
    def trace_count(self) -> int:
        return len(self._traces)
