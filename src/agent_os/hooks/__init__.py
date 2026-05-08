"""Lifecycle hooks system.

Provides 26 lifecycle hook events across 8 categories:
- Tool hooks: before_tool_call, after_tool_call, on_tool_error
- Permission hooks: before_permission_check, after_permission_check
- Session hooks: on_session_start, on_session_end
- Agent hooks: before_agent, after_agent, on_agent_error
- Task hooks: on_task_start, on_task_complete, on_task_error
- Context hooks: before_compact, after_compact
- Filesystem hooks: before_file_read, after_file_write
- UI hooks: on_stream_event, on_user_input
"""

from agent_os.hooks.base import Hook, HookEvent, HookRegistry
from agent_os.hooks.builtins import register_builtin_hooks

__all__ = ["Hook", "HookEvent", "HookRegistry", "register_builtin_hooks"]
