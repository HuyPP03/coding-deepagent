"""Skills engine — manages SKILL.md files and progressive disclosure.

Patterns implemented:
- Pattern #11: Conditional Skill Activation (activator.py)
- Pattern #12: Shell-in-Prompt (shell_injector.py)
- Pattern #13: Dynamic Skill Discovery (discovery.py)

Skills are organized as directories following the Agent Skills specification:
    skills/<skill_name>/SKILL.md

The deepagents SDK handles the progressive disclosure flow:
1. On startup: read frontmatter descriptions of all SKILL.md files
2. On prompt: agent checks if any description matches the task
3. On match: agent reads the full SKILL.md file for detailed instructions
"""

from agent_os.skills.activator import SkillActivator
from agent_os.skills.base import Skill
from agent_os.skills.discovery import SkillDiscovery
from agent_os.skills.shell_injector import ShellInjector

__all__ = ["Skill", "SkillActivator", "ShellInjector", "SkillDiscovery"]
