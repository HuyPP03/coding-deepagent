"""Query loop engine — the heart of the agentic OS.

Patterns implemented:
- Pattern #1: Async Generator as Control Flow (query_loop.py)
- Pattern #2: Stop-Reason State Machine (state_machine.py)
- Pattern #3: Escalating Recovery (recovery.py)
"""

from agent_os.engine.context_assembly import ContextAssembler
from agent_os.engine.query_loop import QueryLoop
from agent_os.engine.recovery import RecoveryManager
from agent_os.engine.state_machine import StopReasonStateMachine

__all__ = ["QueryLoop", "StopReasonStateMachine", "RecoveryManager", "ContextAssembler"]
