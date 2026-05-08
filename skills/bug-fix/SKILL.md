---
name: bug-fix
description: Systematic debugging and bug fixing methodology. Activate when the user reports a bug, error, unexpected behavior, or asks to fix something broken in the code.
license: MIT
compatibility: Requires read_file, write_file, edit_file, execute tools
metadata:
  author: agent-os
  version: "1.0"
allowed-tools: read_file, write_file, edit_file, execute, web_search
---

# Bug Fix

## Overview

This skill provides a structured debugging methodology:
reproduce → isolate → understand → fix → verify.

## When to Use

Activate when:
- User reports a bug, error, or crash
- User says "something is broken" or "this doesn't work"
- Test failures need investigation
- Unexpected behavior is observed during development

## Instructions

### Step 1: Reproduce the Bug

- Ask the user for exact steps to reproduce the error
- If a traceback or error message is provided, analyze it
- Try to reproduce the bug locally using the execute tool
- Document the exact reproduction steps

### Step 2: Isolate the Cause

- Read the relevant source files mentioned in the traceback
- Use `!`git log --oneline -5`` to check recent changes
- Identify the specific function or code block causing the error
- Add temporary debug logging if needed to narrow down the issue

### Step 3: Understand the Root Cause

- Why does this bug happen? (not just "where")
- What assumption is being violated?
- Is this a logic error, edge case, race condition, or dependency issue?
- Check if similar patterns exist elsewhere in the codebase

### Step 4: Implement the Fix

- Apply the minimal fix needed to resolve the root cause
- Use edit_file for targeted changes, write_file for full rewrites
- Ensure the fix doesn't introduce new issues
- Add comments explaining non-obvious parts of the fix

### Step 5: Verify the Fix

- Run the reproduction steps to confirm the bug is gone
- Run the existing test suite: `!`python -m pytest tests/ -x``
- Add a regression test if one doesn't exist
- Verify no edge cases are broken by the fix

## Common Patterns

- **Null/None checks**: Always guard against None before accessing attributes
- **Off-by-one**: Check boundary conditions in loops and array indexing
- **Type mismatches**: Ensure function arguments match expected types
- **Race conditions**: Check for shared state without synchronization
- **Resource leaks**: Ensure files, connections, and handles are properly closed

## Supporting Files

- `scripts/analyze_traceback.py` — Automated traceback analysis script
