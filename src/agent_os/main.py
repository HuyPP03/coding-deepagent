"""Main entry point for the Coding DeepAgent OS.

Creates the agent, wires up all components, and runs the CLI/TUI.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from langchain_openai import ChatOpenAI

from agent_os.config import get_settings
from agent_os.context.defense import ContextDefense
from agent_os.context.memory import MemorySystem
from agent_os.context.token_budget import TokenBudgetTracker
from agent_os.engine.context_assembly import ContextAssembler
from agent_os.engine.query_loop import QueryLoop, QueryLoopConfig
from agent_os.engine.recovery import RecoveryManager
from agent_os.engine.state_machine import StopReasonStateMachine
from agent_os.hooks.base import HookEvent, HookRegistry
from agent_os.hooks.builtins import register_builtin_hooks
from agent_os.multi_agent.background import BackgroundTaskManager
from agent_os.multi_agent.coordinator import CoordinatorAgent
from agent_os.multi_agent.fork import ForkManager
from agent_os.multi_agent.team_manager import TeamManager
from agent_os.permissions.classifier import PermissionClassifier
from agent_os.skills.activator import SkillActivator
from agent_os.skills.discovery import SkillDiscovery
from agent_os.skills.shell_injector import ShellInjector
from agent_os.tools.base import AgentTool
from agent_os.tools.coding import edit_file, ls, read_file, write_file
from agent_os.tools.concurrency import ConcurrencyPartitioner
from agent_os.tools.context_modifier import ContextModifierChain
from agent_os.tools.git_tools import (
    git_branch,
    git_commit,
    git_diff,
    git_log,
    git_status,
    git_worktree_add,
    git_worktree_remove,
)
from agent_os.tools.shell import ShellTool
from agent_os.tools.streaming_executor import StreamingToolExecutor
from agent_os.tools.todo_tools import write_todos as todo_tool
from agent_os.tools.web_tools import fetch_url, web_search
from agent_os.vibecode.forbidden import ForbiddenEnforcer
from agent_os.vibecode.pipeline import VibecodePipeline
from agent_os.vibecode.qa_protocol import QAProtocol
from agent_os.vibecode.req_trace import ReqIDMatrix
from agent_os.vibecode.tip import TIPManager

logger = logging.getLogger(__name__)


async def create_agent(model: str | None = None) -> dict[str, Any]:
    """Create and wire up the complete Agentic OS.

    Returns a dict with all components ready for use.
    """
    settings = get_settings()

    # Model
    llm = ChatOpenAI(
        model=model or settings.model.model_name,
        openai_api_key=settings.model.api_key,
        openai_api_base=settings.model.base_url,
        temperature=settings.model.temperature,
        max_tokens=settings.model.max_tokens,
        max_retries=settings.model.max_retries,
        streaming=settings.model.streaming,
    )

    # Tools
    shell_tool = ShellTool()
    tools: list[AgentTool] = [
        read_file,
        write_file,
        edit_file,
        ls,
        shell_tool,
        git_status,
        git_diff,
        git_log,
        git_commit,
        git_branch,
        git_worktree_add,
        git_worktree_remove,
        web_search,
        fetch_url,
        todo_tool,
    ]

    # Engine
    config = QueryLoopConfig.from_settings()
    query_loop = QueryLoop(model=llm, tools=tools, config=config)
    state_machine = StopReasonStateMachine()
    recovery = RecoveryManager()
    context_assembler = ContextAssembler()

    # Tool orchestration
    partitioner = ConcurrencyPartitioner(tools)
    executor = StreamingToolExecutor(tools)
    context_modifier_chain = ContextModifierChain()

    # Context management
    defense = ContextDefense()
    memory = MemorySystem()
    token_budget = TokenBudgetTracker(max_budget=settings.context.max_token_budget)

    # Permissions
    permission_classifier = PermissionClassifier()

    # Multi-agent
    coordinator = CoordinatorAgent()
    fork_manager = ForkManager()
    team_manager = TeamManager()
    background_tasks = BackgroundTaskManager()

    # Skills
    skill_discovery = SkillDiscovery()
    skills = skill_discovery.discover(root_dir=".", include_user=True)
    skill_activator = SkillActivator()
    shell_injector = ShellInjector()

    # Vibecode
    pipeline = VibecodePipeline()
    tip_manager = TIPManager()
    req_matrix = ReqIDMatrix()
    qa_protocol = QAProtocol()
    forbidden_enforcer = ForbiddenEnforcer()

    # Hooks
    hook_registry = HookRegistry()
    register_builtin_hooks(hook_registry)

    # Dispatch session start
    await hook_registry.adispatch(HookEvent.ON_SESSION_START, {})

    return {
        "model": llm,
        "tools": tools,
        "query_loop": query_loop,
        "state_machine": state_machine,
        "recovery": recovery,
        "context_assembler": context_assembler,
        "partitioner": partitioner,
        "executor": executor,
        "context_modifier": context_modifier_chain,
        "defense": defense,
        "memory": memory,
        "token_budget": token_budget,
        "permissions": permission_classifier,
        "coordinator": coordinator,
        "fork_manager": fork_manager,
        "team_manager": team_manager,
        "background_tasks": background_tasks,
        "skills": skills,
        "skill_activator": skill_activator,
        "shell_injector": shell_injector,
        "pipeline": pipeline,
        "tip_manager": tip_manager,
        "req_matrix": req_matrix,
        "qa_protocol": qa_protocol,
        "forbidden_enforcer": forbidden_enforcer,
        "hook_registry": hook_registry,
    }


async def run_agent(prompt: str, model: str | None = None) -> str:
    """Run the agent with a single prompt and return the result."""
    components = await create_agent(model=model)
    query_loop = components["query_loop"]
    hook_registry = components["hook_registry"]

    messages = [{"role": "user", "content": prompt}]

    output_parts: list[str] = []
    async for event in query_loop.run(messages):
        event_type = event.get("type", "")

        if event_type == "stream_chunk":
            chunk = event.get("data")
            if hasattr(chunk, "content") and chunk.content:
                output_parts.append(chunk.content)
        elif event_type == "message":
            data = event.get("data")
            if hasattr(data, "content"):
                output_parts.append(data.content)
        elif event_type == "tool_result":
            pass  # Tool results are handled internally
        elif event_type == "terminal":
            break

    await hook_registry.adispatch(HookEvent.ON_SESSION_END, {})
    return "".join(output_parts)


def main():
    """CLI entry point."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Coding DeepAgent OS")
    parser.add_argument("prompt", nargs="*", help="Prompt to send to the agent")
    parser.add_argument("--model", "-m", default=None, help="Model name to use")
    parser.add_argument("--interactive", "-i", action="store_true", help="Run in interactive mode")
    parser.add_argument("--debug", "-d", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    if args.debug:
        logging.basicConfig(level=logging.DEBUG)

    if args.interactive:
        from agent_os.cli import run_interactive

        asyncio.run(run_interactive())
    elif args.prompt:
        prompt = " ".join(args.prompt)
        result = asyncio.run(run_agent(prompt, model=args.model))
        print(result)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
