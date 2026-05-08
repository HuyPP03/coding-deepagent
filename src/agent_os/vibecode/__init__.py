"""Vibecode v7 protocol layer.

Implements the human-coordinated AI-assisted development methodology:
- 3 Roles: Contractor (design, assign, review), Worker (implement TIPs), QA (verify)
- 8-Step Pipeline with checkpoint gates requiring human "APPROVED"
- FORBIDDEN action lists with enforcement
- REQ-ID traceability: RRI -> Blueprint -> TIP -> VERIFY
- TIP -> Skill promotion (3+ uses -> skills/<tip_name>/SKILL.md)
"""

from agent_os.vibecode.forbidden import ForbiddenEnforcer, ForbiddenList
from agent_os.vibecode.pipeline import CheckpointGate, VibecodePipeline
from agent_os.vibecode.qa_protocol import QAProtocol, QATier
from agent_os.vibecode.req_trace import ReqIDMatrix
from agent_os.vibecode.roles import ContractorRole, QARole, WorkerRole
from agent_os.vibecode.tip import TIP, TIPManager

__all__ = [
    "ContractorRole",
    "WorkerRole",
    "QARole",
    "VibecodePipeline",
    "CheckpointGate",
    "TIP",
    "TIPManager",
    "ReqIDMatrix",
    "QAProtocol",
    "QATier",
    "ForbiddenList",
    "ForbiddenEnforcer",
]
