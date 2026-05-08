"""System prompts for the coding agent.

Provides default and role-specific system prompts
for the Contractor, Worker, and QA roles.
"""

from agent_os.prompts.system_prompts import (
    BASE_AGENT_PROMPT,
    CONTRACTOR_PROMPT,
    QA_PROMPT,
    WORKER_PROMPT,
)
from agent_os.prompts.templates import PromptTemplate

__all__ = [
    "BASE_AGENT_PROMPT",
    "CONTRACTOR_PROMPT",
    "WORKER_PROMPT",
    "QA_PROMPT",
    "PromptTemplate",
]
