#!/usr/bin/env python3
"""Quick-start script for the Coding DeepAgent OS.

Usage:
    python scripts/run_agent.py "Your prompt here"
    python scripts/run_agent.py --interactive
    python scripts/run_agent.py --model gpt-4o "Your prompt"
"""

import asyncio
import sys
import os

# Ensure the project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def main():
    from agent_os.main import create_agent, run_agent
    from agent_os.config import get_settings

    settings = get_settings()

    if not settings.model.api_key or settings.model.api_key == "sk-your-api-key-here":
        print("Error: OPENAI_API_KEY not set. Copy .env.example to .env and configure your API key.")
        sys.exit(1)

    if "--interactive" in sys.argv or "-i" in sys.argv:
        from agent_os.cli import run_interactive
        await run_interactive()
    else:
        # Extract prompt from args (skip script name and known flags)
        args = [a for a in sys.argv[1:] if not a.startswith("-")]
        if args:
            prompt = " ".join(args)
        else:
            prompt = input("Enter your prompt: ")

        result = await run_agent(prompt)
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
