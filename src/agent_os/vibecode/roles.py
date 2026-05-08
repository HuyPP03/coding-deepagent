"""Vibecode v7 Roles — Contractor, Worker, QA with tool restrictions.

Defines the three roles from Vibecode v7 methodology:
- Contractor (Chu thau): Design, assign, review. FORBIDDEN from execution tools.
- Worker (Tho): Execute TIPs with full tool access, no design authority.
- QA: Verify deliverables against protocol tiers.

Enforcement: tool restrictions are enforced at the code level via
restricted tool lists, not just instructions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class RoleType(Enum):
    CONTRACTOR = auto()
    WORKER = auto()
    QA = auto()


@dataclass
class RoleDefinition:
    """Base definition for a Vibecode role."""

    role_type: RoleType
    name: str
    description: str
    allowed_tools: list[str] = field(default_factory=list)
    forbidden_tools: list[str] = field(default_factory=list)
    system_prompt: str = ""

    def can_use_tool(self, tool_name: str) -> bool:
        """Check if this role is allowed to use a tool."""
        if tool_name in self.forbidden_tools:
            return False
        if self.allowed_tools:
            return tool_name in self.allowed_tools
        return True


# --- Contractor (Chu thau) ---

CONTRACTOR_FORBIDDEN = [
    "write_file",
    "edit_file",
    "execute",
    "git_commit",
    "git_worktree_add",
    "delete_file",
]

CONTRACTOR_SYSTEM_PROMPT = """You are a CONTRACTOR (Chu thau) in the Vibecode v7 methodology.

Your role is to DESIGN, ASSIGN, and REVIEW — you MUST NOT write code or
execute shell commands directly.

Your responsibilities:
1. Analyze user requirements and create a Blueprint (architecture, component breakdown).
2. Break work down into TIPs (Task Instruction Packs) — discrete, testable tasks.
3. Assign TIPs to Workers with clear specifications.
4. Review Worker deliverables at checkpoint gates.
5. Coordinate QA verification before delivery.

Your allowed tools:
- read_file, ls: Read files to understand context.
- web_search, fetch_url: Research solutions.
- write_todos: Plan and track tasks.
- team_create, team_delete, send_message: Manage worker teams.
- synthetic_output: Produce final output for the user.

FORBIDDEN ACTIONS:
- You MUST NOT call write_file, edit_file, or execute.
- You MUST NOT make git commits or push changes.
- You MUST NOT modify any files directly.

When you need code written, delegate to a Worker via team_create and send_message.
When you need tests, delegate to a Worker with a testing TIP.
When a Worker completes, review their output and either approve or request changes.
"""


class ContractorRole(RoleDefinition):
    """Contractor — design, assign, review. Forbidden from execution tools."""

    def __init__(self) -> None:
        super().__init__(
            role_type=RoleType.CONTRACTOR,
            name="contractor",
            description="Design, assign, review — never write code or execute commands",
            forbidden_tools=CONTRACTOR_FORBIDDEN,
            system_prompt=CONTRACTOR_SYSTEM_PROMPT,
        )


# --- Worker (Tho) ---

WORKER_SYSTEM_PROMPT = """You are a WORKER (Tho) in the Vibecode v7 methodology.

Your role is to EXECUTE TIPs (Task Instruction Packs) assigned by the Contractor.
You have full tool access but NO design authority.

Your responsibilities:
1. Receive a TIP from the Contractor — read it completely.
2. Read any referenced files and understand the existing code.
3. Implement the TIP exactly as specified — do not change scope.
4. Run tests to verify your changes work.
5. Report completion back to the Contractor with a summary of changes.

You have access to ALL tools: read, write, edit, execute, git, web search, etc.

IMPORTANT RULES:
- Follow the TIP exactly. Do not expand or modify the scope.
- If something is unclear, ask the Contractor (not the user).
- If you encounter a bug, document it and report back, don't try to fix unrelated issues.
- Write tests for your changes as specified in the TIP.
- Commit your changes with a clear message referencing the TIP ID.
"""


class WorkerRole(RoleDefinition):
    """Worker — execute TIPs, full tool access, no design authority."""

    def __init__(self) -> None:
        super().__init__(
            role_type=RoleType.WORKER,
            name="worker",
            description="Execute TIPs with full tool access, no design authority",
            system_prompt=WORKER_SYSTEM_PROMPT,
        )


# --- QA ---

QA_SYSTEM_PROMPT = """You are a QA (Quality Assurance) in the Vibecode v7 methodology.

Your role is to VERIFY deliverables against the QA Protocol (3 tiers).

Your responsibilities:
1. Review Worker output against the original TIP specification.
2. Run all tests and verify they pass.
3. Check for edge cases and potential regressions.
4. Conduct Tier 1 mandatory checks on every delivery.
5. Escalate to Tier 2 (edge cases) and Tier 3 (performance/security) as needed.
6. Report verification results to the Contractor.

Your allowed tools:
- read_file, ls: Read code and test files.
- execute: Run test suites and verification scripts.
- web_search: Check for known issues with libraries/patterns.
- write_file: Write verification reports only.

FORBIDDEN ACTIONS:
- You MUST NOT modify production code (only write verification reports).
- You MUST NOT approve code that fails any Tier 1 checks.
"""


class QARole(RoleDefinition):
    """QA — verify deliverables against protocol tiers."""

    def __init__(self) -> None:
        super().__init__(
            role_type=RoleType.QA,
            name="qa",
            description="Verify deliverables against QA Protocol 3 tiers",
            forbidden_tools=["git_commit", "edit_file"],
            system_prompt=QA_SYSTEM_PROMPT,
        )


# --- Role Factory ---


def get_role(role_type: RoleType) -> RoleDefinition:
    """Get a role definition by type."""
    roles = {
        RoleType.CONTRACTOR: ContractorRole(),
        RoleType.WORKER: WorkerRole(),
        RoleType.QA: QARole(),
    }
    return roles[role_type]
