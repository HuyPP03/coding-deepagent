"""Context management — the memory of the agentic OS.

Patterns implemented:
- Pattern #9: 5-Layer Context Defense (defense.py)
"""

from agent_os.context.compaction import CompactionManager
from agent_os.context.defense import ContextDefense
from agent_os.context.memory import MemorySystem
from agent_os.context.token_budget import TokenBudget

__all__ = ["ContextDefense", "CompactionManager", "MemorySystem", "TokenBudget"]
