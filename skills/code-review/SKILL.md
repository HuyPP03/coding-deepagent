---
name: code-review
description: Systematic code review for quality, security vulnerabilities, performance issues, and adherence to best practices. Activate when user requests code review, PR review, or quality assessment of code changes.
license: MIT
compatibility: Requires read_file, web_search, and write_file tools
metadata:
  author: agent-os
  version: "1.0"
allowed-tools: read_file, web_search, write_file
---

# Code Review

## Overview

This skill provides a systematic approach to reviewing code changes.
It covers 5 dimensions: correctness, security, performance,
maintainability, and testing.

## When to Use

Activate this skill when:
- User explicitly asks for a code review or PR review
- User asks "is this code good?" or "can you check my code?"
- Completing a code change and the user expects quality validation
- Vibecode pipeline reaches the VERIFY step for code artifacts

## Instructions

### 1. Understand the Context

Before reviewing, gather context:
- Read the changed files using the read_file tool
- If this is a PR, run `!`git diff main...HEAD`` to view all changes
- Identify what problem the code is solving

### 2. Review Against 5 Dimensions

For each file changed, evaluate:

**Correctness:**
- Does the code solve the stated problem?
- Are edge cases handled (null, empty, boundary)?
- Are there off-by-one errors?
- Are types used correctly?

**Security:**
- Is user input validated and sanitized?
- Are secrets hardcoded?
- Is there potential for injection attacks (SQL, XSS, command)?
- Are dependencies up to date with no known vulnerabilities?

**Performance:**
- Are there N+1 query patterns?
- Is data being loaded unnecessarily?
- Are algorithms optimal for the data size?
- Are there memory leaks (unclosed resources)?

**Maintainability:**
- Are function/variable names clear and descriptive?
- Is the code DRY (no unnecessary duplication)?
- Are complex sections commented with non-obvious intent?
- Does the code follow the project's conventions?

**Testing:**
- Do tests cover the happy path and edge cases?
- Are assertions meaningful and specific?
- Is test coverage adequate for the critical paths?
- Are there integration tests for external dependencies?

### 3. Produce the Review

Write the review to `review_output.md` with these sections:

1. **Summary** (2-3 sentences overview)
2. **Critical Issues** (must fix before merge — security, data loss, corruption)
3. **Suggestions** (nice-to-have improvements: performance, readability, tests)
4. **Positive Highlights** (what was done well — be specific)
5. **Overall Verdict**: APPROVED / NEEDS CHANGES / REJECTED

## Supporting Files

- `references/best_practices.md` — Language-specific review checklists. Read this
  when reviewing unfamiliar languages or frameworks.
