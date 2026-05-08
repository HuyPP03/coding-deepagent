---
name: skill-creator
description: Guide for creating effective agent skills with proper SKILL.md format. Activate when user wants to create a new skill, update an existing skill, or asks about skill structure and best practices.
license: MIT
compatibility: Requires read_file, write_file tools
metadata:
  author: agent-os
  version: "1.0"
allowed-tools: read_file, write_file
---

# Skill Creator

## Overview

This meta-skill guides the creation of new agent skills.
Skills are reusable prompt templates that extend the agent's
capabilities with specialized knowledge and workflows.

## Skill Structure

Each skill is a directory containing a SKILL.md file:

```
skills/<skill-name>/
├── SKILL.md          # Required: YAML frontmatter + instructions
├── references/       # Optional: supporting documentation
├── scripts/          # Optional: helper scripts
└── assets/           # Optional: templates, configs, fixtures
```

## SKILL.md Format

### YAML Frontmatter (Required)

```yaml
---
name: skill-name           # Lowercase, hyphens, max 64 chars
description: >             # Description is the ONLY field the agent reads
  What this skill does      # at startup to decide when to activate.
  and when to use it.       # Max 1024 chars.
license: MIT               # Optional
compatibility: Requires     # Optional: tool requirements
  read_file and execute
metadata:                  # Optional
  author: your-name
  version: "1.0"
  paths:                   # Optional: auto-activate for these file patterns
    - "*.py"
    - "tests/**"
allowed-tools: read_file,   # Optional: restrict tools skill can use
  write_file
---
```

### Markdown Instructions (Required)

The body of SKILL.md contains the actual guidance for the agent.
Structure it clearly:

```markdown
# Skill Title

## Overview
Brief description of what this skill helps with.

## When to Use
Explicit triggers for when the agent should activate this skill.

## Instructions
### Step 1: ...
Detailed, actionable steps for the agent to follow.

### Step 2: ...
Each step should reference specific tools to use.

## Common Patterns
Examples of common scenarios and how to handle them.
```

## Progressive Disclosure

Skills use a 3-step progressive disclosure pattern:

1. **Startup**: Agent reads the `description` field of ALL SKILL.md files
2. **Matching**: When a user query matches a skill's description, the agent
   is notified that the skill is available
3. **Execution**: The agent reads the full SKILL.md body and follows the
   instructions step by step

This prevents flooding the context window with irrelevant skill content.

## When to Create a New Skill

Create a new skill when:
- A workflow is repeated 3+ times (TIP → Skill promotion from Vibecode)
- A task requires specialized knowledge the agent doesn't have by default
- You want to standardize how the agent handles a specific type of task
- You need to restrict which tools a specific task can use (allowed-tools)

## Skill Quality Checklist

- [ ] `name` is lowercase, hyphens, max 64 chars, unique
- [ ] `description` is specific and complete — the agent depends on this to know when to use the skill
- [ ] Instructions are step-by-step and reference specific tools
- [ ] Supporting files are organized in subdirectories (references/, scripts/, assets/)
- [ ] Skill is focused on ONE task type (single responsibility)
- [ ] Instructions are concise but complete (aim for 50-200 lines)
- [ ] `allowed-tools` is specified if the skill should be restricted
- [ ] `paths` frontmatter is set for file-type auto-activation if applicable
