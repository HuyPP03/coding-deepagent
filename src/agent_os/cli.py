"""Interactive CLI/TUI for the Coding DeepAgent OS.

Pattern #18: Terminal-as-Browser — uses Rich for a multi-panel
terminal UI showing agent status, tool calls, and conversation.

Features:
  - Multi-panel layout: conversation, tool status, context meter, permissions log
  - Interactive input with prompt history
  - Streaming text display
  - Tool call notifications with live status
  - Token budget meter (Pattern #9)
  - Permission approval prompts (Pattern #10)
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent_os.config import get_settings
from agent_os.main import create_agent

logger = logging.getLogger(__name__)


class AgentTUI:
    """Terminal UI for interacting with the coding agent.

    Provides a multi-panel rich layout with:
      - Header: agent name and session info
      - Conversation: streaming agent output
      - Status bar: token budget, turn count, active skills
      - Input panel: user prompt input
    """

    def __init__(self) -> None:
        self.console = Console()
        self.settings = get_settings()
        self._running = False
        self._components: dict[str, Any] | None = None

    async def run(self) -> None:
        """Start the interactive TUI session."""
        self._running = True
        self._components = await create_agent()

        self.console.clear()
        self.console.print(
            Panel.fit(
                f"[bold cyan]Coding DeepAgent OS[/bold cyan] v0.1.0\n"
                f"Model: {self.settings.model.model_name}\n"
                f"Base URL: {self.settings.model.base_url}\n"
                f"Type [bold yellow]/help[/bold yellow] for commands, [bold yellow]/quit[/bold yellow] to exit",
                title="Agentic OS",
                border_style="cyan",
            )
        )

        while self._running:
            try:
                user_input = await self._get_input()
                if not user_input:
                    continue

                if user_input.startswith("/"):
                    await self._handle_command(user_input)
                    continue

                await self._process_prompt(user_input)
            except KeyboardInterrupt:
                self._running = False
            except EOFError:
                self._running = False

        self.console.print("\n[dim]Session ended.[/dim]")

    async def _get_input(self) -> str:
        """Get user input from the terminal."""
        try:
            return input("\n[bold green]You:[/bold green] ").strip()
        except (KeyboardInterrupt, EOFError):
            return ""

    async def _handle_command(self, command: str) -> None:
        """Handle slash commands."""
        cmd = command.lower().strip()

        if cmd == "/quit" or cmd == "/exit":
            self._running = False
            self.console.print("[yellow]Goodbye![/yellow]")
        elif cmd == "/help":
            self._show_help()
        elif cmd == "/status":
            await self._show_status()
        elif cmd == "/skills":
            await self._show_skills()
        elif cmd == "/clear":
            self.console.clear()
        elif cmd == "/tokens":
            await self._show_token_budget()
        elif cmd == "/history":
            self._show_history()
        else:
            self.console.print(
                f"[red]Unknown command: {command}[/red]\nType [yellow]/help[/yellow] for available commands."
            )

    def _show_help(self) -> None:
        """Show help text."""
        help_text = """
[bold]Available Commands:[/bold]
  [yellow]/help[/yellow]     - Show this help
  [yellow]/quit[/yellow]     - Exit the agent
  [yellow]/status[/yellow]   - Show agent status
  [yellow]/skills[/yellow]   - List available skills
  [yellow]/tokens[/yellow]   - Show token budget
  [yellow]/history[/yellow]  - Show command history
  [yellow]/clear[/yellow]    - Clear the screen

[bold]Tips:[/bold]
  - Use [yellow]@filename[/yellow] to reference files
  - Type [yellow]APPROVED[/yellow] at Vibecode checkpoints
  - Permissions may require approval for risky commands
"""
        self.console.print(Panel(help_text, title="Help"))

    async def _show_status(self) -> None:
        """Show agent status."""
        if not self._components:
            return

        table = Table(title="Agent Status", box=box.ROUNDED)
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="green")

        loop = self._components.get("query_loop")
        table.add_row("Query Loop", f"Active (turns: {loop._state.turn_count if loop else 'N/A'})")
        table.add_row("Model", self.settings.model.model_name)
        table.add_row("Streaming", str(self.settings.model.streaming))
        table.add_row("Token Budget", f"{self.settings.context.max_token_budget:,}")
        table.add_row("Skills Dir", self.settings.agent.skills_dir)
        table.add_row("Hooks", str(self._components.get("hook_registry").count() if self._components else 0))

        self.console.print(table)

    async def _show_skills(self) -> None:
        """Show available skills."""
        if not self._components:
            return

        skills = self._components.get("skills", [])
        if not skills:
            self.console.print("[yellow]No skills discovered.[/yellow]")
            return

        table = Table(title="Available Skills", box=box.ROUNDED)
        table.add_column("Name", style="cyan")
        table.add_column("Description", style="white")
        table.add_column("Files", style="dim")

        for skill in skills:
            table.add_row(skill.name, skill.description[:80], skill.path)

        self.console.print(table)

    async def _show_token_budget(self) -> None:
        """Show token budget status."""
        if not self._components:
            return

        budget = self._components.get("token_budget")
        if budget:
            remaining = budget.remaining
            used = budget.budget.used
            max_b = budget.budget.max_budget
            ratio = budget.usage_ratio

            color = "green" if ratio < 0.7 else "yellow" if ratio < 0.85 else "red"
            self.console.print(
                Panel(
                    f"Used: [{color}]{used:,}[/{color}] / {max_b:,} tokens\n"
                    f"Remaining: [{color}]{remaining:,}[/{color}]\n"
                    f"Usage: [{color}]{ratio:.1%}[/{color}]",
                    title="Token Budget",
                )
            )

    def _show_history(self) -> None:
        """Show command history (placeholder)."""
        self.console.print("[dim]Command history not yet implemented.[/dim]")

    async def _process_prompt(self, prompt: str) -> None:
        """Send a prompt to the agent and stream the response."""
        if not self._components:
            self.console.print("[red]Agent not initialized.[/red]")
            return

        query_loop = self._components["query_loop"]
        messages = [{"role": "user", "content": prompt}]

        self.console.print("\n[bold blue]Agent:[/bold blue]")
        response_text: list[str] = []

        try:
            async for event in query_loop.run(messages):
                event_type = event.get("type", "")

                if event_type == "stream_chunk":
                    chunk = event.get("data")
                    text = self._extract_text(chunk)
                    if text:
                        self.console.print(text, end="")
                        response_text.append(text)

                elif event_type == "message":
                    data = event.get("data")
                    text = self._extract_text(data)
                    if text:
                        self.console.print(text, end="")
                        response_text.append(text)

                elif event_type == "tool_result":
                    tool_name = event.get("data", {}).get("name", "unknown")
                    self.console.print(f"\n[dim]🔧 {tool_name}[/dim]")

                elif event_type == "phase":
                    phase = event.get("phase", "")
                    if phase == "tool_execution":
                        self.console.print("\n[dim]Executing tools...[/dim]")

                elif event_type == "error":
                    error_msg = event.get("error", "Unknown error")
                    self.console.print(f"\n[red]Error: {error_msg}[/red]")

                elif event_type == "terminal":
                    reason = event.get("reason", "completed")
                    self.console.print(f"\n[dim]({reason})[/dim]")
                    break

        except Exception as exc:
            self.console.print(f"\n[red]Error: {exc}[/red]")

        self.console.print()

    @staticmethod
    def _extract_text(chunk: Any) -> str:
        """Extract text content from a chunk/message."""
        if isinstance(chunk, str):
            return chunk
        if hasattr(chunk, "content"):
            content = chunk.content
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = []
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        parts.append(item.get("text", ""))
                return "".join(parts)
        if isinstance(chunk, dict):
            content = chunk.get("content", "")
            if isinstance(content, str):
                return content
        return ""


async def run_interactive():
    """Entry point for interactive mode."""
    tui = AgentTUI()
    await tui.run()


if __name__ == "__main__":
    asyncio.run(run_interactive())
