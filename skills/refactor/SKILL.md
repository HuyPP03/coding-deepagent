---
name: refactor
description: Safe code refactoring with behavioral preservation. Activate when the user asks to refactor, restructure, clean up, improve code structure, or reduce technical debt without changing functionality.
license: MIT
compatibility: Requires read_file, write_file, edit_file, execute tools
metadata:
  author: agent-os
  version: "1.0"
allowed-tools: read_file, write_file, edit_file, execute, web_search
---

# Refactor

## Overview

Safe refactoring methodology ensuring behavioral preservation
while improving code structure, readability, and maintainability.

## When to Use

Activate when:
- User asks to "refactor", "clean up", "restructure" code
- User mentions "technical debt", "code smell", or "improve structure"
- Duplicated code needs extraction
- A function or class has grown too large and needs splitting
- Naming conventions need standardization

## Instructions

### 1. Understand the Current Behavior

- Read the code that needs refactoring with read_file
- Understand what the code does and why it does it
- Run existing tests to establish a baseline: `!`python -m pytest tests/ -x --co``
- Identify the specific pain points (duplication, complexity, naming)

### 2. Plan the Refactor

- Choose the appropriate refactoring pattern:
  - **Extract Function**: Break large function into smaller ones
  - **Extract Class**: Move related functions and data into a class
  - **Rename**: Clear, descriptive names for variables, functions, classes
  - **Remove Duplication**: DRY up repeated code patterns
  - **Simplify Conditionals**: Replace complex if/else with early returns or lookup tables
  - **Replace Magic Numbers**: Named constants instead of literals
- Plan the refactor in small, reversible steps

### 3. Apply Changes Incrementally

- Make one refactoring change at a time
- Use edit_file for targeted changes
- After each change, re-run the tests: `!`python -m pytest tests/ -x``
- If tests fail, revert and try a different approach

### 4. Verify Behavioral Equivalence

- All existing tests must pass after refactoring
- No new functionality should be added (this is refactoring, not feature work)
- If the refactor introduced bugs, fix them immediately before proceeding

### 5. Update Documentation

- Update docstrings if function signatures changed
- Add comments for non-obvious design decisions
- Remove stale comments that no longer apply

## Refactoring Principles

- **Boyscout Rule**: Leave the code cleaner than you found it
- **Small Steps**: Each change should be reviewable in isolation
- **Test Shield**: Never refactor without tests as a safety net
- **Behavior Preservation**: If you change behavior, it's not refactoring
