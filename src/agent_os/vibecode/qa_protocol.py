"""QA Protocol — 3 tier verification system (Vibecode v7).

Tier 1: Mandatory Core Checks — run on EVERY delivery
  - Tests pass
  - No security regressions (hardcoded secrets, injection)
  - Code compiles/builds
  - TIP acceptance criteria met
  - No forbidden actions used

Tier 2: Edge Cases — run on critical/complex changes
  - Boundary values tested
  - Error handling works
  - Concurrency safety verified (if applicable)
  - Backward compatibility maintained

Tier 3: Performance/Security — run on high-risk changes
  - Performance benchmarks unchanged
  - No new dependencies with vulnerabilities
  - Resource usage within limits
  - Security scan passes
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import IntEnum

logger = logging.getLogger(__name__)


class QATier(IntEnum):
    """Verification tiers from mandatory to comprehensive."""

    TIER_1 = 1  # Mandatory — every delivery
    TIER_2 = 2  # Edge cases — critical/complex changes
    TIER_3 = 3  # Performance/Security — high-risk changes


@dataclass
class QACheck:
    """A single verification check."""

    name: str
    description: str
    tier: QATier
    passed: bool | None = None
    details: str = ""


@dataclass
class QAResult:
    """Aggregated QA verification result."""

    tip_id: str = ""
    results: list[QACheck] = field(default_factory=list)
    overall_pass: bool = False

    @property
    def tier_1_pass(self) -> bool:
        """All Tier 1 checks passed."""
        tier_1_checks = [c for c in self.results if c.tier == QATier.TIER_1]
        return all(c.passed for c in tier_1_checks) if tier_1_checks else True

    @property
    def tier_2_pass(self) -> bool:
        """All Tier 2 checks passed."""
        tier_2_checks = [c for c in self.results if c.tier == QATier.TIER_2]
        return all(c.passed for c in tier_2_checks) if tier_2_checks else True

    @property
    def tier_3_pass(self) -> bool:
        """All Tier 3 checks passed."""
        tier_3_checks = [c for c in self.results if c.tier == QATier.TIER_3]
        return all(c.passed for c in tier_3_checks) if tier_3_checks else True

    def to_report(self) -> str:
        """Generate a human-readable QA report."""
        lines = [f"## QA Report for {self.tip_id}", ""]
        lines.append(f"Overall: {'PASSED' if self.overall_pass else 'FAILED'}")

        for tier in QATier:
            tier_checks = [c for c in self.results if c.tier == tier]
            if not tier_checks:
                continue
            lines.append(f"\n### Tier {tier.value} Checks")
            for check in tier_checks:
                icon = "[PASS]" if check.passed else "[FAIL]" if check.passed is False else "[SKIP]"
                lines.append(f"- {icon} {check.name}: {check.details}")

        return "\n".join(lines)


class QAProtocol:
    """Implements the 3-tier QA verification protocol.

    Usage:
        qa = QAProtocol()
        result = qa.verify(
            tip_id="TIP-001",
            tier=QATier.TIER_1,
            # Verification callbacks or manual checks
        )
    """

    # Tier 1: Mandatory checks (every delivery)
    TIER_1_CHECKS: list[dict[str, str]] = [
        {"name": "Tests Pass", "description": "All unit and integration tests pass"},
        {"name": "No Secrets", "description": "No API keys, passwords, or tokens in code"},
        {"name": "Code Builds", "description": "Code compiles without errors"},
        {"name": "TIP Criteria Met", "description": "All acceptance criteria satisfied"},
        {"name": "No Forbidden Actions", "description": "No forbidden tools or patterns used"},
    ]

    # Tier 2: Edge cases (critical/complex changes)
    TIER_2_CHECKS: list[dict[str, str]] = [
        {"name": "Boundary Values", "description": "Edge cases and boundary values tested"},
        {"name": "Error Handling", "description": "Errors handled gracefully, no crashes"},
        {"name": "Concurrency Safety", "description": "No race conditions, deadlocks"},
        {"name": "Backward Compatible", "description": "Existing APIs/functions unchanged"},
    ]

    # Tier 3: Performance/Security (high-risk changes)
    TIER_3_CHECKS: list[dict[str, str]] = [
        {"name": "Performance Regression", "description": "No slowdown beyond acceptable threshold"},
        {"name": "Dependency Check", "description": "No new vulnerable or deprecated dependencies"},
        {"name": "Resource Usage", "description": "Memory/CPU usage within expected limits"},
        {"name": "Security Scan", "description": "No injection, XSS, or other vulnerabilities"},
    ]

    def __init__(self) -> None:
        self._results: dict[str, QAResult] = {}

    def verify(
        self,
        tip_id: str,
        tier: QATier = QATier.TIER_1,
        manual_checks: dict[str, bool] | None = None,
    ) -> QAResult:
        """Run QA verification for a TIP at the specified tier.

        Args:
            tip_id: The TIP ID being verified.
            tier: Tier to verify (1, 2, or 3 — includes all lower tiers).
            manual_checks: Dict of check_name -> passed for manual verification.

        Returns:
            QAResult with the results of all checks up to the specified tier.
        """
        if tip_id not in self._results:
            self._results[tip_id] = QAResult(tip_id=tip_id)

        result = self._results[tip_id]
        result.results = []  # Reset

        manual_checks = manual_checks or {}

        # Run Tier 1
        for check_def in self.TIER_1_CHECKS:
            passed = manual_checks.get(check_def["name"])
            result.results.append(
                QACheck(
                    name=check_def["name"],
                    description=check_def["description"],
                    tier=QATier.TIER_1,
                    passed=passed,
                    details="Manual check" if passed is not None else "Pending",
                )
            )

        # Run Tier 2 if requested
        if tier >= QATier.TIER_2:
            for check_def in self.TIER_2_CHECKS:
                passed = manual_checks.get(check_def["name"])
                result.results.append(
                    QACheck(
                        name=check_def["name"],
                        description=check_def["description"],
                        tier=QATier.TIER_2,
                        passed=passed,
                        details="Manual check" if passed is not None else "Pending",
                    )
                )

        # Run Tier 3 if requested
        if tier >= QATier.TIER_3:
            for check_def in self.TIER_3_CHECKS:
                passed = manual_checks.get(check_def["name"])
                result.results.append(
                    QACheck(
                        name=check_def["name"],
                        description=check_def["description"],
                        tier=QATier.TIER_3,
                        passed=passed,
                        details="Manual check" if passed is not None else "Pending",
                    )
                )

        # Overall pass: all Tier 1 must pass, plus requested tiers
        result.overall_pass = result.tier_1_pass
        if tier >= QATier.TIER_2:
            result.overall_pass = result.overall_pass and result.tier_2_pass
        if tier >= QATier.TIER_3:
            result.overall_pass = result.overall_pass and result.tier_3_pass

        return result

    def get_result(self, tip_id: str) -> QAResult | None:
        return self._results.get(tip_id)

    def mark_check_passed(self, tip_id: str, check_name: str, passed: bool, details: str = "") -> bool:
        """Update a specific check result."""
        result = self._results.get(tip_id)
        if not result:
            return False

        for check in result.results:
            if check.name == check_name:
                check.passed = passed
                check.details = details if details else ("Passed" if passed else "Failed")
                return True
        return False
