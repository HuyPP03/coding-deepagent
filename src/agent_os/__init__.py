"""Agentic Operating System for coding tasks.

Built on deepagents (LangChain + LangGraph) with 18 architectural patterns
from Claude Code (513K LOC) plus Vibecode v7 methodology.

Architecture: 6 nested pipelines
1. Terminal UI / CLI Interface
2. Query Loop (async generator 4-phase)
3. Tool Orchestration (concurrency + streaming)
4. Multi-Agent Coordination (coordinator + fork)
5. Context Management (5-layer defense)
6. Permission & Security (6-layer classification)

Extension: Skills (SKILL.md) + Vibecode v7 Protocol
"""

__version__ = "0.1.0"
